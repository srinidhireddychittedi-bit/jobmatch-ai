"""A user's own data: export all of it, or delete the account with all of it (docs/privacy.md).

Export: every row that belongs to the user, table by table, as JSON. Left out, and said so in
`omitted`: the password hash, session ids, and embedding vectors (384 numbers computed from
the profile or a memory; the text they come from is included).

Deletion: one DELETE of the user row. The foreign keys of every table that holds the user's
rows cascade (profile, skills, embeddings, interactions, impressions, conversations with their
messages, memories, feedback, sign-in sessions), all in the same transaction. Two things are
handled by hand first:
  - searches (`query_log`) keep anonymous rows when an account goes (SET NULL), but a search
    text can itself be personal ("jobs near <my street>"), so the user's searches are deleted;
  - wrong-password counters keyed by the email (stored as a hash) are deleted.
Because the sign-in sessions are deleted, every token of the user stops working at once,
on every device, without waiting for it to expire.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from pgvector.sqlalchemy import VECTOR
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from jobmatch_ai import accounts, ratelimit
from jobmatch_ai.db.models import (
    AgentMemory,
    AgentMessage,
    AgentSession,
    AuthSession,
    Base,
    Feedback,
    Interaction,
    ProfileEmbedding,
    QueryLog,
    RecommendationImpression,
    Skill,
    User,
    UserProfile,
    UserSkill,
)

SECRET_COLUMNS = {("users", "password_hash"), ("auth_sessions", "id")}
OMITTED = [
    "users.password_hash: a one-way hash of your password, useless to you and kept from anyone",
    "auth_sessions.id: the server's key for each sign-in; only start and end times are listed",
    "embedding columns: lists of 384 numbers computed from your profile and memories; the text "
    "they were computed from is included",
]
# Every table with a user_id. test_privacy.py checks that this covers the whole schema.
USER_TABLES: list[type[Base]] = [
    UserProfile, UserSkill, ProfileEmbedding, Interaction, RecommendationImpression,
    AgentSession, AgentMemory, Feedback, QueryLog, AuthSession,
]  # fmt: skip


def _value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def _row(table: str, columns: list[Any], obj: Any) -> dict[str, Any]:
    return {
        column.name: _value(getattr(obj, column.key))
        for column in columns
        if (table, column.name) not in SECRET_COLUMNS and not isinstance(column.type, VECTOR)
    }


def _rows(session: Session, model: type[Base], where: Any) -> list[dict[str, Any]]:
    table = model.__table__
    columns = list(table.columns)
    order = [column for column in columns if column.primary_key]
    objects = session.scalars(select(model).where(where).order_by(*order))
    return [_row(table.name, columns, obj) for obj in objects]  # type: ignore[attr-defined]


def export_user_data(session: Session, user_id: int, now: datetime) -> dict[str, Any]:
    user = session.get_one(User, user_id)
    tables: dict[str, list[dict[str, Any]]] = {"users": _rows(session, User, User.id == user_id)}
    for model in USER_TABLES:
        tables[model.__tablename__] = _rows(session, model, model.user_id == user_id)  # type: ignore[attr-defined]
    session_ids = select(AgentSession.id).where(AgentSession.user_id == user_id)
    tables["agent_messages"] = _rows(
        session, AgentMessage, AgentMessage.session_id.in_(session_ids)
    )
    skill_names = {
        skill_id: name
        for skill_id, name in session.execute(
            select(Skill.id, Skill.name).join(UserSkill).where(UserSkill.user_id == user_id)
        )
    }
    for row in tables["user_skills"]:
        row["skill_name"] = skill_names.get(row["skill_id"])
    return {
        "format": "jobmatch-export-1",
        "exported_at": now.isoformat(),
        "account_email": user.email,
        "omitted": OMITTED,
        "tables": tables,
    }


def delete_account(session: Session, user_id: int) -> None:
    """Delete the user and everything that belongs to them. The caller commits."""
    email = session.get_one(User, user_id).email
    session.execute(delete(QueryLog).where(QueryLog.user_id == user_id))
    ratelimit.reset(session, "login_fail_account", accounts.account_key(email))
    session.execute(delete(User).where(User.id == user_id))
    session.expunge_all()  # objects of deleted rows must not be written back
