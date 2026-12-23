# Operations runbook

Phase 8A. How the running system is watched and looked after: the scheduled worker, what
happens when something fails, the metrics and what each one divides by, and the routine tasks
(secrets, sessions, dead letters, retention). Starting the system: [deploy.md](deploy.md).
Backups: [backup-restore.md](backup-restore.md).

Commands below assume `C=(docker compose -f docker-compose.prod.yml)` in zsh, or an alias.

## Scheduled ingestion

The worker container runs `python -m jobmatch_ai.ingest schedule --every 21600 --no-llm --cleanup`:
sync every source whose minimum interval has passed, run the retention cleanup, sleep 6 hours,
repeat until SIGTERM. Code: [ingest/__main__.py](../src/jobmatch_ai/ingest/__main__.py),
[ingest/sync.py](../src/jobmatch_ai/ingest/sync.py),
[ingest/deadletters.py](../src/jobmatch_ai/ingest/deadletters.py),
[ingest/http.py](../src/jobmatch_ai/ingest/http.py). Tests:
[test_ingest_reliability.py](../tests/test_ingest_reliability.py) (23 tests with simulated
sources; no real source is contacted by any test).

`--no-llm`: the schedule never calls the LLM. Extraction stays a manual command with its own
daily cap (`python -m jobmatch_ai.ingest extract`), as decided in Phase 2B. Embeddings are
computed locally by FastEmbed, so a scheduled sync costs nothing.

| Problem | What the code does |
|---|---|
| Two syncs at once (cron overlap, a manual run during the scheduled one) | A PostgreSQL **advisory lock** (`pg_try_advisory_lock(20261223)`) on its own connection. The second run logs "another sync is running; this one is skipped" and exits 0. The lock belongs to the database session, so it is released if the process dies, even by SIGKILL (tested by closing the holder's connection) |
| A run killed halfway | Each step commits and records `ingest_runs.stage` (`fetched`, `stored`, `expired`, `extracted`, `embedded`, `deduplicated`). Stored jobs stay stored; the next run upserts by `(source, external_id)` and skips unchanged content by `content_hash`, so nothing is duplicated. Its duplicate check covers every job embedded since the source's last *successful* run, not only this run's (this was a gap before 8A). Runs left as `running` are marked `abandoned` at the next start |
| A source is down (5xx, timeout) | Up to 3 attempts with exponential backoff and **equal jitter**: 0.5–1 s, 1–2 s, 2–4 s. Then the source's run is `failed`; other sources continue; no job is expired (a source that returned nothing proves nothing) |
| Rate limited (429) | `Retry-After` up to 30 s is respected. Longer: the source is given up for this run ("asked to wait N s; not retried in this run") and tried at the next scheduled run, so one source can't hold the worker for an hour |
| One posting always fails (bad data) | A **dead letter**: `ingest_dead_letters` counts failures per `(source, task, external_id)`. After 3 failures of the same content it is skipped (`skipped_dead` on the run). Changed content resets it; a success deletes the row |
| The LLM is down during a manual extraction | Not dead-lettered (it isn't the posting's fault). After 3 consecutive outages the extraction step stops for that run |
| The database is down | The run fails; the worker logs "scheduled run failed" and tries again next interval. It doesn't exit, so the container isn't restart-looping |
| A source's terms restrict timing | Each source's minimum interval is enforced in code whatever `--every` says; a run that would start in minute 00 of the hour (UTC) waits until minute 01, because Jobicy asks for that (tested) |
| Worker stuck | A heartbeat file in `/tmp` says by when the worker will write again (end of the current run + 3 h, or end of the sleep + 10 min). Later than that: the container is unhealthy |

Manual commands:

```bash
"${C[@]}" exec worker python -m jobmatch_ai.ingest sync                 # one sync now (lock-protected)
"${C[@]}" exec worker python -m jobmatch_ai.ingest dead-letters list
"${C[@]}" exec worker python -m jobmatch_ai.ingest dead-letters retry --id 12   # or --all
"${C[@]}" exec worker python -m jobmatch_ai.maintenance cleanup --dry-run
```

`dead-letters retry` resets the attempt count, so the next sync tries the posting again (3 more
attempts); it doesn't run anything itself. Measured with the worker container on 2026-12-23
(sources marked as recently synced, so nothing was fetched): it started healthy, skipped the 3
sources, the cleanup deleted 1 planted 100-day-old search row, and `docker compose stop worker`
ended it in under 1 s with exit code 0.

**What was not tested:** killing the worker container with SIGKILL in the middle of a real sync
against the real sources. The kill is simulated in tests (an exception after the `stored` step,
then a second run) and the lock release by closing the database connection. A real kill test
would contact the job sources and was not run.

## When a dependency fails

| Dependency down | Users see | Status endpoints | Tested by |
|---|---|---|---|
| LLM provider | Search works (filters read by rules), recommendations work with template summaries, the assistant says the AI is unavailable, résumé upload uses the rule-based reader | `/ready` 200, `"llm": "configured"` | `test_degradation.py`, `test_agent.py`, browser test "a save stays confirmed when the AI provider fails afterwards" |
| No LLM configured | Same as above | `/ready` 200, `"llm": "disabled"` | `test_ready.py`, the Compose smoke test (runs with `none`) |
| Job source | Nothing; the last stored jobs stay searchable | unchanged | `test_degradation.py`, `test_ingest_reliability.py` |
| Database | Pages load; anything needing data gives 503 `database_unavailable` with `Retry-After: 5` | `/health` 200, `/ready` 503 | `test_degradation.py`; measured with the Compose stack |

**Confirmed writes stay.** The assistant commits each confirmed action (save, dismiss, memory)
when it happens, so a later failure of the answer doesn't undo it, and the page says so
(`test_agent.py::test_a_saved_job_stays_saved_and_is_reported_when_the_answer_fails`, browser test).

Measured with the Compose stack on 2026-12-23, `docker compose stop db`: `/api/health` 200,
`/api/ready` 503, `/login` 200, a search 503 with `{"code": "database_unavailable"}`; the API was
reported unhealthy about 70 s later (three failed checks 30 s apart). After `start db`, `/ready`
answered 200 within 1 s and searches worked again, without restarting the API.

## Metrics

All numbers come from the database: the admin page (`/admin`, admins only) shows each one with
its definition and, where it is a share, its denominator. **Nothing is estimated from samples
and nothing is invented: a metric that isn't recorded shows "not recorded", not 0.** Counting started with
Phase 8A; earlier activity isn't included.

**How they are collected** ([metrics.py](../src/jobmatch_ai/metrics.py)). Each API process
counts in memory per minute: requests by route *template* (`/jobs/{job_id}`, never the real id),
method and status class (2xx…5xx), with total time and a histogram over 25, 50, 100, 250, 500,
1000, 2500, 5000, 10000 ms and above. A background thread adds these to `request_metrics` every
60 s (`JOBMATCH_METRICS_FLUSH_SECONDS`) with one upsert, so several processes add up instead of
overwriting each other. LLM calls go through `MeteredClient`
([llm/metered.py](../src/jobmatch_ai/llm/metered.py)), which every LLM client is wrapped in, and
land in `llm_usage` by minute, purpose, model and outcome. No user id, query text or IP address
is stored in either table.

| Metric (admin page) | Numerator | Denominator / unit |
|---|---|---|
| API requests, 24 h | Requests answered, all routes except `/health` and `/ready` | count |
| Server errors (5xx), 24 h | Answers with status 500–599 (including 503 during a database outage) | API requests, 24 h |
| Refused requests (4xx), 24 h | Answers with status 400–499 | API requests, 24 h |
| Mean response time, 24 h | Sum of time inside the API | API requests, 24 h (ms) |
| p95 response time, 24 h | Upper edge of the histogram bucket holding the 95th percentile | ms, "at most"; empty above 10 s |
| Failed readiness checks, 24 h | `/ready` answers with 503 | All `/ready` calls, 24 h (the API's health check calls it every 30 s) |
| Failed or abandoned syncs, 7 d | Source runs with status `failed` or `abandoned` | Source runs not `skipped`, 7 d |
| Postings in dead letters | Rows with `dead_at` set | count |
| Hours since the last successful sync | Now − latest `finished_at` of a `succeeded` run | hours |
| Sources not synced in 24 h | Sources without a `succeeded` run finishing in 24 h | All sources |
| Active jobs posted in 7 d | Active, not duplicate, `posted_at` in 7 days | Active jobs |
| Embedding coverage (indexing) | Active jobs with an embedding | Active jobs |
| Extraction coverage, skill coverage | Active jobs with LLM extraction / with at least one skill | Active jobs |
| LLM calls, 30 d | Calls from search filters, résumé reading, assistant, extraction | count, split by purpose in a table |
| LLM calls without an answer, 30 d | Calls that ended in an error after the client's retries | LLM calls, 30 d |
| LLM tokens, 30 d | Input + output tokens as reported by the provider | count |
| Mean LLM call time, 30 d | Total call time, failed calls included | LLM calls, 30 d (ms) |
| Estimated LLM cost, 30 d | Tokens × list price ([llm/pricing.py](../src/jobmatch_ai/llm/pricing.py)) | USD; an estimate, not a bill |
| Jobs shown in recommendations, 30 d | Distinct (user, job) pairs shown at least once | count |
| Click-through | Pairs whose job the user opened or clicked "apply" on at or after first being shown | Pairs shown, 30 d |
| Save rate | Pairs the user saved at or after first being shown | Pairs shown, 30 d |

Limits of these numbers (the click-through bound is also stated in its definition on the admin page):

- **There are no real users**, so the recommendation rates are empty or come from tests. They
  must not be reported as product results.
- Click-through is an upper bound: the job may have been opened from search, not from the
  recommendation.
- A process killed with SIGKILL loses up to one minute of counts (SIGTERM flushes them).
- Requests refused by the middleware before routing (413 body too large) are counted under
  the route `unmatched`.
- The p95 is a bucket edge, not an exact value.
- Admin statistics are counts only; no email, query, résumé or message appears (tested).

## Alerts

There is **no alerting service** in 8A (it would need an account; 8B). What to alert on once
there is one, from the metrics above or `docker compose ps`:

| Condition | Why |
|---|---|
| `/ready` not 200 for 2 minutes (external uptime check) | Database or API down |
| Hours since the last successful sync > 24 | Worker stopped, or every source failing |
| Failed syncs ≥ 2 in a row for one source | Source changed its API or blocks us |
| Server errors > 1% of requests over an hour | A bug or the database |
| Dead letters rising | A source changed its data format |
| LLM errors > 20% of calls over a day | Provider outage or quota |
| Disk usage of the database volume > 80% | Postgres stops writing when the disk is full |

## Routine tasks

**Rotate the session signing secret** (signs everyone out):

```bash
openssl rand -hex 32 > deploy/secrets/jobmatch_jwt_secret
"${C[@]}" up -d --force-recreate api
```

**Revoke every session without changing the secret** (for example after a suspected leak of a
session token): sessions are rows, so ending them is one update.

```bash
"${C[@]}" exec db psql -U jobmatch -d jobmatch -c "UPDATE auth_sessions SET revoked_at = now() WHERE revoked_at IS NULL"
```

**Rotate the app database password:**

```bash
new="$(openssl rand -hex 32)"
"${C[@]}" exec db psql -U jobmatch -d jobmatch -c "ALTER ROLE jobmatch_app PASSWORD '$new'"
printf '%s' "$new" > deploy/secrets/app_db_password
printf '%s' "postgresql+psycopg://jobmatch_app:$new@db:5432/jobmatch" > deploy/secrets/jobmatch_database_url
"${C[@]}" up -d --force-recreate api worker
```

**Enable the LLM:** write the key into `deploy/secrets/jobmatch_groq_api_key` (no newline
needed), set `JOBMATCH_LLM_PROVIDER=groq`, recreate api and worker. The worker still runs with
`--no-llm` unless its command is changed.

**Upgrade:** build new tags, back up ([backup-restore.md](backup-restore.md)), then
`"${C[@]}" up -d --wait` with the new `API_IMAGE`/`WEB_IMAGE`; migrate runs first. Rollback:
[deploy.md](deploy.md#rollback).

## Retention

`python -m jobmatch_ai.maintenance cleanup` deletes what is older than its period; the worker
runs it after every scheduled sync (`--cleanup`). `--dry-run` counts and deletes nothing.
Every period is a setting; `0` keeps that kind forever.

| Data | Setting | Default | Rule |
|---|---|---|---|
| Search log (`query_log`) | `JOBMATCH_RETENTION_QUERY_LOG_DAYS` | 90 | by `created_at` |
| Conversations with their messages | `JOBMATCH_RETENTION_CONVERSATION_DAYS` | 180 | no message in the period |
| Recommendation impressions | `JOBMATCH_RETENTION_IMPRESSION_DAYS` | 180 | by `shown_at` |
| Request and LLM metrics | `JOBMATCH_RETENTION_METRICS_DAYS` | 90 | by minute |
| Sync runs | `JOBMATCH_RETENTION_INGEST_RUN_DAYS` | 365 | never a `running` one |
| Ended sign-in sessions | `JOBMATCH_RETENTION_SESSION_DAYS` | 30 | expired or revoked that long ago |
| Rate-limit windows | fixed | 1 day | always |

Kept until the user deletes them or the account: profile, saved/dismissed jobs, memories,
feedback. Jobs are kept, marked expired when the source drops them. Why these periods:
[privacy.md](privacy.md#retention).
