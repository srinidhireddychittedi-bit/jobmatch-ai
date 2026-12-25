# Single-server deployment checklist

For putting the portfolio demonstration ([demo-mode.md](demo-mode.md)) on one virtual machine
with `docker-compose.prod.yml`. **Nothing here has been done:** no server, domain, storage or
monitoring account exists, and every step that needs one is the owner's to do. The reasoning,
prices and source terms behind each step are in [deploy-plan-8b.md](deploy-plan-8b.md); the
local procedures this builds on are in [deploy.md](deploy.md),
[backup-restore.md](backup-restore.md) and [operations.md](operations.md).

Decided on 2026-12-23: no hosting or domain bought yet; no public LLM access; Arbeitnow left out
of any public instance; the public instance is the demonstration on synthetic data.

Size: 2 vCPU, 4 GB RAM, 40 GB disk. The demonstration stack used about 730 MiB in total locally
(api 635, web 48, db 36, proxy 11); the worker isn't needed for it. With the embedding batch at
16, a full sync's embedding step peaked at 679 MB instead of 2,050 MB
([measurement](../evals/results/embedding_batch_20261223_183128_c76b38f-dirty.md)).

## 1. Before anything is public

- [ ] Phase 7C confirmatory runs finished; 7D, 8A and 8B reviewed, committed and merged by the
      owner.
- [x] The first hosted GitHub Actions run of `ci.yml` and `security.yml` has finished, and its
      result is read (not assumed). 2026-12-25: CI passed; Security failed only on
      Pillow. `security.yml` fails on the open Pillow advisory until
      Pillow 13.1.0 is on PyPI ([security.md](security.md#dependency-and-container-scanning-phase-8b)).
      Decide then: wait for the fix, or deploy with that one documented failure.
- [ ] Source terms and prices re-read on the day ([deploy-plan-8b.md §9](deploy-plan-8b.md)).

## 2. Server

- [ ] VM created in the chosen region; SSH key login only, `PasswordAuthentication no`,
      `PermitRootLogin no`, a non-root deploy user.
- [ ] Provider firewall: inbound 22 (from your own address if possible), 80 and 443; nothing else.
      The Compose file publishes only the proxy; Postgres is on an internal network.
- [ ] Automatic OS security updates on; a swap file as a cushion.
- [ ] Docker Engine and the Compose plugin installed from Docker's official repository.
- [ ] `git clone` of the repository, checked out at the reviewed commit (record the hash).
- [ ] Images built on the server with a dated tag (`jobmatch-api:2027-01-15`, etc.), so no
      registry account is needed and the previous tag stays for rollback.

## 3. HTTPS

- [ ] DNS A (and AAAA, if the VM has IPv6) records point to the VM; check with `dig`.
- [ ] `deploy/Caddyfile`: `:8080` replaced by the domain; `auto_https off` removed; `admin off`
      kept. First run with Let's Encrypt's **staging** CA (Caddy's `acme_ca` option), because
      repeated failures against production can block issuance for up to a week.
- [ ] `docker-compose.prod.yml`, proxy service: publish `80` and `443` (instead of
      `127.0.0.1:8480`), and turn `/data` from a `tmpfs` into a named volume so certificates and
      the ACME account survive restarts.
- [ ] `JOBMATCH_WEB_ORIGINS=["https://<domain>"]`.
- [ ] Staging certificate issued → switch to the production CA → restart the proxy.
- [ ] From outside: `https://` works, `http://` redirects, the certificate is valid,
      `Strict-Transport-Security` is present (the web app sends it over HTTPS).

## 4. Secrets

- [ ] `scripts/make-secrets.sh` run **on the server**; `deploy/secrets/` is mode 700 and owned by
      the deploy user. Secrets never go through Git, chat, email or a laptop.
- [ ] An offline copy of `postgres_password` and `app_db_password` in a password manager: a
      restored database can't be opened without them.
- [ ] `groq_api_key` left empty (no public LLM).
- [ ] Backup-storage credentials and the backup encryption key (§6) stored the same way; the
      **private** decryption key is not kept on the server.
- [ ] Rotation procedure known ([operations.md](operations.md#routine-tasks)).

## 5. Start the demonstration

```sh
export API_IMAGE=jobmatch-api:<tag> WEB_IMAGE=jobmatch-web:<tag>
export JOBMATCH_DEMO_MODE=true JOBMATCH_JOB_SOURCES='["demo"]'
docker compose -f docker-compose.prod.yml up -d --wait        # no worker
docker compose -f docker-compose.prod.yml run --rm --no-deps api python -m jobmatch_ai.demo seed
python3 scripts/demo_smoke_test.py https://<domain>
```

- [ ] All 19 smoke checks pass from outside the server (run locally over plain HTTP only so far).
- [ ] By hand: the banner on every page; registration and sign-in show the demonstration notice;
      `curl -X POST https://<domain>/api/auth/register` answers 403 `demo_mode`;
      `/robots.txt` disallows everything; responses carry `X-Robots-Tag: noindex, nofollow`.
- [ ] `/api/config` reports `"llm": false` and `"job_sources": ["demo"]`.
- [ ] No admin account is created (an account makes `/ready` fail in demo mode, on purpose).

## 6. Encrypted external backups

The demonstration database holds only the published synthetic dataset, so it can be rebuilt by
seeding; backups matter once real data exists. Set them up anyway, so the procedure is proven.

- [ ] Daily cron as the deploy user: `scripts/backup.sh /srv/jobmatch/backups` (keeps 14 days,
      checks each archive with `pg_restore --list`, writes a SHA-256 file).
- [ ] Encrypt each dump **before** it leaves the server, with a public key whose private half
      is kept offline (candidate: `age`; read its current documentation before choosing).
- [ ] Upload the encrypted file and its checksum to storage at a different provider (candidates
      B2 or R2, [deploy-plan-8b.md §7](deploy-plan-8b.md)) with credentials that can write but,
      where the provider allows it, not delete; 30-day lifecycle rule.
- [ ] A failed backup or upload is noticed (cron mail, or a check that the newest off-site object
      is under 26 hours old).

None of the encryption or upload steps has been scripted or tested.

## 7. Restore procedure and drill

- [ ] On the server or a spare machine: download the newest off-site copy, verify the checksum,
      decrypt with the offline key.
- [ ] `scripts/restore.sh` into a **new** database (it refuses the live one), then
      `scripts/verify_restore.py` against the live database (row counts and checksums, migration
      version, indexes, sequences, vector queries). After losing the server there is nothing to
      compare with: use the manual checks in [backup-restore.md](backup-restore.md).
- [ ] Record date, backup file, duration and result. Locally, `scripts/restore_rehearsal.sh`
      passed on 2026-12-23 (exit 0); the off-site path has never been exercised.
- [ ] Repeat monthly and after any change to the backup scripts.

## 8. Monitoring

- [ ] External uptime check every 5 minutes on `https://<domain>/api/ready` (fails when the
      database is down, or when the demo database has accounts) and on the home page; email
      alert; one test alert received.
- [ ] Certificate expiry: covered by the HTTPS check failing; Caddy renews on its own.
- [ ] Disk: a daily cron check that alerts above 80 %; container logs are already capped at
      50 MB each.
- [ ] Weekly glance at `docker compose ps` and the proxy access log for unusual traffic. Rate
      limits are per address and in memory.
- [ ] Monthly: rebuild images on fresh base images, re-run the scanners (`security.yml` also runs
      weekly), restore drill, re-read source terms.

## 9. Rollback

| Situation | Action |
|---|---|
| New version misbehaves | `export API_IMAGE=jobmatch-api:<previous> WEB_IMAGE=jobmatch-web:<previous>` and `up -d --wait api web` ([deploy.md](deploy.md#rollback)) |
| A migration damaged data | stop api; restore the last backup into a new database; verify; switch ([backup-restore.md](backup-restore.md)) |
| HTTPS broken after a config change | `git checkout -- deploy/Caddyfile` (or the previous commit's version), restart the proxy; certificates stay in the `/data` volume |
| Demo data wrong or expired | `down`, remove only the database volume of this project, `up --wait`, seed again |
| Something private or unexpected is shown | `docker compose stop proxy`: the site is offline at once, nothing is deleted; investigate, then fix |
| Server lost | new VM, secrets from the offline copy, restore from the off-site backup (§7) |
| Take the demonstration down | final backup, `docker compose down` (volumes kept), remove the DNS records, delete the VM |

## Not covered

No load test, no professional security audit, no high availability (one machine, minutes of
downtime on restart or rebuild), no real-user readiness: the demonstration is deliberately
closed to personal data.
