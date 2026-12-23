"""Retention: delete data older than its configured period (docs/privacy.md).

  uv run python -m jobmatch_ai.maintenance cleanup --dry-run   # count only
  uv run python -m jobmatch_ai.maintenance cleanup

The worker runs `cleanup` after each scheduled sync when started with --cleanup. Each period
is a JOBMATCH_RETENTION_*_DAYS setting; 0 keeps that data forever. Saved jobs, dismissals,
profiles, memories and feedback are kept until the user deletes them or the account: they are
what the user chose to keep. Feedback on an assistant answer goes with its conversation.
"""

import argparse
import json
import logging
import sys
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Delete, and_, delete, exists, func, or_, select
from sqlalchemy.orm import Session

from jobmatch_ai import ratelimit
from jobmatch_ai.config import get_settings
from jobmatch_ai.db.models import (
    AgentMessage,
    AgentSession,
    AuthSession,
    IngestRun,
    LlmUsage,
    QueryLog,
    RecommendationImpression,
    RequestMetric,
)
from jobmatch_ai.db.session import get_engine
from jobmatch_ai.logging_config import configure_logging

logger = logging.getLogger(__name__)


def _rules(now: datetime) -> list[tuple[str, int, Any]]:
    """(name, days, function of the cutoff returning a DELETE)."""
    s = get_settings()

    def conversations(cutoff: datetime) -> Delete:
        recent = exists().where(
            AgentMessage.session_id == AgentSession.id, AgentMessage.created_at >= cutoff
        )
        return delete(AgentSession).where(AgentSession.updated_at < cutoff, ~recent)

    return [
        ("query_log", s.retention_query_log_days,
         lambda c: delete(QueryLog).where(QueryLog.created_at < c)),
        ("conversations", s.retention_conversation_days, conversations),
        ("recommendation_impressions", s.retention_impression_days,
         lambda c: delete(RecommendationImpression).where(RecommendationImpression.shown_at < c)),
        ("request_metrics", s.retention_metrics_days,
         lambda c: delete(RequestMetric).where(RequestMetric.minute < c)),
        ("llm_usage", s.retention_metrics_days,
         lambda c: delete(LlmUsage).where(LlmUsage.minute < c)),
        ("ingest_runs", s.retention_ingest_run_days,
         lambda c: delete(IngestRun).where(IngestRun.started_at < c,
                                           IngestRun.status != "running")),
        ("ended_sessions", s.retention_session_days,
         lambda c: delete(AuthSession).where(or_(
             AuthSession.expires_at < c,
             and_(AuthSession.revoked_at.is_not(None), AuthSession.revoked_at < c)))),
    ]  # fmt: skip


def cleanup(session: Session, now: datetime | None = None, dry_run: bool = False) -> dict[str, int]:
    """Rows deleted (or, with dry_run, that would be) per rule. Commits unless dry_run."""
    now = now or datetime.now(UTC)
    counts: dict[str, int] = {}
    for name, days, statement_for in _rules(now):
        if days == 0:
            continue
        statement = statement_for(now - timedelta(days=days))
        if dry_run:
            table = statement.table
            counts[name] = (
                session.scalar(select(func.count()).select_from(table).where(statement.whereclause))
                or 0
            )
        else:
            counts[name] = session.execute(statement).rowcount  # type: ignore[attr-defined]
    if not dry_run:
        counts["rate_limit_windows"] = ratelimit.forget_old(session, now)
        session.commit()
    logger.info("retention cleanup", extra={"dry_run": dry_run, "deleted": counts})
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m jobmatch_ai.maintenance")
    commands = parser.add_subparsers(dest="command", required=True)
    clean = commands.add_parser("cleanup", help="delete data past its retention period")
    clean.add_argument("--dry-run", action="store_true", help="count, delete nothing")
    args = parser.parse_args(argv)
    configure_logging(get_settings().log_level)
    with Session(get_engine()) as session:
        print(json.dumps(cleanup(session, dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
