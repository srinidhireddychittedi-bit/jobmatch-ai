# Phase 8 readiness checklist

**Update after Phase 8A (2026-12-23, uncommitted in the `phase-7d-ci` worktree):** ticked items
were built and checked locally; see [deploy.md](deploy.md), [operations.md](operations.md),
[privacy.md](privacy.md), [backup-restore.md](backup-restore.md) and
[security.md](security.md#phase-8a-security-review). Partly done, left unticked: the
worker-kill test is simulated in tests, not done by killing a container mid-sync against the
real sources; daily backups are a script with a suggested cron line, not scheduled anywhere and
not stored off the machine; "HTTPS" items wait for 8B. The table below is the audit from before
8A and is kept as it was.

Audit of the code on branch `phase-7d-ci` (based on `7ee8cd5`), 2026-12-23. Nothing has been
deployed and no service has been chosen or paid for. ✅ exists and is tested, ◐ partly there,
❌ missing. Items marked **approval** need your decision (cost, account or terms) before work starts.

## What exists today

| Area | State | Evidence |
|---|---|---|
| Container setup | ◐ | `docker-compose.yml` runs only the development database (pgvector/pg17, localhost-only port, named volume). No image for the API, the web app or the worker |
| Health checks | ✅ | `GET /health` (process up) and `GET /ready` (database reachable) in `api/app.py` |
| Logging | ✅ | One JSON line per record with a request id (`logging_config.py`) |
| Configuration | ✅ | Environment variables via pydantic-settings; production refuses to start without a signing secret of at least 32 characters (`config.py`) |
| Rate limits | ✅ | Stored in Postgres, so they hold across processes and restarts (`ratelimit.py`) |
| Scheduled ingestion | ◐ | `python -m jobmatch_ai.ingest sync` is cron-ready: per-source minimum interval, exit code 1 on failure. Nothing schedules it yet |
| CI | ◐ | `.github/workflows/ci.yml` passes locally; never run on GitHub |
| Deleting personal data | ◐ | Résumé/profile (`DELETE /profile`) and memories (`DELETE /memories`) can be deleted; 10 foreign keys to users cascade. **No account deletion endpoint** |
| Data export | ❌ | No endpoint for a user to download their data |
| Backups | ❌ | No backup or restore procedure; the development data lives in one Docker volume |
| Monitoring and alerts | ❌ | Logs only; no metrics, no alert when ingestion or the API fails |
| Query-log retention | ❌ | `query_logs` and agent conversations are kept forever |

## Checklist

### API
- [x] Dockerfile for the API: `uv sync --locked --no-dev`, non-root user, `uvicorn` with a fixed
      number of workers, `HEALTHCHECK` on `/health`.
- [x] Run migrations as a separate release step (`alembic upgrade head`), never on app startup.
- [x] Production settings checklist: `JOBMATCH_ENVIRONMENT=production`, own `JWT_SECRET`,
      `WEB_ORIGINS` = the real web address only, secure cookies over HTTPS.
- [x] Load the embedding model once at startup and include it in the image, so the first
      request doesn't download 67 MB.
- [x] Graceful shutdown: finish in-flight requests on SIGTERM (uvicorn's timeout).

### Web application
- [x] Dockerfile for Next.js standalone output (`output: "standalone"`), `next start` behind HTTPS.
- [x] `API_URL` points at the internal API address; the browser never talks to the API directly
      (current design, keep it).
- [x] Check that the security headers tested in `e2e/reliability.spec.ts` survive the host's proxy.

### Scheduled ingestion
- [x] A worker image (same as the API image, different command) run by the host's cron.
- [ ] Prove "killing the worker halfway loses nothing" (roadmap acceptance test): kill it during a
      sync and check the next run completes and duplicates nothing.
- [ ] Alert when a sync exits 1 twice in a row.
- [ ] **Approval:** re-read Arbeitnow's non-commercial condition, Jobicy's and Remotive's terms,
      and Groq's terms before any public deployment (roadmap 8B).
- [x] Keep the LLM extraction backfill a manual command with its daily cap; never on the schedule
      by default.

### Database and backups
- [ ] **Approval:** managed Postgres with pgvector, or a self-managed VM.
- [ ] Daily `pg_dump --format=custom`, kept for 7 to 30 days, stored outside the database host.
- [x] A restore rehearsal into a fresh database, then `alembic current`, row counts and a search:
      the roadmap requires that a restore "has been tried".
- [x] Separate database users: the app user can't drop tables; migrations run as the owner.

### Observability
- [ ] Ship the JSON logs to the host's log viewer; search by request id.
- [x] A few metrics: request rate, error rate and p95 latency per route; LLM calls, tokens and
      failures; last successful sync per source.
- [ ] Uptime check on `/ready` with an alert (email is enough).
- [ ] An error budget for the assistant: share of answers that fall back to the template.

### Privacy
- [x] Account deletion endpoint, plus a test that checks no row with the user's id remains in any
      table (roadmap acceptance test).
- [x] Data export endpoint (profile, saved and dismissed jobs, memories, conversations) as JSON.
- [x] Retention: delete query logs and agent conversations after a fixed period (for example 90
      days), with a scheduled job and a test.
- [x] A short privacy notice: what is stored, why, how long, and that résumés go to the LLM
      provider when the assistant is used.
- [x] Logs never contain résumé text, passwords or tokens (spot-check the JSON formatter's
      `extra` fields).

### Failure recovery
- [x] Document what happens when Groq is down: search falls back to rules, the assistant to its
      template answers, extraction stops (already built and tested in 5 and 6C; write it up for
      operators).
- [x] Database down: `/ready` fails, so the host stops sending traffic; check the web app shows
      the friendly error page.
- [x] Rollback: deploy by image tag, so the previous tag can be redeployed; migrations must be
      backward-compatible for one release.
- [x] A runbook page: restart, restore, rotate secrets, revoke all sessions.

### Before going public (8B, blocked)
- [ ] **Approval:** host, monthly cost ceiling, accounts, domain.
- [ ] Source attribution on every job card as each source's terms require.
- [ ] Load test at a modest level (for example 20 concurrent users) with the LLM stubbed.
