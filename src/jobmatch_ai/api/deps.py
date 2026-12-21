"""Reusable FastAPI dependencies.

`Annotated[Type, Depends(...)]` is FastAPI's recommended style:
https://fastapi.tiangolo.com/tutorial/dependencies/#share-annotated-dependencies
An endpoint just declares `db: DbSession` and FastAPI opens a session for the
request and closes it afterwards. Tests swap it with app.dependency_overrides.
"""

from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from jobmatch_ai import accounts
from jobmatch_ai.config import get_settings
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
    return make_llm(get_settings(), timeout=30, max_retries=1)


ResumeLLM = Annotated[LLMClient | None, Depends(get_resume_llm)]


@lru_cache
def get_agent_llm() -> ChatClient | None:
    """No retries in the client: the agent loop retries itself, within its own time limit."""
    settings = get_settings()
    return make_llm(settings, model=settings.agent_model or None, timeout=25, max_retries=0)


AgentLLM = Annotated[ChatClient | None, Depends(get_agent_llm)]

SESSION_COOKIE = "jobmatch_session"
SessionCookie = Annotated[str | None, Cookie(alias=SESSION_COOKIE)]


def get_optional_user_id(db: DbSession, token: SessionCookie = None) -> int | None:
    """The signed-in user, or None. Only for pages that also work without an account."""
    return accounts.user_for_token(db, token, datetime.now(UTC)) if token else None


def get_current_user_id(user_id: Annotated[int | None, Depends(get_optional_user_id)]) -> int:
    """The signed-in user, from the session cookie. Never from the URL or the body, so a
    request can only reach its own user's data."""
    if user_id is None:
        raise HTTPException(401, "Please sign in.")
    return user_id


OptionalUserId = Annotated[int | None, Depends(get_optional_user_id)]
CurrentUserId = Annotated[int, Depends(get_current_user_id)]
