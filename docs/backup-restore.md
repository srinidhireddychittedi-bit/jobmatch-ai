# Backup and restore

Phase 8A. How the PostgreSQL database is backed up, how a backup is restored and checked, and
the results of the restore rehearsals that were actually run. Every rehearsal used throwaway
databases with **synthetic data** (fictional users and made-up jobs); the development database
and its Docker volume were never read, reset or overwritten.

Scripts: [backup.sh](../scripts/backup.sh), [restore.sh](../scripts/restore.sh),
[verify_restore.py](../scripts/verify_restore.py),
[restore_rehearsal.sh](../scripts/restore_rehearsal.sh),
[seed_synthetic.py](../scripts/seed_synthetic.py). CI runs the rehearsal on every push
(`containers` job in [ci.yml](../.github/workflows/ci.yml)); it first passed on GitHub on
2026-12-25.

## What a backup is

`pg_dump --format=custom --compress=6`, run inside the `db` container:

- **Consistent:** pg_dump reads one snapshot of the database, so a backup taken while the app is
  writing is still a state that existed at one moment. No need to stop the app.
- **Logical:** SQL objects and rows, not data files. It restores into another PostgreSQL major
  version or another machine, and it includes the pgvector columns as data (the `vector`
  extension must exist on the target; the pgvector image has it).
- **Indexes are rebuilt** on restore, the HNSW vector index included. They aren't copied.

What isn't in it: the secret files (`deploy/secrets/`), the images, and the database roles
(`pg_dump` covers one database; the `jobmatch_app` role is created by the init script on a new
volume). Keep a copy of the secret files somewhere safe and separate from the backups.

## Back up

```bash
scripts/backup.sh                       # → backups/jobmatch-<UTC time>.dump and .sha256
BACKUP_KEEP_DAYS=30 scripts/backup.sh /mnt/backup-disk/jobmatch
```

The script writes to `<name>.partial`, checks that the archive is readable (`pg_restore --list`),
then renames it, so a half-written file never looks like a backup. It writes a SHA-256 checksum
next to it, makes both readable only by the owner (mode 600, directory 700), and deletes backups
in that directory older than `BACKUP_KEEP_DAYS` (default 14).

Suggested schedule, on the host (not run anywhere yet):

```cron
15 3 * * *  cd /srv/jobmatch && scripts/backup.sh >> backups/backup.log 2>&1
```

**A backup on the same disk isn't a backup**: if the machine or its disk is lost, both go.
Copying the files elsewhere (another machine, object storage) needs an account and is part of
8B. Until then this protects against mistakes (a bad migration, a deleted table), not against
losing the machine.

## Restore

Restores always go into a **new** database next to the live one; the script refuses the name
`jobmatch` and any database that already exists.

```bash
scripts/restore.sh backups/jobmatch-20261223T131756Z.dump jobmatch_restore
```

1. It checks the SHA-256 if the `.sha256` file is there, then `createdb jobmatch_restore`.
2. `pg_restore --exit-on-error --single-transaction`: the first error stops the restore and
   rolls everything back, so there is never a half-restored database that looks fine.
3. Check the restored copy (next section).
4. Switch over, with the app stopped:

```bash
C=(docker compose -f docker-compose.prod.yml)
"${C[@]}" stop api worker
"${C[@]}" exec db psql -U jobmatch -d postgres -c "ALTER DATABASE jobmatch RENAME TO jobmatch_before_restore"
"${C[@]}" exec db psql -U jobmatch -d postgres -c "ALTER DATABASE jobmatch_restore RENAME TO jobmatch"
"${C[@]}" exec db psql -U jobmatch -d jobmatch -c "GRANT CONNECT ON DATABASE jobmatch TO jobmatch_app"
"${C[@]}" up -d --wait
```

The old database stays as `jobmatch_before_restore` until you drop it yourself. Table grants
and the default privileges for `jobmatch_app` are part of the dump (checked on 2026-12-23: after
a restore, `jobmatch_app` may INSERT into `jobs` but not TRUNCATE it, and both default-privilege
entries were there). `CONNECT` worked without the `GRANT` too, because PostgreSQL gives it to
PUBLIC by default; the `GRANT` keeps the step correct if that default is ever revoked. The
rename/switch-over itself was **not rehearsed** in 8A (only restore and verification were).

5. **Re-apply account deletions** made after the backup was taken: a restore brings deleted
   accounts back ([privacy.md](privacy.md#account-deletion)). There is no separate deletion log
   yet, so this is manual.

**Restoring onto a new machine** (the machine was lost): start only the database on a new volume
with the same secret files (`up -d --wait db`; the init script creates `jobmatch_app`), restore
into `jobmatch_restore`, rename as above, then `up -d --wait`. Not rehearsed end to end.

## Checking a restore

```bash
uv run python scripts/verify_restore.py "$ORIGINAL_URL" "$RESTORED_URL" --report report.json
```

Exit code 0 only if all of these hold:

| Check | How |
|---|---|
| Same tables | names from `information_schema` |
| Same rows | row count and an md5 over all rows as text, sorted by that text, per table |
| Migrations | same `alembic_version`; the rehearsal also runs `alembic current` and `alembic check` on the copy |
| pgvector | the `vector` extension exists (its version is reported) |
| Indexes | same names on both sides, every index valid (`pg_index.indisvalid`), an HNSW index present |
| Sequences | same positions, so new rows don't collide with restored ids |
| Vector search | for up to 5 stored vectors, the 10 nearest neighbours by exact distance are the same ids in the same order |

It also reports, without failing, whether an approximate (HNSW) search returns the same
neighbours: a rebuilt graph may order near-ties differently, which isn't data loss.

Comparing with the live database only works if nothing has written to it since the backup.
Stop the api and worker, or compare against a backup taken at the same moment.

## Rehearsal results

Every number below is from a real run on 2026-12-23, on the uncommitted Phase 8A code on top of
`a77833a`, on a laptop (Apple Silicon, Colima). Reports were saved outside the repository.

**1. Two separate servers** (`scripts/restore_rehearsal.sh`, final run 13:26 UTC): two throwaway
pgvector containers with data in memory (ports 5434 and 5435), the source migrated and filled by
`seed_synthetic.py` (24 jobs with embeddings, 3 fictional users with profiles, interactions,
conversations, memories, feedback, a dead letter), backed up with `pg_dump` and restored on the
other server.

| Result | Value |
|---|---|
| Backup | 0.09 s, 128,089 bytes |
| Restore | 0.15 s |
| Migration on the copy | `ed1c60c05045 (head)`; `alembic check`: no new operations |
| Verification | all 9 checks true; HNSW neighbours also the same |
| Rows compared | 399 in 25 tables (jobs 24, job_embeddings 24, profile_embeddings 3, users 3, skills 204, …) |
| Indexes | 52, all valid; pgvector 1.0.0 |
| Vector probes | 5 |
| Clean-up | both containers removed by the script |

An earlier run the same day, before the last code changes, gave the same result (0.10 s backup,
128,090 bytes, 0.14 s restore).

**2. The production Compose stack** (`scripts/backup.sh` and `scripts/restore.sh` against the
running `db` container of a separate Compose project, with a smoke-test account and metrics rows;
no vectors in that database):

| Step | Result |
|---|---|
| Backup | 81,112 bytes; `.sha256` verified by restore.sh |
| Restore into `jobmatch_restore` | under 1 s (the script measures whole seconds: "0 s") |
| Restore over `jobmatch` | refused |
| Restore into an existing name | refused |
| Verification, API stopped before the backup | ok: 84 rows, 52 indexes |
| Negative control: one row of `query_log` changed in the copy | detected (`same_rows_and_checksums` false) |

A first verification with the API running failed, correctly: the API had written rows to the live
database after the backup was taken. Repeated with the API stopped, it passed. The test database
`jobmatch_restore` was dropped afterwards.

## Limits

- Data volumes are tiny (128 KB). Times for a real database will be much longer; the HNSW index
  rebuild grows with the number of vectors.
- No off-site copy, no encryption of backup files at rest beyond file permissions.
- Point-in-time recovery (WAL archiving) isn't set up: you can go back to the last backup, not
  to any minute. Up to one day of data can be lost with a daily backup.
- The switch-over and the new-machine restore are documented but weren't rehearsed.
