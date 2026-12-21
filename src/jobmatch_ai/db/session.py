"""Database engine and sessions.

Why synchronous SQLAlchemy (not async)? FastAPI runs plain `def` endpoints
in a thread pool, so sync DB code doesn't block the event loop. Sync code is
simpler to read, test and debug, and our load is small. If profiling ever
shows the thread pool is the bottleneck, switching to the async engine is a
contained change in this file and the endpoints.

Docs: https://docs.sqlalchemy.org/en/20/orm/session_basics.html
"""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from functools import lru_cache

from pgvector.psycopg import register_vector
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from jobmatch_ai.config import get_settings


def make_engine(database_url: str) -> Engine:
    engine = create_engine(
        database_url,
        # Check a pooled connection is alive before using it. Costs one tiny
        # round trip, but avoids errors after the DB restarts or idles out
        # connections (common on serverless Postgres such as Neon).
        pool_pre_ping=True,
        # Error messages would otherwise contain the values of the failed statement, and
        # with them personal data from a profile.
        hide_parameters=True,
    )

    # Teach psycopg to send/receive pgvector values as Python lists / numpy arrays.
    # https://github.com/pgvector/pgvector-python#sqlalchemy
    @event.listens_for(engine, "connect")
    def _register_vector(dbapi_connection, connection_record):  # type: ignore[no-untyped-def]
        register_vector(dbapi_connection)

    return engine


@lru_cache
def get_engine() -> Engine:
    """One engine (and connection pool) per process."""
    return make_engine(get_settings().database_url)


@lru_cache
def _session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_session_opener() -> Callable[[], AbstractContextManager[Session]]:
    """FastAPI dependency for work that outlives the request (an assistant turn keeps running
    if the browser disconnects): a way to open its own session. Tests replace it."""
    return _session_factory()


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed afterwards.

    Endpoints call session.commit() themselves when they write; anything not
    committed is rolled back when the session closes.
    """
    session = _session_factory()()
    try:
        yield session
    finally:
        session.close()
