# Running the production setup

Phase 8A. How to build the images and run the whole system on **one machine**, with the same
containers a server would run. Nothing has been deployed anywhere: this was tested only on a
laptop, on a local port, over plain HTTP. Choosing a host, a domain and HTTPS is Phase 8B and
needs approval first.

Files: [Dockerfile](../Dockerfile) (API, worker and migrations),
[web/Dockerfile](../web/Dockerfile), [docker-compose.prod.yml](../docker-compose.prod.yml),
[deploy/Caddyfile](../deploy/Caddyfile),
[deploy/postgres-init/10-app-role.sh](../deploy/postgres-init/10-app-role.sh),
[scripts/make-secrets.sh](../scripts/make-secrets.sh),
[scripts/smoke_test.py](../scripts/smoke_test.py).
Day-to-day running: [operations.md](operations.md). Backups: [backup-restore.md](backup-restore.md).

`docker-compose.yml` stays the development file: it only starts a database for `uv run` and
`npm run dev`. The production file is separate so that neither can break the other.

## Architecture

```text
                    browser
                       │  http://127.0.0.1:8480   (8B: https://<domain>, ports 80/443)
┌──────────────────────┼──────────────────────────────────────────── network "web" ─┐
│                ┌─────▼─────┐   the only published port; overwrites X-Forwarded-For │
│                │   proxy   │   Caddy 2.11, user 65534, request body ≤ 6 MB          │
│                └─────┬─────┘                                                       │
│                ┌─────▼─────┐   Next.js standalone server, user node                 │
│                │    web    │   pages; forwards /api/* to the API                    │
│                └─────┬─────┘                                                       │
│                ┌─────▼─────┐   FastAPI + uvicorn (2 processes), user app (10001)    │
│                │    api    │   connects as jobmatch_app (rows only, no DDL)         │
│                └─────┬─────┘                    ┌──────────┐ profile "worker":      │
│                      │                          │  worker  │ same image, scheduled  │
│                      │                          └────┬─────┘ sync + retention      │
└──────────────────────┼───────────────────────────────┼──────────────────────────────┘
┌──────────────────────┼───────────────────────────────┼───── network "data" (internal) ─┐
│                ┌─────▼───────────────────────────────▼─┐   ┌─────────┐                  │
│                │  db: PostgreSQL 17 + pgvector 1.0.0    │◄──┤ migrate │ runs once, as   │
│                │  volume pgdata; no published port      │   └─────────┘ the owner role  │
│                └────────────────────────────────────────┘                                │
└──────────────────────────────────────────────────────────────────────────────────────────┘
secrets: files in deploy/secrets/ → mounted read-only at /run/secrets/<name>
```

- **The database has no route to the internet and no published port.** The `data` network is
  `internal: true`, so only containers attached to it (migrate, api, worker) can reach it.
- **Only the proxy has a published port**, and only on 127.0.0.1 in 8A.
- The API and the worker are also on `web`, because they need the internet: the API for the
  LLM provider (if enabled), the worker for the job sources.

## Why these choices

| Decision | Reason | Cost |
|---|---|---|
| One Python image for api, worker and migrate | One build, one set of dependencies to scan; the command differs | The worker image carries the web server's packages |
| Migrations as a separate one-shot container | Two API processes starting at once would both try to migrate; a failed migration stops the start (`service_completed_successfully`) | One more container in the file |
| Embedding and reranking models inside the image | The first search doesn't download 90 MB; the container works without internet (`HF_HUB_OFFLINE=1`) | Image is 945 MB |
| Next.js `standalone` output | Copies only the files the server needs; no `npm` in the final image | Only enabled with `NEXT_OUTPUT=standalone`, so `next start` and the browser tests are unchanged |
| Caddy in front | Overwrites `X-Forwarded-For`, hides the `Server` header, limits body size, and in 8B gets HTTPS certificates by itself | One more container |
| Secrets as files, not environment variables | Environment variables show up in `docker inspect`, in crash reports and in child processes | A secrets directory to manage |
| Two database roles | A bug or injection in the app can't drop or alter tables | The init script runs only when the volume is created |
| Docker Compose, not Kubernetes | One machine is enough for this project and can be explained in full | No automatic failover |

## Images

**API** ([Dockerfile](../Dockerfile)), four stages:

1. `uv`: the pinned uv binary, copied from its official image.
2. `build`: `uv sync --locked --no-dev --no-install-project` first (dependencies only, so this
   layer is cached until `uv.lock` changes), then the project itself, `--no-editable`.
   `--locked` fails the build if `uv.lock` doesn't match `pyproject.toml`.
3. `models`: downloads `BAAI/bge-small-en-v1.5` and `Xenova/ms-marco-MiniLM-L-6-v2` to
   `/opt/models`.
4. `runtime`: `python:3.12-slim` with only `/app/.venv` and `/opt/models` copied in. Files are
   owned by root and the process runs as `app` (uid 10001), so it can't change its own code.

The command is `uvicorn ... --workers 2 --no-proxy-headers --timeout-graceful-shutdown 20`.
`--no-proxy-headers`: uvicorn must not believe `X-Forwarded-For` itself; the app does that,
only from the trusted network ([security.md](security.md#which-address-is-the-client)).

**Web** ([web/Dockerfile](../web/Dockerfile)): `npm ci` from `package-lock.json`, `next build`
with `API_URL=http://api:8000` (a build argument: Next.js writes rewrites into the build), and a
final stage with `server.js`, `.next/static` and `public`, run as `node`.

Every base image is pinned by digest, so a rebuild uses the same bytes until the digest is
changed on purpose. Measured on 2026-12-23 (Apple Silicon laptop, Colima, warm cache):

| Image | Size | Build |
|---|---|---|
| `jobmatch-api` | 945 MB | 35.6 s first time in this session, 30 s after a one-line change in the models stage |
| `jobmatch-web` | 400 MB | 24.7 s |

## Configuration

Set in the shell or in a `.env` file **next to** `docker-compose.prod.yml` (Compose reads it for
`${...}` substitution only; it isn't copied into any container).

| Variable | Default | Meaning |
|---|---|---|
| `API_IMAGE`, `WEB_IMAGE` | `jobmatch-api:local`, `jobmatch-web:local` | Image tags to run. Rollback = an older tag |
| `HTTP_PORT` | `8480` | Local port of the proxy (127.0.0.1 only) |
| `JOBMATCH_WEB_ORIGINS` | `["http://localhost:8480", "http://127.0.0.1:8480"]` | Addresses allowed to send changes (CSRF check); in 8B the real `https://` address only |
| `JOBMATCH_LLM_PROVIDER` | `none` | `groq` enables the LLM; the key must be in `deploy/secrets/jobmatch_groq_api_key` |
| `JOBMATCH_LOG_LEVEL` | `INFO` | |
| `INGEST_EVERY_SECONDS` | `21600` (6 h) | Pause between the worker's syncs |

Fixed in the Compose file: `JOBMATCH_ENVIRONMENT=production` (refuses to start without a signing
secret of 32+ characters and sets `Secure` cookies), `JOBMATCH_SECRETS_DIR=/run/secrets`,
`JOBMATCH_TRUSTED_PROXIES=["172.30.0.0/24"]` (the `web` network). Retention periods and the
metrics interval can be added under `environment:` (names in [operations.md](operations.md)).

**Secrets** (one file each in `deploy/secrets/`, created by `scripts/make-secrets.sh`):

| File | Read by | Contents |
|---|---|---|
| `postgres_password` | db | Owner (`jobmatch`) password |
| `app_db_password` | db init script | `jobmatch_app` password |
| `migrate_database_url` | migrate, mounted as `jobmatch_database_url` | URL with the owner role |
| `jobmatch_database_url` | api, worker | URL with the `jobmatch_app` role |
| `jobmatch_jwt_secret` | api | Session signing secret |
| `jobmatch_groq_api_key` | api, worker | Empty by default: no LLM |

The settings class reads `/run/secrets/<setting name>` when the variable isn't set in the
environment (pydantic-settings `secrets_dir`). The order is: environment variable, then `.env`,
then the secret file (tested in `test_config.py`). The directory is mode 700 and ignored by Git.
Verified: `docker inspect` of every container shows no secret value, and `docker history` of
both images contains none.

## Start

```bash
# 1. Images (tag them; the tag is how you roll back)
docker build -t jobmatch-api:2026-12-23 .
docker build -t jobmatch-web:2026-12-23 web
export API_IMAGE=jobmatch-api:2026-12-23 WEB_IMAGE=jobmatch-web:2026-12-23

# 2. Secrets, once
scripts/make-secrets.sh

# 3. Everything except the worker; --wait returns when all health checks pass
docker compose -f docker-compose.prod.yml up -d --wait

# 4. Check it from outside, through the proxy (stdlib only, no dependencies)
python3 scripts/smoke_test.py http://127.0.0.1:8480

# 5. Optional: the scheduled worker (contacts the real job sources)
docker compose -f docker-compose.prod.yml --profile worker up -d worker

# Admin account (the CLI from Phase 6B)
docker compose -f docker-compose.prod.yml exec api python -m jobmatch_ai.admin grant you@example.org
```

Start order, enforced by `depends_on`: db healthy → migrate exits 0 → api healthy (`/ready`) →
web healthy → proxy. Measured: `up -d --wait` from images to all healthy took 56 s on a new
volume (2026-12-23), most of it the database's first initialisation and the API loading models.

`scripts/smoke_test.py` makes 15 checks against the running stack and is also the CI check:
health through all three hops, readiness, the login page, the nonce content security policy,
the hidden `Server` header, API security headers after both proxies, registration, cookie
flags (`Secure`, `HttpOnly`, `SameSite=Strict`), a signed-in request, a search, a refused
cross-site change, data export, account deletion, the deleted session failing, and a spoofed
`X-Forwarded-For` not escaping the per-address limit. Result on 2026-12-23: 15/15, both before
and after rebuilding the API image.

## Hardening in the Compose file

Every container except the database: `read_only: true` (writes only to the `tmpfs` paths
listed), `no-new-privileges`, `cap_drop: [ALL]`, a non-root user, and log rotation (10 MB × 5).
The database keeps its default capabilities because its entrypoint switches from root to the
`postgres` user. Verified: writing to `/app` fails in both app containers, `/tmp` works.

**Database roles**, created by the init script when the volume is first created:

```text
jobmatch      owner: runs migrations (the migrate container only)
jobmatch_app  SELECT, INSERT, UPDATE, DELETE on tables; USAGE on sequences (api, worker)
```

Verified with `jobmatch_app`: `DROP TABLE jobs` → "must be owner of table jobs";
`CREATE TABLE` → "permission denied for schema public"; `SELECT` works.

## Graceful shutdown and restarts

| Container | On SIGTERM | Grace | Restart |
|---|---|---|---|
| api | uvicorn stops accepting, finishes requests for up to 20 s, the metrics thread flushes once more | 30 s | `unless-stopped` |
| worker | finishes the current source, stops before the next one | 120 s | `unless-stopped` |
| db | Postgres fast shutdown (checkpoint) | 60 s | `unless-stopped` |
| web, proxy | Node / Caddy stop | 10 s | `unless-stopped` |

Measured on 2026-12-23: `docker compose stop api` took 1 s, exit code 0, both processes logged
"app stopping"; `stop worker` took under 1 s, exit code 0, logs "stop requested" then
"worker stopped".

**Health checks.** The image's `HEALTHCHECK` uses `/health` (process alive). The Compose file
overrides it for the API with `/ready` (database answers too), so `docker compose ps` shows the
API as unhealthy while the database is down. Docker restarts a container when its process
**exits**, not when it is unhealthy; an unhealthy container keeps running and its status is a
signal for an operator or an external monitor (none is set up in 8A).

## Rollback

Deploy by image tag, never by `latest`, so the previous version is one variable away:

```bash
export API_IMAGE=jobmatch-api:<previous> WEB_IMAGE=jobmatch-web:<previous>
docker compose -f docker-compose.prod.yml up -d --wait api web
```

**Migrations go forward only in production.** The migrate container runs `alembic upgrade head`;
an older image then runs against a newer schema. That works if each migration is
backward-compatible for one release (add columns and tables; drop them a release later). The
8A migration only adds columns, tables and allowed values, so a 7D image should still run
against it (reasoned from the migration, not tested).
If a migration itself must be undone: take a backup, then
`docker compose run --rm migrate alembic downgrade <revision>`, tested locally for the 8A
migration (`downgrade cd3bd580839a` then `upgrade head`). Downgrading turns `abandoned` runs into
`failed` and drops the dead-letter and metrics tables with their rows.

## Troubleshooting

| Symptom | Likely cause | Check / fix |
|---|---|---|
| `up --wait` fails, migrate exited 1 | Database not reachable or migration error | `docker compose -f docker-compose.prod.yml logs migrate` |
| API unhealthy, `/api/health` 200, `/api/ready` 503 | Database down or wrong password | `logs db`; compare `deploy/secrets/*_password` with what the volume was created with |
| `password authentication failed for user "jobmatch_app"` | Secrets were regenerated after the volume was created | The init script only runs on a new volume. Restore the old secret files, or `ALTER ROLE jobmatch_app PASSWORD ...` as the owner |
| Every change gives 403 `cross_site` | `JOBMATCH_WEB_ORIGINS` doesn't contain the address in the browser bar | Set it to the exact origin (scheme, host, port) |
| Signed in, but the next request is signed out | Cookies are `Secure`; a browser drops them over plain HTTP on a non-localhost name | Use `localhost`/`127.0.0.1` in 8A; HTTPS in 8B |
| All users share one rate limit | The API doesn't trust the proxy network | `JOBMATCH_TRUSTED_PROXIES` must contain the `web` subnet |
| Worker unhealthy | A sync has run longer than 3 h, or the process is stuck | `logs worker`; a restart resumes from checkpoints |
| `docker compose up` warns about `deploy/secrets/...` missing | Secrets not created | `scripts/make-secrets.sh` |
| `onnxruntime ... Failed to persist telemetry device ID` in the API log | The file system is read-only | Harmless; onnxruntime keeps an in-memory id |

## Not done in 8A

- No HTTPS: the proxy serves plain HTTP on 127.0.0.1. Cookies are already `Secure`, so this setup
  works only through `localhost`.
- Not deployed, not load-tested, no external uptime monitor or alerting.
- Image vulnerability scanning (for example Trivy) was not run; see [security.md](security.md#phase-8a-security-review).
- One machine: if it fails, the service is down until it is restored from a backup.
