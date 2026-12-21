"""Explicit feedback on jobs and assistant answers: validation, ownership, one per target."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import (
    AgentMessage,
    AgentSession,
    Feedback,
    Interaction,
    RecommendationImpression,
)
from tests.factories import make_job, make_source, make_test_app, make_user, sign_up


@pytest.fixture
def app(db: Session) -> Any:
    return make_test_app(db)


@pytest.fixture
def client(app: Any) -> TestClient:
    client = TestClient(app)
    client.user_id = sign_up(client)  # type: ignore[attr-defined]
    return client


@pytest.fixture
def job_id(db: Session) -> int:
    return make_job(db, make_source(db)).id


def answer(db: Session, user_id: int, final: bool = True) -> int:
    chat = AgentSession(user_id=user_id)
    db.add(chat)
    db.flush()
    message = AgentMessage(session_id=chat.id, role="assistant", content="An answer.",
                           tool_calls={"final": True} if final else None)  # fmt: skip
    db.add(message)
    db.flush()
    return message.id


def rows(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Feedback)) or 0


def test_job_feedback_is_stored_with_its_latest_impression(
    client: TestClient, db: Session, job_id: int
) -> None:
    user = client.user_id  # type: ignore[attr-defined]
    for position in (3, 1):
        db.add(RecommendationImpression(user_id=user, job_id=job_id, position=position,
                                        ranking="weighted", personalised=False))  # fmt: skip
        db.flush()
    latest = db.scalar(select(func.max(RecommendationImpression.id)))

    response = client.post("/me/feedback", json={"job_id": job_id, "rating": 1,
                                                 "reason": "skills_match"})  # fmt: skip

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["job_id"], body["rating"], body["reason"]) == (job_id, 1, "skills_match")
    assert body["impression_id"] == latest
    assert body["updated_at"] is None


def test_sending_again_changes_the_one_row(client: TestClient, db: Session, job_id: int) -> None:
    first = client.post("/me/feedback", json={"job_id": job_id, "rating": 1}).json()
    second = client.post("/me/feedback", json={"job_id": job_id, "rating": -1,
                                               "reason": "wrong_location",
                                               "comment": "  Too far away.  "}).json()  # fmt: skip

    assert second["id"] == first["id"]
    assert (second["rating"], second["comment"]) == (-1, "Too far away.")
    assert second["updated_at"] is not None
    assert rows(db) == 1


def test_feedback_is_not_an_interaction(client: TestClient, db: Session, job_id: int) -> None:
    """Explicit and implicit signals stay apart: a thumbs up does not save the job."""
    client.post("/me/feedback", json={"job_id": job_id, "rating": 1})

    assert db.scalar(select(func.count()).select_from(Interaction)) == 0


def test_answer_feedback_needs_your_own_final_answer(
    client: TestClient, app: Any, db: Session
) -> None:
    mine = answer(db, client.user_id)  # type: ignore[attr-defined]
    other = TestClient(app)
    theirs = answer(db, sign_up(other))
    step = answer(db, client.user_id, final=False)  # type: ignore[attr-defined]

    ok = client.post("/me/feedback", json={"message_id": mine, "rating": -1,
                                           "reason": "incorrect"})  # fmt: skip
    assert ok.status_code == 200
    for message_id in (theirs, step, 10**12):
        refused = client.post("/me/feedback", json={"message_id": message_id, "rating": 1})
        assert refused.status_code == 404
        assert refused.json()["code"] == "not_found"
    assert rows(db) == 1


@pytest.mark.parametrize(
    "body",
    [
        {"rating": 1},  # no target
        {"job_id": 1, "message_id": 1, "rating": 1},  # two targets
        {"job_id": 1, "rating": 0},
        {"job_id": 1, "rating": 5},
        {"job_id": 1, "rating": 1, "reason": "incorrect"},  # an answer reason on a job
        {"job_id": 1, "rating": 1, "reason": "<script>"},
        {"job_id": 1, "rating": 1, "comment": "x" * 501},
        {"job_id": 1, "rating": 1, "user_id": 2},  # not a field: the user is the session's
        {"job_id": -1, "rating": 1},
    ],
)
def test_invalid_feedback_is_refused_before_anything_is_stored(
    client: TestClient, db: Session, body: dict[str, Any]
) -> None:
    response = client.post("/me/feedback", json=body)

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_input"
    assert rows(db) == 0


def test_unknown_jobs_get_404(client: TestClient, db: Session) -> None:
    response = client.post("/me/feedback", json={"job_id": 10**12, "rating": 1})
    assert (response.status_code, response.json()["code"]) == (404, "job_not_found")


def test_list_and_delete_only_your_own(
    client: TestClient, app: Any, db: Session, job_id: int
) -> None:
    mine = client.post("/me/feedback", json={"job_id": job_id, "rating": 1}).json()
    other = TestClient(app)
    sign_up(other)
    theirs = other.post("/me/feedback", json={"job_id": job_id, "rating": -1}).json()

    assert [f["id"] for f in client.get("/me/feedback").json()] == [mine["id"]]
    assert [f["id"] for f in client.get(f"/me/feedback?job_id={job_id}").json()] == [mine["id"]]
    assert client.delete(f"/me/feedback/{theirs['id']}").status_code == 404
    assert client.delete(f"/me/feedback/{mine['id']}").status_code == 204
    assert rows(db) == 1


def test_the_database_allows_one_row_per_target(db: Session, job_id: int) -> None:
    user = make_user(db).id
    db.add(Feedback(user_id=user, job_id=job_id, rating=1))
    db.flush()
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(Feedback(user_id=user, job_id=job_id, rating=-1))
        db.flush()
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(Feedback(user_id=user, rating=1))  # no target
        db.flush()


def test_options_list_the_allowed_reasons(client: TestClient) -> None:
    options = client.get("/me/feedback/options").json()
    assert "skills_match" in options["job_reasons"]
    assert "incorrect" in options["answer_reasons"]
    assert options["max_comment_chars"] == 500
