"""Errors, limits and validation across the API (Phase 6B)."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobmatch_ai import ratelimit
from jobmatch_ai.agent.loop import MAX_MESSAGE_CHARS
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import AgentMessage, AgentSession, RateLimitCounter
from tests.factories import make_test_app, sign_up


@pytest.fixture
def app(db: Session) -> Any:
    return make_test_app(db)


@pytest.fixture
def client(app: Any) -> TestClient:
    client = TestClient(app)
    sign_up(client)
    return client


def count(db: Session, table: Any) -> int:
    return db.scalar(select(func.count()).select_from(table)) or 0


@pytest.fixture
def limits(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Set small limits for one test: limits(search_ip=(2, 60))."""

    def set_limits(**values: tuple[int, int]) -> None:
        monkeypatch.setenv("JOBMATCH_RATE_LIMITS", __import__("json").dumps(values))
        get_settings.cache_clear()

    yield set_limits
    get_settings.cache_clear()


# --- One error shape ------------------------------------------------------------------------


def test_errors_have_a_detail_and_a_code(client: TestClient) -> None:
    missing = client.get("/jobs/999999999")
    assert missing.json() == {"detail": "This job doesn't exist.", "code": "job_not_found"}
    assert TestClient(client.app).get("/nowhere").json() == {"detail": "Not found.",
                                                              "code": "not_found"}  # fmt: skip


def test_invalid_input_names_the_field_but_never_echoes_the_value(client: TestClient) -> None:
    response = client.post("/auth/register", json={"email": "a@example.com", "password": "short"})

    body = response.json()
    assert response.status_code == 422
    assert body["code"] == "invalid_input"
    assert body["errors"][0]["field"] == "password"
    assert "short" not in response.text.replace("at least", "")  # the password itself


def test_an_unexpected_error_hides_its_details(app: Any) -> None:
    def boom() -> None:
        raise RuntimeError("password=hunter2 at /srv/secret.py line 3")

    app.add_api_route("/boom", boom)

    response = TestClient(app, raise_server_exceptions=False).get("/boom")

    assert response.status_code == 500
    body = response.json()
    assert body["code"] == "internal_error"
    assert body["request_id"] == response.headers["x-request-id"]
    assert "hunter2" not in response.text and "secret.py" not in response.text


def test_expired_sessions_say_so(app: Any) -> None:
    client = TestClient(app)
    client.cookies.set("jobmatch_session", "not-a-valid-token")
    response = client.get("/auth/me")
    assert (response.status_code, response.json()["code"]) == (401, "session_expired")
    assert TestClient(app).get("/auth/me").json()["code"] == "not_signed_in"


# --- Sizes ----------------------------------------------------------------------------------


def test_large_bodies_are_refused_before_they_are_read(client: TestClient) -> None:
    response = client.put("/me/preferences", content=b"{" + b" " * 70_000 + b"}",
                          headers={"content-type": "application/json"})  # fmt: skip
    assert (response.status_code, response.json()["code"]) == (413, "too_large")
    assert response.headers["x-content-type-options"] == "nosniff"
    chunked = client.post("/auth/login", content=iter([b"{", b" " * 70_000, b"}"]),
                          headers={"content-type": "application/json"})  # fmt: skip
    assert chunked.status_code == 413  # no Content-Length: counted while it arrives


@pytest.mark.parametrize(
    ("path", "params"),
    [
        ("/me/recommendations", {"limit": 10_000}),
        ("/me/interactions", {"limit": 10_000}),
    ],
)
def test_page_sizes_are_bounded(client: TestClient, path: str, params: dict[str, Any]) -> None:
    assert client.get(path, params=params).status_code == 422


def test_search_queries_are_bounded(client: TestClient) -> None:
    response = client.post("/search", json={"query": "x" * 5000})
    assert response.status_code == 422


# --- Rate limits ----------------------------------------------------------------------------


def test_the_counter_refuses_past_the_limit_and_says_how_long(db: Session, limits: Any) -> None:
    limits(search_ip=(2, 60))
    now = datetime(2026, 12, 21, 12, 0, 10, tzinfo=UTC)
    ratelimit.hit(db, "search_ip", "ip:a", now)
    ratelimit.hit(db, "search_ip", "ip:a", now)
    with pytest.raises(ratelimit.RateLimited) as refused:
        ratelimit.hit(db, "search_ip", "ip:a", now)
    assert refused.value.retry_after == 50  # the window ends at 12:01:00
    ratelimit.hit(db, "search_ip", "ip:b", now)  # someone else
    ratelimit.hit(db, "search_ip", "ip:a", now + timedelta(seconds=60))  # the next window


def test_who_is_stored_only_as_a_hash(db: Session) -> None:
    ratelimit.hit(db, "search_ip", "ip:192.0.2.1")
    key = db.scalar(select(RateLimitCounter.key))
    assert key is not None and "192.0.2.1" not in key


def test_old_windows_are_deleted(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("random.random", lambda: 1.0)  # no random cleanup inside hit()
    long_ago = datetime.now(UTC) - timedelta(days=3)
    ratelimit.hit(db, "search_ip", "ip:a", long_ago)
    ratelimit.hit(db, "search_ip", "ip:a")
    assert ratelimit.forget_old(db, datetime.now(UTC)) == 1
    assert count(db, RateLimitCounter) == 1


def test_limits_can_be_switched_off(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JOBMATCH_RATE_LIMITS_ENABLED", "false")
    get_settings.cache_clear()
    try:
        for _ in range(100):
            ratelimit.hit(db, "register_ip", "ip:a")
        assert count(db, RateLimitCounter) == 0
    finally:
        get_settings.cache_clear()


def test_overrides_are_checked(monkeypatch: pytest.MonkeyPatch) -> None:
    from pydantic import ValidationError

    from jobmatch_ai.config import Settings

    with pytest.raises(ValidationError):
        Settings(rate_limits={"search_ip": (0, 60)})


def test_public_search_is_limited_per_address(app: Any, limits: Any) -> None:
    limits(search_ip=(2, 60))
    visitor = TestClient(app)
    for _ in range(2):
        assert visitor.post("/search", json={"query": "python"}).status_code == 200

    refused = visitor.post("/search", json={"query": "python"})

    assert refused.status_code == 429
    assert refused.json()["code"] == "rate_limited"
    assert 1 <= int(refused.headers["retry-after"]) <= 60
    assert "Please try again in" in refused.json()["detail"]


def test_signed_in_search_has_its_own_allowance(app: Any, limits: Any) -> None:
    limits(search_ip=(1, 60), search_user=(3, 60))
    member = TestClient(app)
    sign_up(member)
    for _ in range(3):
        assert member.post("/search", json={"query": "python"}).status_code == 200
    assert member.post("/search", json={"query": "python"}).status_code == 429


def test_registrations_are_limited_per_address(app: Any, limits: Any) -> None:
    limits(register_ip=(2, 3600))
    client = TestClient(app)
    for i in range(2):
        sign_up(client, f"new{i}@example.com")
    refused = client.post("/auth/register", json={"email": "new9@example.com",
                                                  "password": "correct horse battery"})  # fmt: skip
    assert refused.status_code == 429


def test_feedback_and_interactions_are_limited_per_user(client: TestClient, limits: Any) -> None:
    limits(feedback_user=(1, 3600), interactions_user=(1, 60))
    client.post("/me/feedback", json={"job_id": 10**12, "rating": 1})  # counted, then 404
    assert client.post("/me/feedback", json={"job_id": 1, "rating": 1}).status_code == 429
    client.post("/me/interactions", json={"job_id": 10**12, "type": "save"})
    assert client.post("/me/interactions", json={"job_id": 1, "type": "save"}).status_code == 429


# --- The assistant --------------------------------------------------------------------------


def new_chat(client: TestClient) -> int:
    return int(client.post("/me/agent/sessions").json()["id"])


def test_too_long_messages_are_refused_before_anything_is_stored(
    client: TestClient, db: Session
) -> None:
    chat = new_chat(client)
    for path in ("messages", "stream"):
        response = client.post(
            f"/me/agent/sessions/{chat}/{path}",
            json={"message": "x" * (MAX_MESSAGE_CHARS + 1), "client_message_id": "abcdefgh1"},
        )
        assert response.status_code == 422
    assert count(db, AgentMessage) == 0
    counted = select(func.count()).where(RateLimitCounter.name.like("agent%"))
    assert db.scalar(counted) == 0  # not even counted


def test_messages_are_limited_per_user(client: TestClient, limits: Any) -> None:
    limits(agent_message_user=(1, 600))
    chat = new_chat(client)
    assert (
        client.post(f"/me/agent/sessions/{chat}/messages", json={"message": "hi"}).status_code
        == 200
    )
    refused = client.post(f"/me/agent/sessions/{chat}/messages", json={"message": "hi again"})
    assert (refused.status_code, refused.json()["code"]) == (429, "rate_limited")


def test_a_retry_of_an_answered_message_is_not_counted(client: TestClient, limits: Any) -> None:
    limits(agent_message_user=(1, 600))
    chat = new_chat(client)
    body = {"message": "hi", "client_message_id": "retry-123"}
    first = client.post(f"/me/agent/sessions/{chat}/messages", json=body).json()
    again = client.post(f"/me/agent/sessions/{chat}/messages", json=body)
    assert again.status_code == 200
    assert again.json()["replayed"] is True
    assert again.json()["message_id"] == first["message_id"] is not None


def test_only_a_few_answers_run_at_once_for_one_user(client: TestClient, db: Session) -> None:
    busy = datetime.now(UTC) + timedelta(minutes=1)
    user_id = client.get("/auth/me").json()["id"]
    for _ in range(get_settings().max_concurrent_turns):
        db.add(AgentSession(user_id=user_id, busy_until=busy))
    db.flush()
    chat = new_chat(client)

    refused = client.post(f"/me/agent/sessions/{chat}/messages", json={"message": "hi"})

    assert (refused.status_code, refused.json()["code"]) == (429, "too_many_turns")
    assert "retry-after" in refused.headers
    assert count(db, AgentMessage) == 0


def test_a_busy_conversation_answers_409_with_a_code(client: TestClient, db: Session) -> None:
    chat = new_chat(client)
    found = db.get(AgentSession, chat)
    assert found is not None
    found.busy_until = datetime.now(UTC) + timedelta(minutes=1)
    db.flush()
    response = client.post(f"/me/agent/sessions/{chat}/messages", json={"message": "hi"})
    assert (response.status_code, response.json()["code"]) == (409, "busy")


# --- Headers --------------------------------------------------------------------------------


def test_every_response_has_the_security_headers(client: TestClient) -> None:
    for response in (client.get("/health"), client.get("/jobs/999999999"),
                     client.post("/auth/login", json={})):  # fmt: skip
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


def test_cross_site_changes_are_refused(client: TestClient) -> None:
    response = client.post("/me/feedback", json={"job_id": 1, "rating": 1},
                           headers={"Origin": "https://evil.example"})  # fmt: skip
    assert (response.status_code, response.json()["code"]) == (403, "cross_site")
