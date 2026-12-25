"""Dead letters: postings that keep failing the same step.

A posting that can't be stored, or whose LLM answer is unusable, would otherwise be tried again
on every run: wasted work, a log full of the same error, and for extraction, tokens paid for
nothing. After MAX_ATTEMPTS failures of the same content, the row gets `dead_at` and the sync
skips that posting.

- A success deletes the row.
- New content (another content_hash) starts again from one attempt: the source may have
  fixed the posting.
- `retry` (the CLI's `dead-letters retry`) clears `dead_at` and the count. It doesn't run
  anything itself: the next sync tries the posting again. That is safe because every step is
  idempotent (upsert by source and id, extraction cache by content).

Not dead letters: a source that is down or rate-limiting us. That isn't the posting's fault,
so it never blocks anything; the run fails and the next scheduled run tries again.
"""

from datetime import datetime

from sqlalchemy import case, delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from jobmatch_ai.db.models import IngestDeadLetter

MAX_ATTEMPTS = 3
MAX_ERROR_CHARS = 500


def record_failure(
    session: Session,
    source_id: int,
    task: str,
    external_id: str,
    content_hash: str | None,
    error: str,
    now: datetime,
) -> bool:
    """Count one failure. Returns True if the posting is now dead. The caller commits."""
    table = IngestDeadLetter.__table__
    statement = insert(IngestDeadLetter).values(
        source_id=source_id, task=task, external_id=external_id, content_hash=content_hash,
        attempts=1, error=error[:MAX_ERROR_CHARS], first_failed_at=now, last_failed_at=now,
    )  # fmt: skip
    same_content = table.c.content_hash.is_not_distinct_from(statement.excluded.content_hash)
    # Same content: one more attempt. Different content: start again at 1.
    attempts = case((same_content, table.c.attempts + 1), else_=1)
    upsert = statement.on_conflict_do_update(
        index_elements=["source_id", "task", "external_id"],
        set_={
            "attempts": attempts,
            "content_hash": statement.excluded.content_hash,
            "error": statement.excluded.error,
            "last_failed_at": now,
            "first_failed_at": case((same_content, table.c.first_failed_at), else_=now),
            "dead_at": case((attempts >= MAX_ATTEMPTS, now), else_=None),
        },
    ).returning(table.c.dead_at)
    return session.execute(upsert).scalar_one() is not None


def record_success(session: Session, source_id: int, task: str, external_id: str) -> None:
    session.execute(
        delete(IngestDeadLetter).where(
            IngestDeadLetter.source_id == source_id,
            IngestDeadLetter.task == task,
            IngestDeadLetter.external_id == external_id,
        )
    )


def load(session: Session, source_id: int, task: str) -> dict[str, tuple[str | None, bool]]:
    """external_id -> (content_hash, dead) for one source and task: one query per run."""
    rows = session.execute(
        select(
            IngestDeadLetter.external_id,
            IngestDeadLetter.content_hash,
            IngestDeadLetter.dead_at.is_not(None),
        ).where(IngestDeadLetter.source_id == source_id, IngestDeadLetter.task == task)
    )
    return {external_id: (content_hash, dead) for external_id, content_hash, dead in rows}


def is_dead(
    letters: dict[str, tuple[str | None, bool]], external_id: str, content_hash: str
) -> bool:
    """Dead for this content. Changed content is tried again."""
    letter = letters.get(external_id)
    return letter is not None and letter[1] and letter[0] == content_hash


def retry(session: Session, ids: list[int] | None = None) -> int:
    """Give dead postings (all, or these ids) a fresh set of attempts. The caller commits."""
    statement = update(IngestDeadLetter).where(IngestDeadLetter.dead_at.is_not(None))
    if ids is not None:
        statement = statement.where(IngestDeadLetter.id.in_(ids))
    return session.execute(statement.values(dead_at=None, attempts=0)).rowcount  # type: ignore[attr-defined, no-any-return]
