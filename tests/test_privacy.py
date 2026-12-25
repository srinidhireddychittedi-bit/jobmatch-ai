"""Data export, account deletion and retention (Phase 8A), with fictional people only."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Text, func, inspect, select, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from jobmatch_ai import maintenance, privacy
from jobmatch_ai.db.models import (
    AgentMemory,
    AgentMessage,
    AgentSession,
    AuthSession,
    Base,
    Feedback,
    IngestRun,
    Interaction,
    QueryLog,
    RecommendationImpression,
    RequestMetric,
    User,
)
from jobmatch_ai.ingest.skills import sync_vocabulary
from jobmatch_ai.profile.models import CandidateProfile
from jobmatch_ai.profile.store import save_profile
from tests.factories import PASSWORD, make_job, make_source, make_test_app, sign_up
from tests.fakes import FakeEmbedder

ALEX = "alex.example@example.com"  # fictional
SAM = "sam.sample@example.org"  # fictional
DELETE = {"password": PASSWORD, "confirmation": "DELETE"}


class Person:
    """A signed-in fictional user with something in every table that can hold their data."""

    def __init__(self, db: Session, app: Any, email: str, secret: str) -> None:
        sync_vocabulary(db)
        self.client = TestClient(app)
        self.id = sign_up(self.client, email)
        self.email, self.secret = email, secret
        embedder = FakeEmbedder()
        profile = CandidateProfile.model_validate({
            "target_titles": [f"Engineer {secret}"], "skills": [{"name": "python"}],
            "locations": ["Berlin"],
        })  # fmt: skip
        save_profile(db, self.id, profile, embedder)
        job = make_job(db, make_source(db))
        impression = RecommendationImpression(user_id=self.id, job_id=job.id, position=1,
                                              ranking="weighted", personalised=False)  # fmt: skip
        chat = AgentSession(user_id=self.id, title=f"Chat {secret}")
        db.add_all([impression, chat, Interaction(user_id=self.id, job_id=job.id, type="save"),
                    AgentMemory(user_id=self.id, kind="fact", content=f"Lives near {secret}"),
                    QueryLog(user_id=self.id, query=f"jobs near {secret}")])  # fmt: skip
        db.flush()
        message = AgentMessage(session_id=chat.id, role="user", content=f"I am {secret}")
        db.add(message)
        db.flush()
        db.add(Feedback(user_id=self.id, message_id=message.id, rating=1))
        db.add(Feedback(user_id=self.id, job_id=job.id, rating=-1, comment=f"Not {secret}"))
        db.flush()


@pytest.fixture
def app(db: Session) -> Any:
    return make_test_app(db)


@pytest.fixture
def alex(db: Session, app: Any) -> Person:
    return Person(db, app, ALEX, "Elm Street 4")


@pytest.fixture
def sam(db: Session, app: Any) -> Person:
    return Person(db, app, SAM, "Oak Lane 9")


# --- Export ----------------------------------------------------------------------------------


def test_export_has_the_users_data_and_nobody_elses(alex: Person, sam: Person) -> None:
    response = alex.client.get("/me/export")

    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    assert response.headers["cache-control"] == "no-store"
    data = response.json()
    tables = data["tables"]
    assert data["account_email"] == ALEX
    for table in ("user_profiles", "user_skills", "interactions", "recommendation_impressions",
                  "agent_sessions", "agent_messages", "agent_memories", "feedback", "query_log",
                  "auth_sessions"):  # fmt: skip
        assert tables[table], table
    assert tables["user_skills"][0]["skill_name"] == "python"
    assert alex.secret in response.text
    assert sam.secret not in response.text and SAM not in response.text
    assert all(row.get("user_id", alex.id) == alex.id for rows in tables.values() for row in rows)


def test_export_leaves_out_secrets_and_vectors(alex: Person) -> None:
    data = alex.client.get("/me/export").json()

    assert "password_hash" not in data["tables"]["users"][0]
    assert all("id" not in row for row in data["tables"]["auth_sessions"])
    assert all("embedding" not in row for row in data["tables"]["agent_memories"])
    assert "argon2" not in str(data)
    assert data["omitted"]


def test_export_needs_a_session(app: Any) -> None:
    assert TestClient(app).get("/me/export").status_code == 401


def test_every_table_with_a_user_is_exported() -> None:
    """A new table with user data must be added to the export (and checked for deletion)."""
    with_user = {table.name for table in Base.metadata.sorted_tables if "user_id" in table.c}
    assert with_user == {model.__tablename__ for model in privacy.USER_TABLES}


# --- Deletion --------------------------------------------------------------------------------


def rows_mentioning(db: Session, user_id: int, needles: list[str]) -> list[str]:
    """Every column that points at the user, or any text column that contains a needle."""
    found = []
    for table in Base.metadata.sorted_tables:
        for column in table.c:
            refers_to_user = any(fk.column.table.name == "users" for fk in column.foreign_keys)
            if refers_to_user or (table.name == "users" and column.name == "id"):
                n = db.scalar(select(func.count()).select_from(table).where(column == user_id))
                if n:
                    found.append(f"{table.name}.{column.name}")
            elif isinstance(column.type, Text | JSONB):
                for needle in needles:
                    n = db.scalar(select(func.count()).select_from(table).where(
                        func.cast(column, Text).contains(needle)))  # fmt: skip
                    if n:
                        found.append(f"{table.name}.{column.name} ~ {needle}")
    return found


def test_deleting_the_account_leaves_no_row_behind(db: Session, alex: Person, sam: Person) -> None:
    assert rows_mentioning(db, alex.id, [ALEX, alex.secret])  # the check finds real data

    response = alex.client.post("/me/account/delete", json=DELETE)

    assert response.status_code == 204
    assert rows_mentioning(db, alex.id, [ALEX, alex.secret]) == []
    assert "jobmatch_session" not in alex.client.cookies
    assert rows_mentioning(db, sam.id, [SAM, sam.secret])  # the other user is untouched
    assert sam.client.get("/auth/me").status_code == 200


def test_every_session_of_the_deleted_user_stops_working(db: Session, app: Any,
                                                          alex: Person) -> None:  # fmt: skip
    laptop = TestClient(app)
    assert laptop.post("/auth/login", json={"email": ALEX, "password": PASSWORD}).status_code == 200
    assert laptop.get("/auth/me").status_code == 200

    alex.client.post("/me/account/delete", json=DELETE)

    assert laptop.get("/auth/me").status_code == 401  # signed in elsewhere: out at once
    assert db.scalar(select(func.count()).select_from(AuthSession)) is not None
    assert laptop.post("/auth/login", json={"email": ALEX, "password": PASSWORD}).status_code == 401


def test_deletion_needs_the_password(db: Session, alex: Person) -> None:
    response = alex.client.post(
        "/me/account/delete", json={"password": "wrong password!", "confirmation": "DELETE"}
    )

    assert (response.status_code, response.json()["code"]) == (403, "wrong_password")
    assert db.get(User, alex.id) is not None
    assert alex.client.get("/auth/me").status_code == 200  # still signed in


@pytest.mark.parametrize("confirmation", ["delete", "yes", ""])
def test_deletion_needs_the_word_delete(db: Session, alex: Person, confirmation: str) -> None:
    response = alex.client.post(
        "/me/account/delete", json={"password": PASSWORD, "confirmation": confirmation}
    )

    assert response.status_code == 422
    assert db.get(User, alex.id) is not None


def test_deletion_needs_a_session_and_the_same_site(app: Any, alex: Person) -> None:
    assert TestClient(app).post("/me/account/delete", json=DELETE).status_code == 401
    response = alex.client.post(
        "/me/account/delete", json=DELETE, headers={"Origin": "https://evil.example"}
    )
    assert (response.status_code, response.json()["code"]) == (403, "cross_site")


def test_password_guessing_through_deletion_is_limited(db: Session, alex: Person) -> None:
    wrong = {"password": "wrong password!", "confirmation": "DELETE"}
    codes = [alex.client.post("/me/account/delete", json=wrong).status_code for _ in range(6)]

    assert codes == [403] * 5 + [429]
    assert alex.client.post("/me/account/delete", json=DELETE).status_code == 429
    assert db.get(User, alex.id) is not None


# --- Retention -------------------------------------------------------------------------------


def test_cleanup_deletes_only_what_is_past_its_period(db: Session, alex: Person) -> None:
    now = datetime.now(UTC)
    old, recent = now - timedelta(days=400), now - timedelta(days=1)
    db.add_all([
        QueryLog(query="old search", created_at=old), QueryLog(query="new search"),
        RequestMetric(minute=old, route="/search", method="POST", status_class=2, count=1,
                      latency_ms_sum=1, buckets=[1] + [0] * 9),
        AuthSession(id="ended-long-ago", user_id=alex.id, expires_at=old),
    ])  # fmt: skip
    stale = AgentSession(user_id=alex.id, title="old chat", created_at=old, updated_at=old)
    active = AgentSession(user_id=alex.id, title="old chat, new message", created_at=old,
                          updated_at=old)  # fmt: skip
    db.add_all([stale, active])
    db.flush()
    db.add(AgentMessage(session_id=active.id, role="user", content="hi", created_at=recent))
    db.flush()
    db.execute(text("UPDATE agent_sessions SET updated_at = :old WHERE id IN (:a, :b)"),
               {"old": old, "a": stale.id, "b": active.id})  # fmt: skip

    preview = maintenance.cleanup(db, now, dry_run=True)
    assert db.get(AgentSession, stale.id) is not None  # a dry run deletes nothing
    counts = maintenance.cleanup(db, now)

    assert preview["query_log"] == counts["query_log"] == 1
    assert counts["conversations"] == 1 and counts["request_metrics"] == 1
    assert counts["ended_sessions"] == 1
    db.expire_all()
    assert db.get(AgentSession, stale.id) is None
    assert db.get(AgentSession, active.id) is not None  # still in use
    assert db.scalars(select(QueryLog.query).where(QueryLog.query.like("%search"))).all() == [
        "new search"
    ]
    assert alex.client.get("/auth/me").status_code == 200  # live sessions are kept


def test_zero_days_keeps_data_forever(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    from jobmatch_ai.config import Settings

    settings = Settings(_env_file=None, retention_query_log_days=0, retention_ingest_run_days=0)
    monkeypatch.setattr(maintenance, "get_settings", lambda: settings)
    db.add(QueryLog(query="ancient", created_at=datetime(2020, 1, 1, tzinfo=UTC)))
    db.flush()

    counts = maintenance.cleanup(db, dry_run=True)

    assert "query_log" not in counts and "ingest_runs" not in counts


def test_running_ingest_runs_are_never_cleaned_up(db: Session) -> None:
    source = make_source(db)
    long_ago = datetime(2020, 1, 1, tzinfo=UTC)
    db.add_all(
        [
            IngestRun(source_id=source.id, status="running", started_at=long_ago),
            IngestRun(source_id=source.id, status="succeeded", started_at=long_ago),
        ]
    )
    db.flush()

    assert maintenance.cleanup(db, dry_run=True)["ingest_runs"] == 1


def test_inspector_sees_the_new_tables(db: Session) -> None:
    names = set(inspect(db.connection()).get_table_names())
    assert {"ingest_dead_letters", "request_metrics", "llm_usage"} <= names
