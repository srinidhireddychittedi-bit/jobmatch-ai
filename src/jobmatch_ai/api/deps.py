"""Reusable FastAPI dependencies.

`Annotated[Type, Depends(...)]` is FastAPI's recommended style:
https://fastapi.tiangolo.com/tutorial/dependencies/#share-annotated-dependencies
An endpoint just declares `db: DbSession` and FastAPI opens a session for the
request and closes it afterwards. Tests swap it with app.dependency_overrides.
"""

import ipaddress
from collections.abc import Callable
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated

from fastapi import Cookie, Depends, Request
from sqlalchemy.orm import Session

from jobmatch_ai import accounts, ratelimit
from jobmatch_ai.api.errors import ApiError
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import User
from jobmatch_ai.db.session import get_session
from jobmatch_ai.llm.base import ChatClient, LLMClient
from jobmatch_ai.llm.embeddings import Embedder
from jobmatch_ai.llm.factory import make_embedder, make_llm, make_reranker
from jobmatch_ai.search.service import SearchServices

DbSession = Annotated[Session, Depends(get_session)]


@lru_cache
def get_search_services() -> SearchServices:
    """The embedder, LLM and reranker, built once per process.

    Building them is cheap: the models load lazily on first use. Caching
    matters because a loaded model is ~100 MB of memory and seconds of
    start-up, which must not happen per request.
    """
    settings = get_settings()
    return SearchServices(
        embedder=make_embedder(settings),
        llm=make_llm(
            settings,
            model=settings.query_model or None,
            timeout=settings.query_timeout_seconds,
            max_retries=0,
            purpose="query_parsing",
        ),
        reranker=make_reranker(settings),
        llm_timeout_seconds=settings.query_timeout_seconds,
    )


SearchServicesDep = Annotated[SearchServices, Depends(get_search_services)]


def get_embedder() -> Embedder:
    return get_search_services().embedder  # the same loaded model


EmbedderDep = Annotated[Embedder, Depends(get_embedder)]


@lru_cache
def get_resume_llm() -> LLMClient | None:
    """A person is waiting, so give up after one retry. The rules answer instead."""
    return make_llm(get_settings(), timeout=30, max_retries=1, purpose="resume")


ResumeLLM = Annotated[LLMClient | None, Depends(get_resume_llm)]


@lru_cache
def get_agent_llm() -> ChatClient | None:
    """No retries in the client: the agent loop retries itself, within its own time limit."""
    settings = get_settings()
    return make_llm(
        settings, model=settings.agent_model or None, timeout=25, max_retries=0, purpose="agent"
    )


AgentLLM = Annotated[ChatClient | None, Depends(get_agent_llm)]

SESSION_COOKIE = "jobmatch_session"
SessionCookie = Annotated[str | None, Cookie(alias=SESSION_COOKIE)]


def get_optional_user_id(db: DbSession, token: SessionCookie = None) -> int | None:
    """The signed-in user, or None. Only for pages that also work without an account."""
    return accounts.user_for_token(db, token, datetime.now(UTC)) if token else None


def get_current_user_id(db: DbSession, token: SessionCookie = None) -> int:
    """The signed-in user, from the session cookie. Never from the URL or the body, so a
    request can only reach its own user's data."""
    if not token:
        raise ApiError(401, "Please sign in.", "not_signed_in")
    user_id = accounts.user_for_token(db, token, datetime.now(UTC))
    if user_id is None:  # expired, signed out elsewhere, or not ours
        raise ApiError(401, "Your session has ended. Please sign in again.", "session_expired")
    return user_id


OptionalUserId = Annotated[int | None, Depends(get_optional_user_id)]
CurrentUserId = Annotated[int, Depends(get_current_user_id)]


def get_admin_user_id(user_id: CurrentUserId, db: DbSession) -> int:
    """Read from the database on every request, so taking the role away works at once."""
    user = db.get(User, user_id)
    if user is None or not user.is_admin:
        raise ApiError(403, "This page is for administrators only.", "admin_only")
    return user_id


AdminUserId = Annotated[int, Depends(get_admin_user_id)]


def client_ip(request: Request) -> str:
    """The client's address. X-Forwarded-For is believed only from a configured proxy, and
    then the last address in it that isn't one of our proxies: a client can put anything
    at the start of that header, but each proxy appends what it saw."""
    peer = request.client.host if request.client else "unknown"
    trusted = [
        ipaddress.ip_network(entry, strict=False) for entry in get_settings().trusted_proxies
    ]
    if not _is_trusted(peer, trusted):
        return peer
    forwarded = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",")]
    return next((a for a in reversed(forwarded) if a and not _is_trusted(a, trusted)), peer)


def _is_trusted(address: str, trusted: list[ipaddress.IPv4Network | ipaddress.IPv6Network]) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:  # "unknown", or garbage in the header: never a proxy of ours
        return False
    return any(ip in network for network in trusted)


def limit_ip(name: str) -> Callable[..., None]:
    """A dependency that counts the request against limit `name` for the client's address."""

    def dependency(request: Request, db: DbSession) -> None:
        ratelimit.hit(db, name, f"ip:{client_ip(request)}")
        db.commit()  # counted even if the request fails later

    return dependency


def limit_user(name: str) -> Callable[..., None]:
    """A dependency that counts the request against limit `name` for the signed-in user."""

    def dependency(user_id: CurrentUserId, db: DbSession) -> None:
        ratelimit.hit(db, name, f"user:{user_id}")
        db.commit()

    return dependency
