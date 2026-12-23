"""GET /admin/stats: counts for an administrator, straight from the database.

Every metric says what it counts (`definition`) and, for a share, what it is a share of
(`denominator`). `value: null` means the app does not record this yet (or, for an average,
that there was nothing to average), which is different from a measured 0. Only counts leave
here: no profile, résumé, message text, search query, route with an id, or credential.

Request and LLM counts come from metrics.py (each API process adds its counts once a minute),
so they lag by up to a minute and start on the day 8A was deployed: nothing before that was
recorded, and nothing is estimated to fill the gap.
"""

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from jobmatch_ai.api.deps import AdminUserId, DbSession
from jobmatch_ai.config import get_settings
from jobmatch_ai.metrics import LATENCY_BUCKETS_MS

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
    llm_by_purpose: list[dict[str, Any]]


def _one(db: Session, sql: str, **params: Any) -> int:
    return int(db.execute(text(sql), params).scalar_one() or 0)


def _p95(buckets: list[int]) -> float | None:
    """The upper bound of the latency bucket holding the 95th percentile (an estimate from
    bucket counts, rounded up). None without requests."""
    total = sum(buckets)
    if total == 0:
        return None
    running = 0
    for bound, count in zip([*LATENCY_BUCKETS_MS, None], buckets, strict=True):
        running += count
        if running >= 0.95 * total:
            return float(bound) if bound is not None else float("inf")
    return None


OPS_ROUTES = "('/health', '/ready')"
# Requests of the last 24 hours, health checks left out: they are machines, not users.
REQUESTS = f"""
SELECT status_class, sum(count) AS n, sum(latency_ms_sum) AS ms FROM request_metrics
WHERE minute >= now() - interval '24 hours' AND route NOT IN {OPS_ROUTES} GROUP BY status_class
"""
REQUEST_BUCKETS = f"""
SELECT coalesce(array_agg(total ORDER BY i), '{{}}') FROM (
  SELECT i, sum(b) AS total FROM request_metrics, unnest(buckets) WITH ORDINALITY AS t(b, i)
  WHERE minute >= now() - interval '24 hours' AND route NOT IN {OPS_ROUTES} GROUP BY i
) AS per_bucket
"""
# Each user and job shown in recommendations in the last 30 days, once, from the first time.
SHOWN_PAIRS = """
WITH shown AS (
  SELECT user_id, job_id, min(shown_at) AS first_shown FROM recommendation_impressions
  WHERE shown_at >= now() - interval '30 days' GROUP BY user_id, job_id
)
SELECT count(*) AS pairs,
  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM interactions i WHERE i.user_id = s.user_id
    AND i.job_id = s.job_id AND i.type IN ('view', 'apply') AND i.created_at >= s.first_shown))
    AS opened,
  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM interactions i WHERE i.user_id = s.user_id
    AND i.job_id = s.job_id AND i.type = 'save' AND i.created_at >= s.first_shown)) AS saved
FROM shown s
"""
LLM_30D = """
SELECT purpose, sum(calls) AS calls, sum(calls) FILTER (WHERE outcome = 'error') AS errors,
  sum(input_tokens) AS input_tokens, sum(output_tokens) AS output_tokens,
  sum(latency_ms_sum) AS latency_ms, sum(cost_usd) AS cost_usd
FROM llm_usage WHERE minute >= now() - interval '30 days' GROUP BY purpose ORDER BY purpose
"""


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
    metrics += _operations(db, active_jobs, m)
    by_source = db.execute(text(
        "SELECT s.name, count(j.id) FILTER (WHERE j.status = 'active' AND j.duplicate_of_id IS "
        "NULL) AS active, count(j.id) FILTER (WHERE j.status = 'expired') AS expired, "
        "(SELECT max(r.finished_at) FROM ingest_runs r WHERE r.source_id = s.id "
        " AND r.status = 'succeeded') AS last_success_at, "
        "(SELECT r.status FROM ingest_runs r WHERE r.source_id = s.id AND r.status <> 'skipped' "
        " ORDER BY r.started_at DESC LIMIT 1) AS last_status, "
        "(SELECT count(*) FROM ingest_dead_letters d WHERE d.source_id = s.id "
        " AND d.dead_at IS NOT NULL) AS dead_letters "
        "FROM sources s LEFT JOIN jobs j ON j.source_id = s.id GROUP BY s.id, s.name "
        "ORDER BY s.name"
    )).mappings()  # fmt: skip
    llm = [
        {"purpose": row.purpose, "calls": int(row.calls), "errors": int(row.errors or 0),
         "tokens": int(row.input_tokens + row.output_tokens),
         "mean_latency_ms": round(row.latency_ms / row.calls) if row.calls else None,
         "estimated_cost_usd": round(float(row.cost_usd), 4)}
        for row in db.execute(text(LLM_30D))
    ]  # fmt: skip
    return Stats(generated_at=datetime.now(UTC), metrics=metrics,
                 jobs_by_source=[dict(row) for row in by_source],
                 llm_by_purpose=llm)  # fmt: skip


def _operations(db: Session, active_jobs: int, m: Any) -> list[Metric]:
    """Service health, freshness, LLM use and recommendation engagement (Phase 8A)."""
    requests = {row.status_class: row for row in db.execute(text(REQUESTS))}
    total = sum(int(row.n) for row in requests.values())
    latency_sum = sum(float(row.ms) for row in requests.values())
    buckets = [int(b) for b in db.execute(text(REQUEST_BUCKETS)).scalar_one()]
    ready = {row[0]: int(row[1]) for row in db.execute(text(
        "SELECT status_class, sum(count) FROM request_metrics WHERE route = '/ready' "
        "AND minute >= now() - interval '24 hours' GROUP BY status_class"))}  # fmt: skip
    runs_7d = _one(db, "SELECT count(*) FROM ingest_runs WHERE status <> 'skipped' "
                       "AND started_at >= now() - interval '7 days'")  # fmt: skip
    since_success = db.execute(text(
        "SELECT extract(epoch FROM now() - max(finished_at)) / 3600 FROM ingest_runs "
        "WHERE status = 'succeeded'")).scalar_one()  # fmt: skip
    sources = _one(db, "SELECT count(*) FROM sources")
    llm = db.execute(text(
        "SELECT coalesce(sum(calls), 0), coalesce(sum(calls) FILTER (WHERE outcome = 'error'), 0),"
        " coalesce(sum(input_tokens + output_tokens), 0), coalesce(sum(latency_ms_sum), 0), "
        "coalesce(sum(cost_usd), 0) FROM llm_usage WHERE minute >= now() - interval '30 days'"
    )).one()  # fmt: skip
    calls = int(llm[0])
    pairs = db.execute(text(SHOWN_PAIRS)).one()
    p95 = _p95(buckets)
    return [
        m("api_requests_24h", "Service", "API requests, last 24 hours", total,
          "Requests answered by the API, all routes except the /health and /ready checks. "
          "Counted since metrics were added (Phase 8A)."),
        m("api_server_errors_24h", "Service", "Server errors (5xx), last 24 hours",
          int(requests[5].n) if 5 in requests else 0,
          "Answers with status 500-599, including 503 while the database was unreachable.",
          total),
        m("api_client_errors_24h", "Service", "Refused requests (4xx), last 24 hours",
          int(requests[4].n) if 4 in requests else 0,
          "Answers with status 400-499: invalid input, not signed in, rate limited, not found. "
          "Mostly expected; a sudden rise is worth a look.", total),
        m("api_mean_latency_ms_24h", "Service", "Mean response time (ms), last 24 hours",
          round(latency_sum / total, 1) if total else None,
          "Time from receiving a request to the answer, measured inside the API (no network). "
          "Streamed assistant answers count until the stream starts."),
        m("api_p95_latency_ms_24h", "Service", "95th percentile response time (ms), at most",
          None if p95 is None or p95 == float("inf") else p95,
          "95% of the requests above took at most this long. Estimated from latency buckets "
          f"{', '.join(map(str, LATENCY_BUCKETS_MS))} ms, so it is the bucket's upper bound; "
          "empty if there were no requests or the bucket is the open one above 10,000 ms."),
        m("db_ready_failures_24h", "Database", "Failed readiness checks, last 24 hours",
          ready.get(5, 0), "Calls of /ready that found the database unreachable (503). The "
          "production setup calls /ready every 30 s (docker-compose.prod.yml).",
          sum(ready.values())),
        m("ingest_failed_7d", "Ingestion", "Failed or abandoned syncs, last 7 days",
          _one(db, "SELECT count(*) FROM ingest_runs WHERE status IN ('failed', 'abandoned') "
                   "AND started_at >= now() - interval '7 days'"),
          "Source syncs that stopped with an error, or whose process was stopped before they "
          "finished. Skipped runs (synced recently) are not counted.", runs_7d),
        m("dead_letters", "Ingestion", "Postings in dead letters",
          _one(db, "SELECT count(*) FROM ingest_dead_letters WHERE dead_at IS NOT NULL"),
          "Postings that failed the same step 3 times and are no longer tried. "
          "`python -m jobmatch_ai.ingest dead-letters retry` lets the next sync try again."),
        m("hours_since_sync", "Freshness", "Hours since the last successful sync",
          round(float(since_success), 1) if since_success is not None else None,
          "Time since any source last synced successfully. Empty: no successful sync yet."),
        m("sources_stale", "Freshness", "Sources not synced successfully in 24 hours",
          _one(db, "SELECT count(*) FROM sources s WHERE NOT EXISTS (SELECT 1 FROM ingest_runs r "
                   "WHERE r.source_id = s.id AND r.status = 'succeeded' "
                   "AND r.finished_at >= now() - interval '24 hours')"),
          "Each source's minimum interval is 6 hours or less, so a working worker syncs every "
          "source at least once a day.", sources),
        m("jobs_posted_7d", "Freshness", "Active jobs posted in the last 7 days",
          _one(db, "SELECT count(*) FROM jobs WHERE status = 'active' AND duplicate_of_id IS NULL"
                   " AND posted_at >= now() - interval '7 days'"),
          "By the posting date the source gives. Jobs without a date are not counted.",
          active_jobs),
        m("llm_calls_30d", "LLM", "LLM calls, last 30 days", calls,
          "Requests to the LLM provider from every part of the app (search filters, résumé "
          "reading, assistant, extraction), counted since Phase 8A."),
        m("llm_errors_30d", "LLM", "LLM calls without an answer, last 30 days", int(llm[1]),
          "Calls that ended in an error after the client's retries (outage, rate limit, "
          "timeout). The app then fell back to rules or a template.", calls),
        m("llm_tokens_30d", "LLM", "LLM tokens (input + output), last 30 days", int(llm[2]),
          "As reported by the provider."),
        m("llm_mean_latency_ms_30d", "LLM", "Mean LLM call time (ms), last 30 days",
          round(float(llm[3]) / calls) if calls else None,
          "From sending the request to the answer, failed calls included."),
        m("llm_cost_estimate_30d", "LLM", "Estimated LLM cost (USD), last 30 days",
          round(float(llm[4]), 4),
          "Tokens times the provider's list price (llm/pricing.py). An estimate, not a bill: "
          "on the free plan nothing is charged."),
        m("rec_pairs_30d", "Recommendations", "Jobs shown in recommendations, last 30 days",
          int(pairs.pairs), "Distinct user and job pairs shown at least once. A job shown to "
          "the same user again is counted once."),
        m("rec_open_rate_30d", "Recommendations", "Shown jobs later opened (click-through)",
          int(pairs.opened), "Pairs above whose job the user opened or whose apply link they "
          "clicked at or after the first time it was shown. The opening may have come from "
          "another page (search, saved jobs), so this is an upper bound.", int(pairs.pairs)),
        m("rec_save_rate_30d", "Recommendations", "Shown jobs later saved (save rate)",
          int(pairs.saved), "Pairs above that the user saved at or after the first time it was "
          "shown (the save may have been undone since).", int(pairs.pairs)),
    ]  # fmt: skip
