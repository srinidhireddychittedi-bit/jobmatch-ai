"""Reusable FastAPI dependencies.

`Annotated[Type, Depends(...)]` is FastAPI's recommended style:
https://fastapi.tiangolo.com/tutorial/dependencies/#share-annotated-dependencies
An endpoint just declares `db: DbSession` and FastAPI opens a session for the
request and closes it afterwards. Tests swap it with app.dependency_overrides.
"""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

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

LOCAL_USER_EMAIL = "local-user@jobmatch.invalid"


def get_current_user_id(db: DbSession) -> int:
    """The one local development user. Sign-in replaces this function in phase 6A; until then
    the profile endpoints don't exist in production (api/app.py)."""
    find = select(User.id).where(func.lower(User.email) == LOCAL_USER_EMAIL)
    user_id = db.scalar(find)
    if user_id is None:
        db.execute(insert(User).values(email=LOCAL_USER_EMAIL).on_conflict_do_nothing())
        db.commit()
        user_id = db.scalars(find).one()
    return user_id


CurrentUserId = Annotated[int, Depends(get_current_user_id)]
