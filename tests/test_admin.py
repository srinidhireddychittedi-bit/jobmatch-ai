"""The admin role: only from the command line, checked on every request, counts only."""

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from jobmatch_ai.admin import set_admin
from jobmatch_ai.db.models import (
    AgentMessage,
    AgentSession,
    Feedback,
    IngestRun,
    Interaction,
    RecommendationImpression,
    User,
)
from tests.factories import NOW, make_job, make_source, make_test_app, sign_up


@pytest.fixture
def app(db: Session) -> Any:
    return make_test_app(db)


def admin_client(app: Any, db: Session, email: str = "boss@example.com") -> TestClient:
    client = TestClient(app)
    sign_up(client, email)
    assert set_admin(db, email, True)
    return client


def test_ordinary_users_and_visitors_are_refused(app: Any) -> None:
    visitor = TestClient(app)
    assert visitor.get("/admin/stats").status_code == 401
    user = TestClient(app)
    sign_up(user)
    refused = user.get("/admin/stats")
    assert (refused.status_code, refused.json()["code"]) == (403, "admin_only")


def test_registration_cannot_make_an_admin(app: Any, db: Session) -> None:
    client = TestClient(app)
    response = client.post("/auth/register", json={"email": "sneaky@example.com",
                                                   "password": "correct horse battery",
                                                   "is_admin": True})  # fmt: skip
    assert response.status_code == 422  # unknown fields are refused, not ignored
    sign_up(client, "sneaky@example.com")
    assert client.get("/auth/me").json()["is_admin"] is False
    assert client.get("/admin/stats").status_code == 403


def test_no_request_body_has_the_role(app: Any) -> None:
    spec = app.openapi()
    schemas = spec["components"]["schemas"]
    bodies = 0
    for operations in spec["paths"].values():
        for operation in operations.values():
            for media in operation.get("requestBody", {}).get("content", {}).values():
                ref = media["schema"].get("$ref", "")
                body = schemas.get(ref.rsplit("/", 1)[-1], media["schema"])
                assert "is_admin" not in json.dumps(body)
                bodies += 1
    assert bodies >= 10
    assert "is_admin" in json.dumps(schemas["UserOut"])  # only ever read


def test_taking_the_role_away_works_at_once(app: Any, db: Session) -> None:
    client = admin_client(app, db)
    assert client.get("/admin/stats").status_code == 200
    assert client.get("/auth/me").json()["is_admin"] is True

    set_admin(db, "BOSS@example.com", False)

    assert client.get("/admin/stats").status_code == 403


def test_set_admin_needs_an_existing_account(db: Session) -> None:
    assert set_admin(db, "nobody@example.com", True) is False


def test_stats_count_what_the_database_holds(app: Any, db: Session) -> None:
    client = admin_client(app, db)
    source = make_source(db)
    active = make_job(db, source)
    make_job(db, source, status="expired")
    member = TestClient(app)
    member_id = sign_up(member)
    db.add_all([
        RecommendationImpression(user_id=member_id, job_id=active.id, position=1,
                                 ranking="weighted", personalised=False),
        Interaction(user_id=member_id, job_id=active.id, type="save"),
        Feedback(user_id=member_id, job_id=active.id, rating=-1),
        IngestRun(source_id=source.id, status="failed", started_at=NOW, failed=2),
    ])  # fmt: skip
    chat = AgentSession(user_id=member_id, title="A private title")
    db.add(chat)
    db.flush()
    db.add(AgentMessage(session_id=chat.id, role="user", content="My secret plans"))
    db.add(AgentMessage(session_id=chat.id, role="assistant", content="Private answer",
                        model="fake", input_tokens=100, output_tokens=20,
                        tool_calls={"final": True}))  # fmt: skip
    db.flush()

    response = client.get("/admin/stats")

    assert response.status_code == 200
    metrics = {m["key"]: m for m in response.json()["metrics"]}
    assert metrics["jobs_active"]["value"] == 1
    assert metrics["jobs_expired"]["value"] == 1
    assert metrics["embedding_coverage"]["value"] == 0
    assert metrics["embedding_coverage"]["denominator"] == 1
    assert metrics["users"]["value"] == 2
    assert metrics["admins"]["value"] == 1
    assert metrics["active_7d"]["value"] == 1
    assert metrics["impressions"]["value"] == 1
    assert metrics["saved"]["value"] == 1
    assert metrics["feedback_job_down"]["value"] == 1
    assert metrics["ingest_failed"]["value"] == 1
    assert metrics["ingest_job_failures"]["value"] == 2
    assert metrics["assistant_answers"]["value"] == 1
    assert metrics["tokens"]["value"] == 120
    # Not recorded is not zero.
    assert metrics["visitors"]["value"] is None
    assert metrics["hires"]["value"] is None
    assert all(m["definition"] for m in metrics.values())
    assert response.json()["jobs_by_source"] == [{
        "name": source.name, "active": 1, "expired": 1, "last_success_at": None,
        "last_status": "failed", "dead_letters": 0,
    }]  # fmt: skip
    # Counts only: no text from profiles, conversations or emails.
    text = response.text
    for private in ("secret", "Private", "@example.com"):
        assert private not in text


def test_the_cli_grants_and_revokes(db: Session, monkeypatch: Any, capsys: Any) -> None:
    from jobmatch_ai import admin

    db.add(User(email="cli@example.com"))
    db.flush()
    monkeypatch.setattr("jobmatch_ai.db.session.get_engine", lambda: db.get_bind())

    class Same:
        def __init__(self, bind: Any) -> None: ...
        def __enter__(self) -> Session:
            return db

        def __exit__(self, *args: Any) -> None: ...

    monkeypatch.setattr(admin, "Session", Same)
    assert admin.main(["grant", "cli@example.com"]) == 0
    assert admin.main(["list"]) == 0
    assert admin.main(["revoke", "missing@example.com"]) == 1
    assert "granted: cli@example.com" in capsys.readouterr().out
