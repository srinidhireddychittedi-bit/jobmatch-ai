"""FastAPI application factory.

Run locally with:  uv run uvicorn jobmatch_ai.api.app:app --reload

`create_app()` builds a fresh app; tests call it directly so each test gets
a clean instance. The module-level `app` is what uvicorn imports.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

from jobmatch_ai import __version__
from jobmatch_ai.api import errors
from jobmatch_ai.api.account import router as account_router
from jobmatch_ai.api.admin import router as admin_router
from jobmatch_ai.api.agent import router as agent_router
from jobmatch_ai.api.auth import router as auth_router
from jobmatch_ai.api.demo import router as demo_router
from jobmatch_ai.api.deps import AgentLLM, DbSession
from jobmatch_ai.api.feedback import router as feedback_router
from jobmatch_ai.api.jobs import router as jobs_router
from jobmatch_ai.api.middleware import (
    demo_mode_middleware,
    request_id_middleware,
    same_origin_middleware,
)
from jobmatch_ai.api.profile import router as profile_router
from jobmatch_ai.api.recommendations import router as recommendations_router
from jobmatch_ai.api.search import router as search_router
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import User
from jobmatch_ai.logging_config import configure_logging
from jobmatch_ai.metrics import Flusher

logger = logging.getLogger("jobmatch")
MAX_BODY_BYTES = 64_000


class HealthResponse(BaseModel):
    status: str
    version: str
    environment: str


class SiteConfig(BaseModel):
    """What the web app may offer. Public: nothing here is secret."""

    demo_mode: bool
    accounts: bool  # registration, sign-in and everything under /me
    llm: bool  # an LLM is configured for the assistant and résumé reading
    job_sources: list[str] | None  # None: all


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup and shutdown hooks.

    Docs: https://fastapi.tiangolo.com/advanced/events/ (lifespan replaces the
    deprecated @app.on_event). Code before `yield` runs at startup; code after
    it runs at shutdown: uvicorn gets there on SIGTERM, after the requests in flight have
    finished (or its --timeout-graceful-shutdown has passed).
    """
    settings = get_settings()
    logger.info("app starting", extra={"environment": settings.environment})
    flusher = Flusher(settings.metrics_flush_seconds) if settings.metrics_flush_seconds else None
    if flusher:
        flusher.start()
    yield
    if flusher:
        flusher.stop()  # the last minute's counts
    logger.info("app stopping")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(title="jobmatch", version=__version__, lifespan=lifespan)
    errors.install(app)
    # The last one added runs first: the request id exists before the origin check logs, and
    # a request the demonstration refuses is still logged and gets the security headers.
    if settings.demo_mode:
        app.middleware("http")(demo_mode_middleware)
    app.middleware("http")(same_origin_middleware)
    app.middleware("http")(request_id_middleware)
    # Search and job pages work without an account; everything under /me needs sign-in.
    for router in (auth_router, search_router, jobs_router, profile_router,
                   recommendations_router, agent_router, feedback_router,
                   admin_router, account_router, demo_router):  # fmt: skip
        # Bodies over 64 KB are refused (413) before they are parsed. The résumé upload and
        # the profile set their own, larger limits. Set per router, not on the app, so the
        # 413 goes through the normal error handling (JSON body, security headers).
        app.include_router(router, max_body_size=MAX_BODY_BYTES)

    @app.get("/health", response_model=HealthResponse, tags=["ops"])
    def health() -> HealthResponse:
        """Liveness check: the process is up and serving requests.

        Deliberately does not touch the database. A load balancer restarts
        the app when this fails, and restarting won't fix a database outage.
        The database is checked by /ready instead.
        """
        return HealthResponse(status="ok", version=__version__, environment=settings.environment)

    @app.get("/ready", tags=["ops"])
    def ready(db: DbSession, agent_llm: AgentLLM) -> JSONResponse:
        """Readiness check: can this instance serve real traffic right now?

        Returns 503 if the database is unreachable, so a deploy platform keeps
        traffic away from this instance (or holds a rollout) until it recovers.

        The LLM is reported but never makes this fail: search, recommendations and saved
        jobs work without it (rules instead of the LLM), so taking the whole app out of
        service because the LLM is off or down would make things worse, not better.

        In the demonstration, a database with accounts in it also makes this fail: the public
        site must run on its own database of made-up jobs, never on one with people's data.
        """
        llm = "disabled" if agent_llm is None else "configured"
        try:
            db.execute(text("SELECT 1"))
            has_accounts = settings.demo_mode and db.scalar(select(User.id).limit(1)) is not None
        except SQLAlchemyError:
            logger.exception("readiness check failed: database unreachable")
            return JSONResponse(
                {"status": "unavailable", "database": "down", "llm": llm}, status_code=503
            )
        if has_accounts:
            logger.error("demo mode refuses a database that has user accounts")
            return JSONResponse(
                {"status": "unavailable", "database": "up", "llm": llm,
                 "reason": "demo mode needs a database without user accounts"},
                status_code=503,
            )  # fmt: skip
        return JSONResponse({"status": "ready", "database": "up", "llm": llm})

    @app.get("/config", response_model=SiteConfig, tags=["ops"])
    def site_config(agent_llm: AgentLLM) -> SiteConfig:
        """For the web app: which parts to show. The API enforces the same rules itself."""
        return SiteConfig(
            demo_mode=settings.demo_mode,
            accounts=not settings.demo_mode,
            llm=agent_llm is not None,
            job_sources=settings.job_sources,
        )

    return app


app = create_app()
