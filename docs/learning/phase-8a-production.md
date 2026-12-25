# Phase 8A: running it like a production system

What this phase added, explained from the beginning, with the project's own files as examples.
Nothing was deployed: everything here ran on one laptop, against throwaway databases with
made-up data.

## 1. Containers and images

**Idea:** an **image** is a frozen file system plus a command: the exact Python, packages,
code and models the app needs. A **container** is a running copy of an image, isolated from the
machine and from other containers. "Works on my machine" becomes "works in this image", and the
same image runs on a laptop, in CI and on a server.

[Dockerfile](../../Dockerfile) builds the API image in **stages**. Each stage starts from a base
image; only what the last stage copies ends up in the final image:

```text
uv      ─ the uv binary (pinned)
build   ─ uv sync --locked --no-dev  → /app/.venv   (compilers, caches stay here)
models  ─ download the two FastEmbed models → /opt/models
runtime ─ python:3.12-slim + .venv + models, user "app", no uv, no build tools
```

Why multi-stage: the final image doesn't contain build tools or caches, which makes it smaller
and gives an attacker less to work with. Why dependencies before code: Docker caches each step,
so changing one Python file reuses the layer with the ~190 installed packages instead of redoing it.

**Reproducible installs:** `uv sync --locked` installs exactly what `uv.lock` lists and fails if
the lock file doesn't match `pyproject.toml`; `npm ci` does the same with `package-lock.json`.
Base images are pinned by **digest** (`python:3.12-slim@sha256:d348…`): a tag like `3.12-slim`
moves when a new patch is published, a digest never does.

## 2. Least privilege in containers

Each layer of defence assumes the one before it might fail:

- **Non-root user** (`USER app`, uid 10001): a bug that lets an attacker run code gives them an
  unprivileged user, not root.
- **Code owned by root, read-only file system** (`read_only: true`): the process can't modify its
  own code or plant files; it may write only to `/tmp` (a `tmpfs` in memory).
- **`cap_drop: [ALL]`, `no-new-privileges`**: Linux "capabilities" (binding low ports, changing
  file owners…) are removed, and nothing can gain privileges later (for example via a setuid
  program).
- **Two database roles:** `jobmatch_app` can read and write rows but can't `DROP` or `CREATE`
  tables; migrations run as the owner in a separate one-shot container. Verified by trying
  `DROP TABLE jobs` as the app role: "must be owner of table jobs".
- **Networks:** the database sits on an `internal` network with no route to the internet and no
  published port.

## 3. Secrets

A **secret** is anything that grants access: database passwords, the session-signing key, the
Groq key. Rules followed here:

- Never in the image: anyone who can pull an image can read every layer (`docker history`).
- Not in environment variables either: they show up in `docker inspect`, crash reports and
  child processes.
- As **files** mounted at `/run/secrets/<name>`. pydantic-settings reads a file named after the
  setting when the environment doesn't set it (`secrets_dir`).

Checked: the strings of all six secret files appear neither in `docker inspect` of any container
nor in `docker history` of either image, nor in the logs.

## 4. Reverse proxy and trusted proxies

A **reverse proxy** receives every request from outside and forwards it inward. Caddy
([deploy/Caddyfile](../../deploy/Caddyfile)) is the only container with a published port.

The tricky part is **knowing the client's address**. Rate limits count per address, but behind
proxies every request comes from the proxy. Proxies add an `X-Forwarded-For` header, which any
client can also write. The safe pattern:

1. The outermost proxy **overwrites** the header with the address it really saw (Caddy does this
   by default).
2. The app believes the header only if the request came from a known proxy network
   (`JOBMATCH_TRUSTED_PROXIES=["172.30.0.0/24"]`), and then takes the rightmost address that
   isn't a proxy.
3. uvicorn runs with `--no-proxy-headers`, so it doesn't apply its own, broader trust.

The smoke test sends `X-Forwarded-For: 198.51.100.x` with a different fake address on every
registration and still hits the per-address limit (429): spoofing doesn't help.

## 5. Health, readiness and graceful shutdown

- **Liveness** (`/health`): "the process is running". Never touches the database, so a database
  outage doesn't make the API look dead.
- **Readiness** (`/ready`): "I can do useful work": the database answers. It also says whether an
  LLM is configured, but an LLM outage never makes it fail, because search still works without it.
- **Graceful shutdown:** on SIGTERM, uvicorn stops accepting connections and lets running
  requests finish (up to 20 s); the metrics thread writes its last counts. The worker finishes
  the current source and stops. Measured: both stopped in about 1 s with exit code 0.
- **Restart policy** `unless-stopped`: Docker restarts a container whose process **exits**. It
  does *not* restart a container that is merely unhealthy; the health status is a signal for a
  person or a monitor.

## 6. Scheduled jobs that are safe to repeat

The worker syncs job sources every 6 hours. Four ideas make that safe:

**Idempotency:** running the same step twice has the same effect as once. Jobs are upserted by
`(source, external_id)`, and unchanged content (same `content_hash`) is skipped.

**Mutual exclusion with an advisory lock:** `pg_try_advisory_lock(20261223)` asks PostgreSQL for
a named lock. Only one session can hold it; a second sync gets `false` and exits. The lock
belongs to the database connection, so if the process dies, even by `kill -9`, the connection
closes and the lock is released. A lock file on disk wouldn't be released after a crash.

**Checkpoints:** after each step the run records its `stage` (`fetched`, `stored`, …). A run
killed halfway keeps everything it committed; the next run starts again, skips unchanged jobs,
and its duplicate check covers every job embedded since the last *successful* run, so jobs
stored by the killed run are still deduplicated. Runs left as `running` are marked `abandoned`.

**Retries with exponential backoff and jitter:** wait 0.5–1 s, then 1–2 s, then 2–4 s. Doubling
gives a struggling server room; **jitter** (a random part) keeps many clients from retrying in
lock-step. A `Retry-After` longer than 30 s isn't waited for: the source is tried at the next run,
so one source can't block the others.

## 7. Dead letters

A **poison message** is an item that fails every time (malformed data). Retrying it forever
wastes every run. A **dead-letter** record counts failures per posting and task; after 3 failures
of the same content the posting is skipped. If the source changes the posting (new hash), it gets
a fresh start; an operator can reset it with `dead-letters retry`. Failures that aren't the
posting's fault, such as an LLM outage, are not counted against it.

## 8. Metrics and denominators

A **metric** is a number tracked over time; a rate is meaningless without its **denominator**.
"12 errors" could be terrible (out of 20) or fine (out of 100,000). Every rate on the admin page
names its denominator: server errors ÷ API requests, failed syncs ÷ syncs that weren't skipped,
saves ÷ distinct (user, job) pairs shown.

How request latency is measured cheaply: each process counts per minute into a **histogram**
(how many requests took ≤ 25 ms, ≤ 50 ms, … ≤ 10 s, more). The p95 is then "the smallest bucket
edge with 95% of requests at or below it", an upper bound rather than an exact value. A
background thread adds the counts to PostgreSQL every 60 s with an `INSERT … ON CONFLICT DO
UPDATE SET count = count + excluded.count`, so two API processes add up instead of overwriting.

Never manufactured: the project has no real users, so engagement metrics are empty, and the
page says "not recorded" rather than showing 0.

## 9. Privacy by design

- **Data minimisation:** store and send only what a feature needs. The production default is no
  LLM at all; with one, the résumé goes only after consent, redacted.
- **Right of access:** `GET /me/export` returns every row that belongs to the user.
- **Right to erasure:** account deletion needs the session *and* the password *and* typing
  `DELETE`. One `DELETE FROM users` cascades through every table by foreign keys, in one
  transaction. The test doesn't trust the schema: it scans every column that references `users`
  and every text/JSON column for the user's email afterwards.
- **Retention:** each kind of data has a period; a cleanup job deletes older rows.
- **Backups** still hold deleted users until they rotate out: a real trade-off, documented.

## 10. Backups that are proven

"We have backups" means nothing until a restore has worked. The rehearsal
([scripts/restore_rehearsal.sh](../../scripts/restore_rehearsal.sh)):

```text
throwaway source DB ─ migrate ─ seed synthetic data ─ pg_dump ─▶ file
throwaway target DB ◀─ pg_restore --single-transaction --exit-on-error ─┘
verify: same tables, row counts + checksums, migration version, pgvector,
        indexes valid, sequences, same exact nearest neighbours
```

`pg_dump` takes a consistent snapshot while the app keeps running. `--single-transaction` means a
failed restore leaves nothing behind instead of half a database. A **negative control** (change
one row in the copy, run the check again) proved the checker can actually fail.

## 11. Graceful degradation

The app should get *worse*, not *dead*, when a dependency fails:

| Failure | Behaviour |
|---|---|
| LLM | search reads filters by rules; recommendations use template summaries; assistant says it's unavailable |
| Job source | old jobs stay searchable |
| Database | pages load; data requests get 503 `database_unavailable` with `Retry-After`; `/health` stays 200 |

Each line has a deterministic test ([tests/test_degradation.py](../../tests/test_degradation.py))
with fake failing clients, so no real outage or API call is needed.

## Interview questions

**1. Why does the API image use several build stages?**
To keep build tools and caches out of the final image. The `build` stage installs dependencies
with uv; the `runtime` stage copies only the finished `.venv` and the models. The result has no
compiler, no uv and no package cache, so it is smaller and has less attack surface.

**2. How do you make sure the image installs exactly the tested dependencies?**
`uv sync --locked` installs from `uv.lock` and fails if it is out of date; the web image uses
`npm ci`. Base images are pinned by digest. CI uses the same lock files, so CI and the image get
the same versions.

**3. Why are the models baked into the image?**
Otherwise the first request would download about 90 MB, and the container would need internet
access to start working. With `HF_HUB_OFFLINE=1`, the API never tries to download at run time.
The cost is a 945 MB image.

**4. Why run migrations in a separate container instead of at app start-up?**
Two API processes (or replicas) starting together would race to migrate. A separate one-shot
container runs once, as the database owner, and the API starts only if it exits 0
(`service_completed_successfully`). It also lets the app connect as a role that can't change the
schema.

**5. How are secrets handled?**
As files under `deploy/secrets/`, mounted at `/run/secrets` and read by pydantic-settings. They
aren't in the image, the Compose file or any environment variable. I checked `docker inspect`,
`docker history` and the logs for the secret values: none found.

**6. A user could send a fake `X-Forwarded-For`. How do you stop them bypassing rate limits?**
Caddy overwrites that header with the address it saw. The API trusts the header only when the
connection comes from the internal proxy network, and uvicorn's own proxy-header handling is
off. The smoke test sends spoofed headers through the real stack and still gets rate-limited.

**7. What is the difference between `/health` and `/ready`?**
`/health` means the process runs, and never touches the database. `/ready` checks the database.
During a database outage I measured `/health` 200 and `/ready` 503, while pages still loaded and
searches returned a clear 503 `database_unavailable`. The LLM doesn't affect readiness, because
the app works without it.

**8. How do you stop two ingestion runs from overlapping?**
A PostgreSQL advisory lock, taken with `pg_try_advisory_lock` on a dedicated connection. A second
run sees it taken, logs that, and exits 0. Because the lock belongs to the connection, a crashed
worker releases it automatically; a test closes the holder's connection and takes the lock again.

**9. What happens if the worker is killed halfway through a sync?**
Each step commits and records a checkpoint stage. The next run marks the old run `abandoned`,
upserts by source and external id, skips unchanged content, and deduplicates against everything
embedded since the last successful run. Tests simulate a crash after storing and check that the
second run duplicates nothing. I haven't killed a container during a real sync, because that
would contact the real job sources.

**10. Explain exponential backoff with jitter.**
After a failure, wait longer each time (0.5–1 s, 1–2 s, 2–4 s here). The random part stops many
clients retrying at the same instant. Three attempts in total, and a server asking for more than
30 s is deferred to the next scheduled run instead of blocking the worker.

**11. What is a dead letter and why not just retry forever?**
A record of an item that keeps failing. After 3 failures of the same content the posting is
skipped, so one bad posting doesn't cost every run time and log noise. Changed content resets
it; `dead-letters retry` lets an operator try again after fixing the cause. LLM outages don't
count, because they aren't the posting's fault.

**12. How do you compute p95 latency without storing every request?**
A per-minute histogram with fixed buckets (25 ms … 10 s). The p95 is the first bucket edge at
which the cumulative count reaches 95%, so it is an upper bound with bucket precision. Counts
from several processes are added with an upsert.

**13. What does "every metric has a denominator" mean in practice?**
The admin page shows a rate as numerator and denominator, for example save rate = pairs saved ÷
distinct (user, job) pairs shown in 30 days. Without the denominator you can't tell if a number
is good. Because there are no real users, the engagement metrics are empty; I don't report them.

**14. How does account deletion make sure nothing is left?**
It requires the session, the password and the word `DELETE`. It deletes the search log (which
would otherwise be anonymised) and the wrong-password counter, then the user row; foreign keys
cascade to the profile, skills, embeddings, interactions, impressions, conversations and
their messages, memories, feedback and sign-in sessions, in the same transaction. The test scans every column that
references `users`, and every text and JSON column for the email, and finds nothing. Deleting the
session rows logs the user out on every device immediately.

**15. Does deletion remove data from backups?**
No. Backups keep it until they rotate out (14 days by default), and restoring an old backup
brings the account back unless the deletion is re-applied. That is documented as a known gap; a
deletion log would fix it.

**16. How do you know your backups work?**
I rehearsed a restore: a throwaway source database with synthetic data, `pg_dump`, a restore on a
separate server, then a checker comparing row checksums for every table, migration version,
pgvector, index validity, sequences and exact nearest-neighbour results. It passed (399 rows,
52 indexes). A negative control with one changed row failed as it should.

**17. Why compare exact nearest neighbours, not HNSW results, after a restore?**
`pg_restore` rebuilds the HNSW index, and an approximate index can order near-ties differently
after a rebuild without any data being lost. Exact distances must match; the HNSW comparison is
reported but doesn't fail the check.

**18. What does the app do when Groq is down?**
Search falls back to rule-based filters, recommendations use template explanations, and the
assistant says the AI is unavailable. Writes that the user already confirmed stay saved and the
page says so. Each case has a deterministic test with a failing fake client.

**19. Is this production-ready?**
No. It runs as production-style containers on one machine, but there is no HTTPS, no external
monitoring or alerting, no off-site backup, no image scanning, no load test and no real users.
The security review is my own, not a professional audit. Those are the next steps, and some need
accounts or money, which is why 8B waits for approval.

**20. Why Docker Compose and not Kubernetes?**
The system is a handful of containers on one machine. Compose gives health-ordered start-up,
restart policies, networks and secrets, and I can explain every line. Kubernetes would add a
control plane, manifests and concepts that this scale doesn't need.
