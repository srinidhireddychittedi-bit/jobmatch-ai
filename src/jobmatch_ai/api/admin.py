"""GET /admin/stats: counts for an administrator, straight from the database.

Every metric says what it counts (`definition`) and, for a share, what it is a share of
(`denominator`). `value: null` means the app does not record this yet, which is different from
a measured 0. Only counts leave here: no profile, résumé, message text or search query.
The full dashboard, with charts and history, is Phase 8.
"""

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from jobmatch_ai.api.deps import AdminUserId, DbSession
from jobmatch_ai.config import get_settings

router = APIRouter(prefix="/admin", tags=["admin"])


class Metric(BaseModel):
    key: str
    group: str
    label: str
    value: int | float | None  # None: not recorded, not zero
    denominator: int | None = None  # set for a share; value is then a count of it
    definition: str


class Stats(BaseModel):
    generated_at: datetime
    metrics: list[Metric]
    jobs_by_source: list[dict[str, Any]]


def _one(db: Session, sql: str, **params: Any) -> int:
    return int(db.execute(text(sql), params).scalar_one() or 0)


# Users who did something the app records. Browsing without an account, or reading pages while
# signed in, leaves no row, so this is a lower bound.
ACTIVE = """
SELECT count(DISTINCT user_id) FROM (
  SELECT user_id FROM interactions WHERE created_at >= now() - make_interval(days => :days)
  UNION ALL SELECT user_id FROM recommendation_impressions
            WHERE shown_at >= now() - make_interval(days => :days)
  UNION ALL SELECT user_id FROM feedback WHERE created_at >= now() - make_interval(days => :days)
  UNION ALL SELECT s.user_id FROM agent_messages m JOIN agent_sessions s ON s.id = m.session_id
            WHERE m.role = 'user' AND m.created_at >= now() - make_interval(days => :days)
  UNION ALL SELECT user_id FROM query_log
            WHERE user_id IS NOT NULL AND created_at >= now() - make_interval(days => :days)
) AS activity
"""
# The latest save-or-dismiss per user and job: what the user decided last. Undo deletes the rows.
DECISIONS = """
SELECT type, count(*) FROM (
  SELECT DISTINCT ON (user_id, job_id) type FROM interactions
  WHERE type IN ('save', 'dismiss') ORDER BY user_id, job_id, created_at DESC, id DESC
) AS latest GROUP BY type
"""


@router.get("/stats")
def stats(db: DbSession, admin_id: AdminUserId) -> Stats:
    model = get_settings().embedding_model
    visible = "status = 'active' AND duplicate_of_id IS NULL"
    active_jobs = _one(db, f"SELECT count(*) FROM jobs WHERE {visible}")
    users = _one(db, "SELECT count(*) FROM users")
    decisions: dict[str, int] = {kind: n for kind, n in db.execute(text(DECISIONS))}
    feedback = {(kind, rating): n for kind, rating, n in db.execute(text(
        "SELECT CASE WHEN job_id IS NULL THEN 'answer' ELSE 'job' END, rating, count(*) "
        "FROM feedback GROUP BY 1, 2"
    )).all()}  # fmt: skip

    def m(key: str, group: str, label: str, value: int | float | None, definition: str,
          denominator: int | None = None) -> Metric:  # fmt: skip
        return Metric(key=key, group=group, label=label, value=value, denominator=denominator,
                      definition=definition)  # fmt: skip

    metrics = [
        m("jobs_active", "Jobs", "Active jobs", active_jobs,
          "Jobs with status 'active' that are not marked as a duplicate: what search shows."),
        m("jobs_expired", "Jobs", "Expired jobs",
          _one(db, "SELECT count(*) FROM jobs WHERE status = 'expired'"),
          "Jobs a sync found gone from their source, or past their closing date."),
        m("jobs_duplicates", "Jobs", "Duplicates hidden",
          _one(db, "SELECT count(*) FROM jobs WHERE duplicate_of_id IS NOT NULL"),
          "Postings recognised as the same job as another one; hidden from search."),
        m("embedding_coverage", "Jobs", "Active jobs with an embedding",
          _one(db, f"SELECT count(*) FROM jobs j WHERE {visible} AND EXISTS (SELECT 1 FROM "
                   "job_embeddings e WHERE e.job_id = j.id AND e.model_name = :model)",
               model=model),
          f"Active jobs with a vector from the configured model ({model}).", active_jobs),
        m("extraction_coverage", "Jobs", "Active jobs with LLM extraction",
          _one(db, f"SELECT count(*) FROM jobs WHERE {visible} AND extraction_hash IS NOT NULL"),
          "Active jobs whose structured fields were extracted by the LLM (any version of the "
          "text). The rest use the source's own fields.", active_jobs),
        m("skill_coverage", "Jobs", "Active jobs with at least one skill",
          _one(db, f"SELECT count(*) FROM jobs j WHERE {visible} AND EXISTS "
                   "(SELECT 1 FROM job_skills s WHERE s.job_id = j.id)"),
          "Active jobs linked to one or more skills of the vocabulary.", active_jobs),
        m("ingest_runs", "Ingestion", "Sync runs", _one(db, "SELECT count(*) FROM ingest_runs"),
          "All recorded syncs of all sources."),
        m("ingest_failed", "Ingestion", "Failed sync runs",
          _one(db, "SELECT count(*) FROM ingest_runs WHERE status = 'failed'"),
          "Runs that stopped with an error.", _one(db, "SELECT count(*) FROM ingest_runs")),
        m("ingest_job_failures", "Ingestion", "Postings that failed in runs",
          _one(db, "SELECT coalesce(sum(failed), 0) FROM ingest_runs"),
          "Sum of postings a run could not store or extract (a posting can fail in several runs)."),
        m("users", "Users", "Registered accounts", users, "Rows in users."),
        m("admins", "Users", "Administrators",
          _one(db, "SELECT count(*) FROM users WHERE is_admin"),
          "Accounts with the admin role (granted on the command line).", users),
        m("profiles", "Users", "Accounts with a saved profile",
          _one(db, "SELECT count(*) FROM user_profiles"), "Accounts that saved a profile.", users),
        m("active_7d", "Users", "Active accounts, last 7 days",
          _one(db, ACTIVE, days=7),
          "Accounts that searched, saw recommendations, saved, dismissed, gave feedback or "
          "wrote to the assistant. A lower bound: reading pages is not recorded.", users),
        m("active_30d", "Users", "Active accounts, last 30 days", _one(db, ACTIVE, days=30),
          "As above, over 30 days.", users),
        m("visitors", "Users", "Visitors without an account", None,
          "Not recorded: the app keeps no record of anonymous page views."),
        m("searches", "Use", "Searches", _one(db, "SELECT count(*) FROM query_log"),
          "All searches, with or without an account."),
        m("impressions", "Recommendations", "Recommendation impressions",
          _one(db, "SELECT count(*) FROM recommendation_impressions"),
          "One per job per recommendations list shown. A job shown again counts again."),
        m("saved", "Recommendations", "Saved (current)", decisions.get("save", 0),
          "User and job pairs whose latest decision is 'save'. Interest, not an application."),
        m("dismissed", "Recommendations", "Dismissed (current)", decisions.get("dismiss", 0),
          "User and job pairs whose latest decision is 'dismiss'."),
        m("apply_clicks", "Recommendations", "Clicks on 'apply' links",
          _one(db, "SELECT count(*) FROM interactions WHERE type = 'apply'"),
          "Opened the employer's page. Not proof of an application, still less of a hire."),
        m("hires", "Recommendations", "Applications and hires", None,
          "Not recorded: the app never learns whether anyone applied or was hired."),
        m("feedback_job_up", "Feedback", "Job feedback: relevant", feedback.get(("job", 1), 0),
          "Thumbs up on a job (one per user and job; changing it is not counted twice)."),
        m("feedback_job_down", "Feedback", "Job feedback: not relevant",
          feedback.get(("job", -1), 0), "Thumbs down on a job."),
        m("feedback_answer_up", "Feedback", "Answer feedback: helpful",
          feedback.get(("answer", 1), 0), "Thumbs up on an assistant answer."),
        m("feedback_answer_down", "Feedback", "Answer feedback: not helpful",
          feedback.get(("answer", -1), 0), "Thumbs down on an assistant answer."),
        m("conversations", "Assistant", "Conversations",
          _one(db, "SELECT count(*) FROM agent_sessions"), "Conversations that exist now; "
          "deleted ones are gone."),
        m("assistant_answers", "Assistant", "Answers",
          _one(db, "SELECT count(*) FROM agent_messages WHERE role = 'assistant' "
                   "AND (tool_calls ->> 'final')::boolean"),
          "Final answers to a user message, in conversations that still exist."),
        m("model_calls", "Assistant", "LLM calls",
          _one(db, "SELECT count(*) FROM agent_messages WHERE role = 'assistant' "
                   "AND model IS NOT NULL"),
          "Calls to the LLM provider by the assistant, in conversations that still exist."),
        m("tokens", "Assistant", "LLM tokens (input + output)",
          _one(db, "SELECT coalesce(sum(coalesce(input_tokens, 0) + coalesce(output_tokens, 0)),"
                   " 0) FROM agent_messages"),
          "As reported by the provider, in conversations that still exist."),
    ]  # fmt: skip
    by_source = db.execute(text(
        "SELECT s.name, count(j.id) FILTER (WHERE j.status = 'active' AND j.duplicate_of_id IS "
        "NULL) AS active, count(j.id) FILTER (WHERE j.status = 'expired') AS expired "
        "FROM sources s LEFT JOIN jobs j ON j.source_id = s.id GROUP BY s.name ORDER BY s.name"
    )).mappings()  # fmt: skip
    return Stats(generated_at=datetime.now(UTC), metrics=metrics,
                 jobs_by_source=[dict(row) for row in by_source])  # fmt: skip
