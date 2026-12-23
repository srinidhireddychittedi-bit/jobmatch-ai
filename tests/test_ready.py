"""Tests for the /ready endpoint (readiness = database reachable)."""

from collections.abc import Iterator
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from jobmatch_ai.api.app import create_app
from jobmatch_ai.api.deps import get_agent_llm
from jobmatch_ai.db.session import get_session
from tests.fakes import FakeChat


class BrokenSession:
    """Stands in for a Session whose database is down."""

    def execute(self, *args: Any, **kwargs: Any) -> None:
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


def test_ready_returns_503_when_database_is_down() -> None:
    app = create_app()
    app.dependency_overrides[get_session] = lambda: BrokenSession()
    app.dependency_overrides[get_agent_llm] = lambda: None

    response = TestClient(app).get("/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "down", "llm": "disabled"}


def test_ready_returns_200_with_a_real_database(db: Session) -> None:
    def use_test_session() -> Iterator[Session]:
        yield db

    app = create_app()
    app.dependency_overrides[get_session] = use_test_session
    app.dependency_overrides[get_agent_llm] = lambda: FakeChat()

    response = TestClient(app).get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "up", "llm": "configured"}


def test_ready_stays_ready_without_an_llm(db: Session) -> None:
    """The LLM is optional: search and recommendations work without it (test_degradation.py),
    so a missing or failing LLM must not take the app out of service."""

    def use_test_session() -> Iterator[Session]:
        yield db

    app = create_app()
    app.dependency_overrides[get_session] = use_test_session
    app.dependency_overrides[get_agent_llm] = lambda: None

    response = TestClient(app).get("/ready")

    assert (response.status_code, response.json()["llm"]) == (200, "disabled")
