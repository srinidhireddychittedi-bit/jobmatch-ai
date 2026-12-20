"""Reusable FastAPI dependencies.

`Annotated[Type, Depends(...)]` is FastAPI's recommended style:
https://fastapi.tiangolo.com/tutorial/dependencies/#share-annotated-dependencies
An endpoint just declares `db: DbSession` and FastAPI opens a session for the
request and closes it afterwards. Tests swap it with app.dependency_overrides.
"""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from jobmatch_ai.config import get_settings
from jobmatch_ai.db.session import get_session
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
