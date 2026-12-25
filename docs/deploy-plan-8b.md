# Phase 8B deployment plan (not deployed)

Prepared 2026-12-23 on top of commit `c52d79b` (Phase 8A). **Nothing has been deployed, no
account was created and nothing was bought.** Prices and terms were read from the official
pages on 2026-12-23 and change often: check them again on the day of deployment. Resource
numbers were measured locally (Apple Silicon, Colima VM with 4 CPUs and 5.8 GiB, arm64 images
built from the 8A code) on synthetic data. This is a plan for decisions, not legal advice.

**Update, 2026-12-23:** the decisions are recorded in [§15](#15-decisions-needed-from-you). The
demonstration mode, source switch, embedding batch size and scanners are built and tested locally
([demo-mode.md](demo-mode.md), [security.md](security.md#dependency-and-container-scanning-phase-8b));
the step-by-step list is now [deploy-checklist.md](deploy-checklist.md), which replaces §13.

## 1. What the system needs (measured)

Measured with the production Compose stack on 2026-12-23 (throwaway project, removed afterwards):

| Container | Memory | Condition |
|---|---|---|
| api (2 uvicorn processes) | 201 MB | idle after start (models load on first use) |
| api | 578 MB | after searches (embedding model loaded in both processes) |
| api | 814 MB | after searches with reranking (both models loaded) |
| web | 46 MB | after searches |
| proxy (Caddy) | 12 MB | |
| db | 45 MB | 24 synthetic jobs; grows with data and Postgres cache |
| worker-like process, embedding 64 long descriptions at once | **1,228 MB peak** | the sync embeds in chunks of 64 (`EMBED_BATCH_SIZE`) |

Peak memory of that embedding step by batch size (same 64 texts, one process): 8 → 416 MB,
16 → 643 MB, 32 → 1,054 MB, 64 → 1,228 MB. **A 1 GB server would run out of memory during a
sync, and a 2 GB server would be tight.**

**Measured again after the change (2026-12-23)**, with the experiment
[experiments/embedding_batch_size.py](../experiments/embedding_batch_size.py) in the production API
image: 64 synthetic texts of 2,000 characters (longer than above, hence the higher peaks), each
batch size in its own process, median of 3 runs.

| Batch | Peak memory | Median time | Largest vector difference vs 64 | Same 5 nearest neighbours |
|---|---|---|---|---|
| 64 | 2,050 MB | 4.32 s | 0 | 64 of 64 |
| 32 | 1,135 MB | 4.56 s | 0 | 64 of 64 |
| **16** | **679 MB** | 4.69 s | 0.00047 (cosine ≥ 0.999996) | 62 of 64 |
| 8 | 448 MB | 4.48 s | 0.00064 | 54 of 64 |

The default is now 16 (`JOBMATCH_EMBEDDING_BATCH_SIZE`): about two thirds less peak memory for
about 9 % more time on this run. The vectors are not bit-identical (padding to a different
length changes the floating-point sums slightly); in 2 of the 64 cases two near-tied neighbours
swapped places. Vectors already stored were not recomputed; a database mixing old and new
vectors wasn't tested separately. Report:
[embedding_batch_20261223_183128_c76b38f-dirty.md](../evals/results/embedding_batch_20261223_183128_c76b38f-dirty.md).

**Retrieval checked (2026-12-25):** on a copy of the development database (1,213 postings), all
vectors were re-embedded with batch 64 and with batch 16 and the Phase 7B search benchmark (80
queries, every method except reranking) was run on both, on a mix of the two, and on the stored
vectors. 1,189 of 1,213 vectors came out bit-identical; one top-10 list of 560 changed (one
hybrid query); mean NDCG@10 differed by −0.0001. Mixing old and new vectors made no further
difference. Report:
[embedding_batch_retrieval_20261224_212045_404142f-dirty.md](../evals/results/embedding_batch_retrieval_20261224_212045_404142f-dirty.md).

Search latency through the proxy on 24 synthetic jobs: median 12 ms without reranking, 143 ms
with reranking (first reranked query 0.31 s). These numbers are for a tiny corpus and are **not**
comparable with the Phase 7B latencies on 1,212 real postings
([design-comparisons.md](design-comparisons.md)).

Disk: images 945 MB (api) + 400 MB (web) + 711 MB (pgvector) + 88 MB (Caddy) ≈ 2.2 GB, plus
the database (9.9 MB with 24 synthetic jobs and the 204-skill vocabulary; the size with ~1,200
real postings wasn't measured, because the development database belongs to the running 7C
evaluation), logs (capped at 50 MB per container), and backups.

**Estimated requirement:** 4 GB RAM, 2 vCPU, 40 GB disk for the whole stack on one machine with
headroom; 2 GB only with one uvicorn process, an embedding batch of 16 and a swap file.

Architecture note: the local images are arm64; CI builds amd64. An Arm server can build its own
images from the Git checkout; an x86 server can too. Building on the server avoids needing a
container registry account.

## 2. Hosting options

All prices are monthly, from the official pages on 2026-12-23. Hetzner prices exclude VAT.

### One virtual machine running `docker-compose.prod.yml` (what 8A tested)

| Option | Size | Price | Notes |
|---|---|---|---|
| Hetzner CAX11 (Arm) | 2 vCPU, 4 GB, 40 GB | €6.49 incl. IPv4 | EU; 20 TB traffic. The page said "currently unavailable" when read |
| Hetzner CX23 (x86) | 2 vCPU, 4 GB, 40 GB | €5.99 incl. IPv4 | EU; also "currently unavailable" when read |
| Hetzner CPX22 (x86) | 2 vCPU, 4 GB, 80 GB | €16.99 (Helsinki) | available fallback; €19.99 in Nuremberg |
| Hetzner backups option | | from €1.098 | snapshots at the same provider |
| Oracle Always Free A1 (Arm) | 2 OCPU, 12 GB, 200 GB block | €0 | home region only, "out of host capacity" errors possible, **idle instances may be reclaimed** (below) |
| DigitalOcean Basic | 2 vCPU, 4 GB, 80 GB | $24 | backups +20 % weekly / +30 % daily |
| AWS Lightsail | 2 vCPU, 4 GB, 80 GB | $24 | IPv4 included in that bundle |

Oracle's rule, quoted from its Always Free page: idle means that during 7 days the 95th-percentile
CPU use, network use and (for A1) memory use are each below 20 %. A quiet portfolio demo using
about 1 GB of 12 GB fits that description, so the instance could be reclaimed. The page doesn't
say whether a reclaimed instance is stopped or deleted. Oracle's FAQ (sign-up and card
requirements) refused automated reading and was not verified. Community posts report A1 changes
in 2026; they are not official and weren't relied on.

### Splitting the system over platforms

| Option | API | Worker | Database | Rough monthly cost | Main problem |
|---|---|---|---|---|---|
| Render | free plan 512 MB (too small; sleeps after 15 min, ~1 min wake-up); 2 GB plan $25 | no free workers or cron; cron $0.00016/min at 512 MB | free Postgres expires after 30 days; paid from $6 (256 MB) | ≈ $40+ | cost; free tier unusable for this image |
| Fly.io | shared-cpu-1x 1 GB $6.70 | shared-cpu-2x 2 GB $13.39 if always on | Managed Postgres Developer $4 (256 MB, 5 GB, pgvector) | ≈ $25 | several services to wire; 1 GB API is tight at 814 MB |
| Railway Hobby | $5/month including $5 usage; ≈ $10 per GB-month of RAM | same | Postgres as a service with a volume ($0.15/GB) | ≈ $20–30 | usage-based, harder to cap |
| Cloud Run + Neon + Vercel | Cloud Run free tier (240k vCPU-s, 450k GiB-s per month); scales to zero, so the first request loads a 945 MB image and models | Cloud Run job | Neon Free: 1 GB per project, pgvector, suspends after 5 min, wakes "within a few hundred milliseconds" | ≈ $0 within free tiers | three accounts, cold starts, the most re-architecture (no Compose, different networking and secrets) |
| Supabase (database only) | | | Free: 500 MB, paused after 1 week of inactivity, no backups; Pro $25 | | pausing |

Koyeb's pricing page refused the connection and wasn't assessed. Vercel's Hobby pages didn't say
"non-commercial" in what was read; its Terms of Service weren't read.

## 3. Recommendation

**One small VM running the tested Compose file**, with Caddy getting HTTPS certificates:

```text
Internet ──443/80──▶ Caddy (automatic HTTPS, /data on a volume)
                       └─▶ web (Next.js) ──▶ api (FastAPI) ──▶ db (Postgres 17 + pgvector, volume)
                                              worker (6-hourly sync, --no-llm, cleanup) ──┘
daily: scripts/backup.sh → encrypted copy → object storage (off the machine)
outside: uptime monitor on https://<domain>/api/ready
```

Why: it's exactly what 8A tested (smoke test 15/15, restore rehearsal, graceful stop). Nothing
sleeps, so the scheduled worker and the database are always available. All four parts share one
fixed monthly price, and every line of it can be explained in an interview. The trade-offs: one
machine means no failover, and the operating system patches are mine to apply.

**First choice:** Hetzner CAX11 or CX23 (4 GB, ≈ €6–6.50 + VAT), whichever is available. Arm
(CAX11) matches the arm64 images built and measured locally. If neither is available: CPX22
(€16.99) or Oracle Always Free with its reclamation risk accepted.

**Estimated recurring cost** (VAT excluded; domain price not checked):

| Item | Monthly |
|---|---|
| VM (CAX11) | €6.49 |
| Off-site backups (Backblaze B2 or Cloudflare R2, under their 10 GB free tiers) | €0 |
| Uptime monitoring (UptimeRobot free: 50 monitors, 5-minute checks) | €0 |
| Groq | €0 with the LLM off (recommended, §9) |
| Domain name | not verified; typically a yearly fee |
| **Total** | **≈ €6.50 + VAT + domain** |

Optional: Hetzner's backup option (from €1.10) as a second, same-provider copy.

## 4. HTTPS

Caddy gets and renews certificates by itself. Its documented requirements: the domain's A/AAAA
records point to the server, ports 80 and 443 are reachable, and the data directory is writable
and **persistent**. Changes from 8A:

1. `deploy/Caddyfile`: replace `:8080` with the domain, remove `auto_https off`, keep `admin off`.
2. `docker-compose.prod.yml`: publish `80:8080` and `443:8443` (or let Caddy bind 80/443 with the
   `NET_BIND_SERVICE` capability), and turn `/data` from a `tmpfs` into a named volume, so
   certificates survive restarts.
3. `JOBMATCH_WEB_ORIGINS=["https://<domain>"]`. The web app already sends HSTS over HTTPS, and the
   cookies are already `Secure`.
4. Test against Let's Encrypt's **staging** endpoint first. Caddy's docs warn that repeated
   failures against production "can block your access to HTTPS for up to a week".

## 5. Secrets

- Generate them **on the server** with `scripts/make-secrets.sh`; they never pass through Git,
  chat or a laptop. Directory mode 700, owned by the deploy user.
- Keep an offline copy in a password manager. Without `postgres_password` and `app_db_password`,
  a restored volume can't be opened.
- The Groq key file stays empty unless the LLM is enabled (§9).
- Server access: SSH keys only, password login and root login off; a provider firewall allowing
  only 22 (ideally from your own address), 80 and 443; automatic security updates for the OS.
- Rotation procedures are in [operations.md](operations.md#routine-tasks).

## 6. Vulnerability scanning

| Layer | Tool | Where | New account? |
|---|---|---|---|
| Python packages | `pip-audit` on `uv export` | new CI step, weekly schedule too | no |
| npm packages | `npm audit --omit=dev` | new CI step | no |
| Images (OS packages + libraries) | Trivy (Apache-2.0), `aquasecurity/trivy-action`, pinned by commit SHA | `containers` CI job, after the build; fail on fixed CRITICAL/HIGH | no |
| Dependency updates | GitHub Dependabot for pip, npm, Docker and Actions | GitHub repository settings | no (uses GitHub) |
| Base images | rebuild monthly and on advisories | manual or scheduled CI | no |

Trivy's own website (trivy.dev) returned 404 when read; its GitHub README was used. It downloads
a vulnerability database during the scan.

## 7. External backups and restore drills

1. Daily on the server: `scripts/backup.sh` (14 days kept locally).
2. Encrypt the dump before it leaves the server (for example with `age` or `gpg`; tool not chosen,
   its docs not yet read) and upload it with a tool such as `rclone` to **Backblaze B2** (first
   10 GB free, $6.95/TB-month after) or **Cloudflare R2** (10 GB-month free, no egress charges;
   R2's storage price rises from $0.015 to $0.0185/GB-month for new subscriptions from
   2027-01-01). Keep 30 days with a bucket lifecycle rule.
3. Monthly drill: download the latest off-site copy, `scripts/restore.sh` into a new database,
   `scripts/verify_restore.py`, and record the result. The bucket credentials are a secret file
   with write-only permission where the provider allows it.

## 8. Uptime and failure alerts

- UptimeRobot free (commercial use allowed per its page; 5-minute interval): HTTPS check of
  `https://<domain>/api/ready` (fails when the database is down) and of the home page. Email
  alerts. Its free-plan alert channels beyond email weren't fully confirmed.
- Sync freshness isn't visible to an outside monitor today (only on the admin page). A small
  public endpoint reporting "last successful sync older than 24 h" as 503 would let the uptime
  monitor alert on it (code change, decision).
- Disk: a cron check that emails or logs above 80 % (simple script, to be written).

## 9. Job-source and Groq terms for a public demo (read 2026-12-23)

| Source | What the current terms say (quoted in the research notes) | Consequence |
|---|---|---|
| Remotive (GitHub README) | Link back to the Remotive URL **and** name Remotive; don't submit jobs to third-party sites "including but not limited to: Jooble, Neuvoo, Google Jobs, LinkedIn Jobs"; don't display jobs "to collect signups/email addresses to show a listing"; "max. 4 times a day", more than 2 per minute blocked; listings delayed 24 h; a paid private API exists | allowed with conditions. Already met: link and name, no sign-up to view, 6 h interval. **New:** public job pages should be `noindex`, so they don't end up as Google Jobs listings (not built) |
| Arbeitnow (blog, updated 2026-12-10) | "For commercial use of the API, please get in touch and propose a monthly fee in €." No attribution, rate-limit or public-display wording found | **unclear** for public display. The 2B notes recorded "please do not abuse" and a link-back request; neither appears on today's page. Ask by email, or leave Arbeitnow out of the public instance (needs a source switch, not built) |
| Jobicy (README, feed FAQ, terms §4.7, updated Sep 2026) | credit Jobicy, keep its URL, "Apply" links to Jobicy pages on the free API; syncs at most hourly, "Keep passes away from minute 00"; 30 requests/s per IP; "Sanitize HTML before rendering"; redistribution and job boards allowed with credit; commercial use allowed | allowed with conditions, all already met (6 h interval, minute-00 guard since 8A, attribution on job cards) |
| Groq (Services Agreement, AUP, data page) | serving "End Users through your Customer Applications" is contemplated; no reselling of access; account holder must be 18+; inputs/outputs not used for training; logs kept up to 30 days for abuse or reliability, Zero Data Retention can be enabled; AUP: no automated decisions with "material detrimental impact" in employment without human supervision; customer must give notices and get consents. Free limits for `openai/gpt-oss-20b`: 10 requests/min, 100/day, 8K tokens/min, 200K/day **for the whole organisation**; paid price $0.17 / $0.36 per million input / output tokens; listed as a production model, no deprecation | 100 requests a day shared by every visitor is far too little for public search parsing or chat. **Recommend the public instance runs with `JOBMATCH_LLM_PROVIDER=none`**; show the LLM features in a recorded demo, or enable them for the admin account only (needs a code change). The rate-limit page's table placement (free vs developer) was ambiguous: confirm on the account's limits page |

Remotive's API documentation link redirects to a different GitHub organisation; that page wasn't
read. None of this is legal advice.

## 10. Pillow advisory: evidence, not dismissal

**Advisory:** GHSA-rr9w-vmjp-9cg9 / CVE-2026-137940, published 2026-12-21. GitHub's database:
Moderate, CVSS 4.0 score 5.7 (local attack vector, high complexity, availability only). The Pillow
project's own advisory: Low, patched in 13.1.0. Affected: ≤ 13.0.0. Effect: `ImageMath` integer
divide or modulo of `INT32_MIN` by `-1` crashes the process (SIGFPE). The project's description
of who is affected: an application that "performs an ImageMath divide or modulo with a `-1`
operand on pixels from an untrusted mode-`I` image".

**Our version:** pillow 13.0.0 (affected), pulled in only by fastembed 0.9.1. **13.1.0 is not on
PyPI** (`pip index versions pillow`, 2026-12-23: latest 13.0.0), so there is no fixed version to
upgrade to yet.

**Exposure, checked in the production image:**

| Question | Result |
|---|---|
| Is PIL loaded? | **Yes**, in every API, worker and résumé-reader process: pypdf 7.2.0 imports PIL in its `__init__` to report its version |
| Is `PIL.ImageMath` ever loaded? | No: not after importing the API and ingest code, loading both models, embedding, reranking, reading a text-free PDF or reading a PDF containing an image |
| Does any installed package outside Pillow use `ImageMath`? | No (searched all of site-packages) |
| Can a user upload images? | No: résumés must be PDF or DOCX (decided by the first bytes); TIFF is refused |
| Worst case if reached | the résumé reader runs in a separate, time-limited child process (Phase 6B), so a crash there gives the user an error, not a dead API |

**Assessment:** the vulnerable library is installed and loaded, but no tested code path loads or
calls the vulnerable function, and attackers can't supply TIFF images. The residual risk is a
future dependency or code change starting to use `ImageMath`. **Action:** keep it open in the
security review; upgrade to 13.1.0 as soon as it is on PyPI (and fastembed allows it); have
`pip-audit` in CI fail on it again once a fix exists, so it can't be forgotten.

## 11. Keeping reserved evaluation postings out of extraction

**How it works today:** `evals.backfill.held_out()` reads the 60 reserved keys
(`source:external_id`) from `evals/data/extraction_holdout.json`. `ingest extract` and `ingest
sync` (when run with the LLM) pass them as `do_not_extract`, and the SQL excludes them.

**The flaw:** the path is relative to the current directory, and a missing file returns an empty
set. So the guard **fails open**: in the production image (which has no `evals/` folder) and when
a command runs from another directory, nothing is excluded, without any warning.

**Why production is safe today:** the worker runs `--no-llm`, the public instance should run
without an LLM (§9), and the production database is separate from the evaluation database, so it
can't change evaluation results. Groq doesn't train on API inputs (Services Agreement §4.2).

**Proposed fix** (not implemented: `evals/backfill.py` is part of the 7C harness, so changing it
waits until the 7C confirmatory runs are finished and you approve). *Update 2026-12-25: 7C is
complete; the fix is implemented (2026-12-25, uncommitted at the time of writing):
[fix-plan-7c.md §5](fix-plan-7c.md#5-fail-closed-reserved-posting-protection).*

1. Ship the 60 keys (keys only, no labels) inside the package and load them by package path, not
   the current directory.
2. Fail closed: any command that would call the LLM for extraction refuses to start if the list
   can't be loaded, unless an explicit flag says the evaluation is over.
3. Apply the exclusion at the lowest level (`extract_pending` in `sync.py`), so every caller is
   covered.
4. Tests: the keys load from another directory; a missing list stops `extract` and `sync`
   without `--no-llm`; reserved keys are never sent to a fake LLM.
5. Keep the production database and the evaluation database separate, and never copy a
   production `extraction_cache` into the evaluation database.

## 12. What can be shown safely without real users or résumés

Safe today, on a public instance:

- search (keyword, meaning, hybrid; filters by rules) and job pages, with source attribution;
- the health and readiness endpoints, and the HTTPS, headers and rate-limit behaviour;
- the admin page signed in as yourself (counts only, no personal data).

Needs a code change first (§15, decision 6), because anyone can register today and then upload a
résumé, use the assistant and store memories:

- `JOBMATCH_REGISTRATION_ENABLED=false` (registration answers 403; the owner's account is created
  with the admin CLI), or a shared read-only demo account;
- `JOBMATCH_RESUME_UPLOAD_ENABLED=false`;
- a visible banner: "Demonstration with public job postings. Accounts are closed; please don't
  enter personal data.";
- `noindex` on job pages (Remotive's Google Jobs clause);
- a switch to leave out a source (Arbeitnow, until its answer).

Shown as recordings made locally with fictional data, not live: résumé → profile review,
recommendations with reasons, the assistant with tool calls and its write confirmation, data
export and account deletion.

## 13. Deployment checklist

Before (decisions and code, nothing public yet):

- [ ] Decisions in §15 made.
- [ ] 7C confirmatory runs finished; 7D, 8A and the 8B changes reviewed and merged by you.
- [ ] Code: registration and résumé switches, demo banner, `noindex`, source switch,
      fail-closed holdout guard, embedding batch size, Caddy HTTPS config, `/data` volume.
- [ ] CI: Trivy, `pip-audit`, `npm audit` added; the first hosted GitHub Actions run green.
- [ ] Source terms and Groq limits re-read on the day; Arbeitnow answer or exclusion.

Server:

- [ ] VM created (4 GB), SSH key only, firewall 22/80/443, automatic OS security updates,
      Docker Engine and the Compose plugin from the official repository.
- [ ] DNS A/AAAA records for the domain point to the VM.
- [ ] `git clone` at the reviewed commit; images built on the VM with a dated tag.
- [ ] `scripts/make-secrets.sh` on the VM; offline copy of the secrets saved.
- [ ] `docker compose -f docker-compose.prod.yml up -d --wait` with Let's Encrypt staging;
      then production certificates.
- [ ] `python3 scripts/smoke_test.py https://<domain>` (cookie and address checks adapted to HTTPS).
- [ ] Admin account with `python -m jobmatch_ai.admin grant`.
- [ ] Worker started; first sync watched in the logs; attribution checked on each source's jobs.
- [ ] Backup cron + off-site upload + one restore drill from the off-site copy.
- [ ] Uptime monitor on `/api/ready`; one test alert received.

After:

- [ ] Check the admin page metrics after 24 h: requests, errors, sync freshness, dead letters.
- [ ] Monthly: restore drill, image rebuild, review of advisories and source terms.

## 14. Rollback

| What went wrong | Rollback |
|---|---|
| New application version misbehaves | set `API_IMAGE`/`WEB_IMAGE` to the previous dated tag (kept on the VM) and `up -d --wait api web`; migrations are backward-compatible for one release ([deploy.md](deploy.md#rollback)) |
| A migration damaged data | stop api and worker, restore the last backup into a new database, verify, switch over ([backup-restore.md](backup-restore.md)) |
| HTTPS fails after a config change | restore the previous `Caddyfile` from Git and restart the proxy; certificates are kept in the `/data` volume |
| The server is lost | new VM, same secrets from the offline copy, restore the off-site backup ([backup-restore.md](backup-restore.md#restore)) |
| A terms problem is reported by a source | stop the worker, switch the source off, expire its jobs; answer the source |
| Abuse or unexpected cost | stop the proxy (`docker compose stop proxy`): the site goes offline, nothing is deleted |
| Take the demo down completely | `docker compose down` (volumes kept), then delete the VM after a final backup; DNS record removed |

## 15. Decisions needed from you

**Decided 2026-12-23:** don't buy hosting or a domain yet (1–3 open until then); no public LLM
access (4); leave Arbeitnow out of public deployment until its permissions are clear (5); build
the restricted demonstration mode on synthetic data (6, done); the holdout guard fix stays
deferred until 7C is complete (7); embedding batch 16, verified (8, done); add dependency and
container scanning (done; Dependabot needs no account). 9–11 are still open.

1. **Host:** Hetzner 4 GB VM (≈ €6.50 + VAT, recommended), Oracle Always Free (€0, reclamation
   and capacity risk), or a platform split (more cost or complexity). Region (EU is cheapest at
   Hetzner).
2. **Monthly cost ceiling**, and who holds the account and payment method (account creation and
   payment are yours to do).
3. **Domain:** buy one (price not checked), or use a free subdomain service (not researched).
4. **LLM on the public instance:** off (recommended), admin-only, or a paid Groq plan with a hard
   budget.
5. **Arbeitnow:** email them about a public non-commercial demo, or leave it out publicly.
6. **Demo mode code changes** (§12): closed registration, résumé upload off, banner, `noindex`,
   source switch. Approve them as 8B code work.
7. **Holdout guard fix** (§11): approve it, to be implemented after 7C finishes.
8. **Embedding batch size** 64 → 16 (≈ 600 MB less peak memory). Needed for a 2 GB server,
   optional on 4 GB.
9. **Off-site backup storage:** Backblaze B2 or Cloudflare R2 (both need an account).
10. **Uptime monitor:** UptimeRobot (account) or none.
11. **Image builds:** on the server (no registry) or pushed to GitHub's registry (publishes the
    images).
12. **Scanning in CI:** add Trivy, `pip-audit` and `npm audit` steps, and enable Dependabot.

Sources read 2026-12-23: hetzner.com/cloud (cost-optimized, regular-performance);
docs.oracle.com Always Free resources; digitalocean.com/pricing/droplets;
aws.amazon.com/lightsail/pricing; render.com/pricing, render.com/docs/free,
render.com/docs/postgresql-extensions; docs.fly.io/about/pricing, docs.fly.io/mpg;
railway.com/pricing; cloud.google.com/run/pricing; vercel.com/pricing and fair-use guidelines;
neon.com/pricing; supabase.com/pricing; backblaze.com/cloud-storage/pricing;
developers.cloudflare.com/r2/pricing; uptimerobot.com/pricing;
github.com/aquasecurity/trivy and trivy-action; caddyserver.com/docs/automatic-https;
github.com/remotive-com/remote-jobs-api; arbeitnow.com/blog/job-board-api;
github.com/Jobicy/remote-jobs-api, jobicy.com/jobs-rss-feed, jobicy.com/terms-and-conditions;
groq.com/terms-of-use, console.groq.com/docs/legal (Services Agreement, AI policy),
console.groq.com/docs/your-data, console.groq.com/docs/rate-limits, console.groq.com/docs/models,
console.groq.com/docs/deprecations; github.com/advisories/GHSA-rr9w-vmjp-9cg9,
github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9,
osv.dev/vulnerability/GHSA-rr9w-vmjp-9cg9. Failed or refused: oracle.com free-tier FAQ,
koyeb.com/pricing, trivy.dev.
