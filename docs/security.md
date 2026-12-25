# API reliability and security

Phase 6B. What the API refuses, how often a client may ask, what an error looks like, and which
browser protections the web app uses. Sign-in, sessions and the admin role are in
[auth.md](auth.md); the web app in [web.md](web.md).

Code: [ratelimit.py](../src/jobmatch_ai/ratelimit.py),
[api/errors.py](../src/jobmatch_ai/api/errors.py),
[api/middleware.py](../src/jobmatch_ai/api/middleware.py),
[api/deps.py](../src/jobmatch_ai/api/deps.py) (`client_ip`, `limit_ip`, `limit_user`),
[profile/documents.py](../src/jobmatch_ai/profile/documents.py) (résumé safeguards and
redaction), [web/proxy.ts](../web/proxy.ts) (content security policy).
Tests: [test_api_reliability.py](../tests/test_api_reliability.py),
[test_feedback.py](../tests/test_feedback.py), [test_admin.py](../tests/test_admin.py),
[test_auth.py](../tests/test_auth.py), [test_resume_documents.py](../tests/test_resume_documents.py),
[web/e2e/reliability.spec.ts](../web/e2e/reliability.spec.ts).

This is a student project. Nothing here has been reviewed by a security professional, and the
tests show that specific protections work, not that the application is secure.

## One error shape

Every error, from every endpoint, has the same JSON body:

```json
{"detail": "A sentence a person can read.", "code": "rate_limited"}
```

`detail` is written for the user. `code` is stable and meant for programs: the web app reacts to
codes, not to sentences. Invalid input adds `errors: [{"field": "password", "message": "..."}]`
with the field and the reason, but never the value that was sent (it might be a password).
An unexpected failure is a 500 with `request_id`; the full error is in the server log under that
id, and the answer has no stack trace, SQL, file path or exception text (tested with a fake
error that contains a "password").

| Status | Codes | When |
|---|---|---|
| 401 | `not_signed_in`, `session_expired`, `invalid_credentials` | no cookie; ended session; wrong email or password |
| 403 | `admin_only`, `cross_site` | not an admin; a change sent by another website |
| 404 | `not_found`, `job_not_found`, `no_profile` | missing, or someone else's (never 403, so ids can't be probed) |
| 409 | `email_taken`, `no_profile`, `busy`, `interrupted`, `conflict` | state conflicts; `busy`: the conversation is answering; `interrupted`: the server stopped mid-answer |
| 413 | `too_large` | body over the limit (64 KB by default) |
| 422 | `invalid_input`, `invalid_file` | validation; a résumé file that can't be read |
| 429 | `rate_limited`, `login_paused`, `too_many_turns` | limits below; always with `Retry-After` |
| 500 | `internal_error` | a bug; quote `request_id` |
| 503 | `busy` (résumé reading), `unavailable` | too many résumés at once; database down (`/ready`) |

**Errors during a stream.** The assistant's Server-Sent Events end with one `error` event,
`{"detail": ..., "code": "turn_failed" | "busy"}`, if the turn fails after it started. Actions
are committed as they happen, so the page keeps showing "These changes were made and stay made"
when the final answer fails (browser test: a save, then the scripted AI provider fails).

The 413 for an oversized body is produced by Starlette before any handler runs, as plain text.
The middleware rewrites it into the same JSON shape so the web app can read it.

## Rate limits

A **rate limit** caps how often one client may do something in a time window. Without one, a
single script can guess passwords, run up the LLM bill, or keep the database busy for everyone.

| Name | Per | Limit | On |
|---|---|---|---|
| `register_ip` | address | 10 / hour | `POST /auth/register` |
| `login_ip` | address | 30 / 15 min | `POST /auth/login` (every attempt) |
| `login_fail_account_ip` | email + address | 5 / 15 min | wrong passwords ([auth.md](auth.md#slowing-down-guessing-without-locking-people-out)) |
| `login_fail_account` | email | 20 / hour | wrong passwords; skipped by a browser with a device cookie |
| `login_fail_device` | device cookie | 5 / 15 min | wrong passwords from a known browser |
| `search_ip` | address | 30 / min | `POST /search` without an account |
| `search_user` | user | 60 / min | `POST /search` signed in |
| `job_ip` | address | 120 / min | `GET /jobs/{id}` |
| `recommendations_user` | user | 30 / min | recommendations and their summary |
| `interactions_user` | user | 120 / min | save, dismiss, undo |
| `resume_user` | user | 10 / hour | `POST /me/resume` (may call the LLM) |
| `feedback_user` | user | 60 / hour | `POST /me/feedback` |
| `agent_message_user` | user | 20 / 10 min | assistant messages (both endpoints) |
| `agent_day_user` | user | 200 / day | assistant messages (both endpoints) |
| `max_concurrent_turns` | user | 2 at once | answers running at the same time over all conversations: 429 `too_many_turns` |

A retry of an already answered assistant message (same `client_message_id`) returns the stored
answer and is not counted. Overrides: `JOBMATCH_RATE_LIMITS='{"search_ip": [60, 60]}'`
(count, seconds; validated). `JOBMATCH_RATE_LIMITS_ENABLED=false` switches them off, for
load tests only.

**How it counts.** Fixed windows in PostgreSQL: one row per (limit, who, window start) in
`rate_limit_counters`, raised with one `INSERT ... ON CONFLICT DO UPDATE ... RETURNING count`.
Over the limit: 429 with `Retry-After` = seconds until the window ends. `who` is stored as the
first 32 hex characters of its SHA-256, never as an address or email. About 1 in 50 requests
deletes windows older than the longest limit (at least a day), so the table can't grow without
bound, and nothing is kept in process memory.

Trade-offs: a fixed window allows up to twice the limit around a window's edge (a sliding
window or token bucket would not), and each limited request costs one small write. For slowing
down abuse that is acceptable.

**Several API processes.** All processes share the counters through the database, so the
limits hold across instances, and a restart doesn't reset them. This has not been load-tested.
If the write per request becomes a bottleneck, the same interface (`hit`, `check`, `reset`)
can move to Redis with an atomic `INCR` and `EXPIRE` (Phase 8; not added now, because it
would be one more service to run). The résumé reader's limit of two files at once is per
process.

**Order of checks.** FastAPI validates a request body before dependencies run, so invalid input
gets 422 without being counted, and an oversized body gets 413 before it is parsed. Valid
requests are then counted before any expensive work: before the search, the résumé parsing,
or the LLM. Tests check that a too-long assistant message creates no message row, no counter
and no LLM call, and that invalid feedback stores nothing.

## Which address is the client?

Per-address limits need the client's address. The connection's peer is what the server can
trust; an `X-Forwarded-For` header can be written by anyone.

- `client_ip()` uses the peer address. Only if the peer is listed in
  `JOBMATCH_TRUSTED_PROXIES` does it read `X-Forwarded-For`, and then it takes the **rightmost**
  address that isn't one of our proxies: each proxy appends what it saw, so everything to the
  left of that was written by the client (tested with made-up headers).
- **Next.js is not a trusted proxy.** Its rewrite to the API keeps an `X-Forwarded-For` header
  the browser sent and only adds one when there is none (read in Next's server code). Locally,
  every request through Next arrives from 127.0.0.1, so per-address limits apply to all local
  users together; they are generous for that reason.
- **Run uvicorn with `--no-proxy-headers`.** By default uvicorn believes `X-Forwarded-For`
  from 127.0.0.1, which is where Next runs, and would hand the API whatever the browser wrote.
  The browser-test server sets `proxy_headers=False` for the same reason.
- In production (8A, [deploy.md](deploy.md)), Caddy is the only container reachable from
  outside, and it **overwrites** `X-Forwarded-For` with the address it saw. The Compose file
  sets `JOBMATCH_TRUSTED_PROXIES=["172.30.0.0/24"]`, the network that only Caddy and the web
  server share with the API. Entries may be single addresses or networks (CIDR); a malformed
  entry stops the app from starting instead of being ignored. The smoke test sends a spoofed
  header through the real proxy and checks that the per-address limit still applies.

## Input limits

Everything is checked before work starts. Most limits are Pydantic fields, so they also appear
in the OpenAPI document.

| Input | Limit |
|---|---|
| Any request body | 64 KB (413), except the two below |
| Résumé upload | 5 MB file (request limit 5 MB + 100 KB) |
| Profile (`PUT /me/profile`) | 200 KB; 100 skills, 30 jobs, 10 schools, 10 titles, lines of 200 characters, no control characters |
| Search query | 500 characters; 10 locations, 20 excluded words; 1–50 results |
| Recommendations | 1–50 per page; history 1–200 |
| Assistant message | 1–2,000 characters; `client_message_id` 8–64 safe characters; 6 tool calls and 60 s per turn |
| Memory | 3–300 characters |
| Preferences | 10 locations, 20 excluded words, salary 0–100,000,000 |
| Feedback | rating ±1, a reason from a fixed list, comment ≤ 500 characters (also a database check) |
| Ids in paths | 1 to 2⁶³−1 |
| Unknown fields | refused (`extra="forbid"`) on every input model |

**Résumé files** are untrusted input to complex parsers (PDF and DOCX, which is a zip file):

- the type is decided by the first bytes, not the file name;
- PDF: at most 10 pages, 5 MB of content per page, no encrypted files;
- DOCX: at most 300 parts, 50 MB unpacked, and no part that unpacks to more than 200 times its
  packed size once it is over 1 MB (a "zip bomb" would);
- at most 16,000 characters of text are used;
- **time limit (new in 6B):** the file is read in a separate process that is killed after
  `JOBMATCH_RESUME_PARSE_SECONDS` (default 10). A slow or hostile file can't hold an API worker.
  At most two files are read at once per process; more give 503 `busy` with `Retry-After`.
  On Linux the worker is also limited to 1 GB of memory (macOS ignores that limit).
  A test (6C) checks that no worker process is left and every slot is free after a success,
  a file's own error and a timeout; another uploads a 1 MB PDF to show that the 64 KB default
  doesn't apply to the upload route.

Starting a process costs about 0.1–0.5 s per upload, which is acceptable for an action a user
does rarely.

## Browser security headers

A **security header** is an instruction to the browser about what a page may do.

**API answers** (JSON and event streams, never pages):
`Content-Security-Policy: default-src 'none'; frame-ancestors 'none'`,
`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`,
`Cross-Origin-Resource-Policy: same-origin`, on every answer including errors and the 413.

**Web pages** ([web/proxy.ts](../web/proxy.ts), [web/next.config.ts](../web/next.config.ts)):

| Header | Value | Why |
|---|---|---|
| `Content-Security-Policy` | `default-src 'self'; script-src 'self' 'nonce-…' 'strict-dynamic'; style-src 'self' 'nonce-…'; img-src 'self' blob: data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'` (+ `upgrade-insecure-requests` over https) | only our own scripts run; an injected `<script>` lacks the per-request nonce |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains`, over https only | the browser never falls back to http |
| `X-Frame-Options` | `DENY` | no framing (clickjacking); `frame-ancestors` for newer browsers |
| `X-Content-Type-Options` | `nosniff` | files are used as the type they are declared |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | other sites see at most our origin |
| `Permissions-Policy` | `camera=(), microphone=(), geolocation=()` | the app needs none of them |
| `Cross-Origin-Opener-Policy` | `same-origin` | other sites' windows can't reach ours |

The nonce is new for every page view, which is why every page is rendered per request
(`await connection()` in the layout). In development Next.js needs `'unsafe-eval'` and inline
styles, so `next dev` gets a looser policy; the production build gets the strict one. Inline
`style` attributes were moved into CSS classes so the strict policy needs no `'unsafe-inline'`.

Verified in a real browser (Chrome, through Playwright) against both the production build and
`next dev`: the headers are present, the nonce changes per view, and visiting search, sign-up,
recommendations, the assistant, profile, settings, memories and saved jobs produces **no** CSP
violation in the console.

**Links to job postings** come from external sources. They are shown only if they are `http`
or `https` and have no user name in them (`https://bank.example@evil.example` is refused), and
they open with `rel="noopener noreferrer"`. **Redirects after sign-in** go only to a path on
this site: `//evil.example`, `/\evil.example` and anything with control characters fall back to
the default page (unit-tested).

**Secrets in the web app.** The web app has no secrets. `API_URL` has no `NEXT_PUBLIC_` prefix,
so it is never sent to the browser; there are no `NEXT_PUBLIC_` variables at all. The session
token is httpOnly. The LLM key exists only in the API's environment.

## Privacy and the AI provider

**Data minimisation** means collecting and sending only what a feature needs.

- Without consent (the default), a résumé is read by rules on our server and nothing leaves it.
- With consent, the résumé **text** goes to the configured LLM provider, after removing: emails,
  links, phone numbers, labelled personal lines (name, address, date and place of birth,
  nationality, marital status, gender, religion; in English, German, French and Dutch), street
  addresses with a house number, five-digit postcodes (the city stays, because matching needs
  it) and a line near the top that looks like a person's name. The answer lists what was
  removed ("1 × email address", "1 × possible name"), and the page shows it.
- These are rules, not anonymisation. A name written in an unusual way, inside a sentence,
  or a postcode in another format (such as Dutch "1017 GL") can remain. Test files are fictional.
- The assistant sends the message, a short profile, relevant memories and tool results to the
  provider; the page says so above the message box.
- The file itself is never stored and never sent. Logs never contain résumé text (tested).
- Admin statistics contain counts only: no profile, résumé, message, search query or email
  (tested by searching the answer for planted private text).
- Feedback stores a rating, an optional reason code and an optional comment; the comment box
  asks not to include personal details.

Account deletion, data export, retention and the list of what each LLM call sends are in
[privacy.md](privacy.md) (8A).

## Limits of this testing

- The tests prove that the listed protections behave as described for the cases written down.
  They don't find unknown weaknesses; that takes review, fuzzing and penetration testing.
- Rate limits were tested for correctness, not under load or with many processes.
- The résumé time limit is tested with a limit too short to start a process, not with a real
  slow file, which is hard to build reliably.
- The CSP check covers the pages listed above. A page added later needs its own check.
- Not covered yet: email verification, password reset, a CAPTCHA, and audit logging of admin
  actions.

## Phase 8A security review

A structured self-review of the code and the production setup on 2026-12-23, **not a
professional audit or penetration test**. It says what was checked and how; it doesn't make
the application safe for real users. ✅ checked and tested, ◐ partly, ❌ open.

| Area | State | What was checked |
|---|---|---|
| Passwords | ✅ | Argon2id (pwdlib); a dummy hash is checked for unknown emails so timing doesn't reveal accounts |
| Sessions | ✅ | HS256 token carrying a session id that must exist in `auth_sessions`, not revoked, not expired (8 h default). Sign-out, account deletion and the operator's revoke-all end sessions at once. Cookie `HttpOnly`, `SameSite=Strict`, `Secure` in production (smoke test) |
| Signing secret | ✅ | Production refuses to start without one of ≥ 32 characters; read from a secret file, never from the image |
| CSRF | ✅ | Every POST/PUT/DELETE: `Origin` must be our own or listed, `Sec-Fetch-Site: cross-site` refused; plus `SameSite=Strict`. Smoke test through the real proxy |
| Trusted proxies | ✅ | Caddy overwrites `X-Forwarded-For`; only the internal network is trusted; uvicorn runs with `--no-proxy-headers`; spoofing tested through the stack |
| Rate limits | ◐ | Counted in PostgreSQL across processes; new limits for export (10/h) and account deletion (5/h). Not load-tested |
| Security headers | ✅ | Nonce CSP, `nosniff`, `DENY` framing, no `Server` header; checked after both proxies by the smoke test |
| Input and upload limits | ✅ | Proxy refuses bodies over 6 MB; the API keeps its own limits (64 KB default, 5 MB résumé, parser time limit) |
| Logging and secrets | ✅ | Spot-check of the whole stack's logs after the smoke test: none of the secret values (or 12+ character fragments of the database URLs) appear, no email address appears, Caddy redacts `Cookie` and `Set-Cookie`. `docker inspect` shows no secret in any container's environment; `docker history` of both images contains none |
| Database privileges | ✅ | App role can't create, alter or drop tables (tested with SQL); migrations run as the owner in a separate container |
| Containers | ✅ | Non-root users, read-only root file system, `cap_drop: ALL`, `no-new-privileges`, base images pinned by digest; the database has no published port and no internet route |
| Python dependencies | ◐ | `pip-audit` on the 194 locked runtime packages (2026-12-23): 1 known vulnerability, pillow 13.0.0, CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9 (a crash in `ImageMath` integer division on crafted images). No fixed version on PyPI. *Corrected in Phase 8B:* this row first said the app never imports PIL; it does (pypdf imports it in every process). See "Dependency and container scanning" below for the evidence |
| npm dependencies | ✅ | `npm audit`: 0 vulnerabilities, production and development dependencies (2026-12-23) |
| Container images | ◐ | 8A: not scanned. 8B: Trivy, see "Dependency and container scanning" below |
| TLS | ❌ | 8A serves plain HTTP on 127.0.0.1 only; HTTPS (Caddy's automatic certificates) is 8B |

**Open risks**, in rough order of importance before any real user:

1. No HTTPS yet; must exist before anything is reachable from another machine.
2. No email verification or password reset (needs an email service: approval).
3. No external monitoring or alerting: an outage is noticed only by looking.
4. Backups stay on the same machine; no off-site copy, no encryption at rest beyond file modes.
5. Rebuilds aren't scheduled, so OS-level fixes arrive only when someone rebuilds (8B adds
   image scanning and a monthly rebuild to the checklist, not an automatic rebuild).
6. The pillow advisory above stays open until a fixed release exists.
7. The migrate container uses the database owner, which can drop anything; it runs only at
   start-up, but its secret is on the same disk as the others.
8. Rate limits and the résumé reader's concurrency limit weren't tested under load; the
   résumé limit is per process.
9. Docker doesn't restart unhealthy containers, only exited ones; a hung API stays hung until
   someone acts.
10. Deleted accounts remain in backups for up to 14 days, and come back after a restore unless
    the deletion is re-applied by hand.
11. No audit log of admin actions.

## Dependency and container scanning (Phase 8B)

Run locally on 2026-12-23 and automated in `.github/workflows/security.yml` (every push and
pull request, and every Monday, because advisories appear without code changes). Dependabot
(`.github/dependabot.yml`) proposes version updates weekly.

| Scanner | What | Fails on | Local result (2026-12-23) | GitHub (2026-12-25) |
|---|---|---|---|---|
| pip-audit 2.10.1 | every package in `uv.lock`, by exact version and hash, nothing installed | any known vulnerability | **fails**: 1, pillow 13.0.0, CVE-2026-137940, no fix version | **fails**: the same single finding |
| npm audit (npm 11.21.3) | `web/package-lock.json` | runtime packages: any; build tools: high or critical | 0 vulnerabilities | passes |
| Trivy 0.77.0 | the API and web images (OS and language packages) | high or critical **with a released fix** | passes, after one change (below) | passes |

**First hosted runs (2026-12-25)**, commit `63709bb`: run 51785940612 for the push and run
51786018414 for pull request #1. In both, only the pip-audit step failed, on the one Pillow
finding above; no other step failed and no check reported a warning. GitHub secret scanning and
push protection are on, and secret scanning reported no alerts.

Dependabot alerts and Dependabot security updates were off at first and were turned on in the
repository settings on 2026-12-25. Their first scan raised one alert, the same Pillow advisory
with no patched version, from `uv.lock`. Security updates don't wait for the cooldown, so a pull
request should appear once a fixed Pillow is released. GitHub runs scheduled workflows (the
Monday scan) and reads `dependabot.yml` only from the default branch, so the weekly scan and the
weekly version updates start once `phase-7d-ci` is merged into `main`.

**Nothing is suppressed.** There is no `--ignore-vuln`, `.trivyignore` or audit exception in the
repository, so the Security workflow will fail on Pillow until a fixed version is published.
That is deliberate: a red check that names a known, documented risk is more honest than a green
one that hides it.

**Trivy, in detail** (full JSON, all severities, arm64 images built locally):

- API image (Debian 13.8): 0 critical, 53 high, 77 medium, 69 low, 22 unknown. Every high
  finding is in a Debian package (util-linux, glibc, sqlite, systemd libraries, ncurses, dpkg,
  perl) with no released fix ("affected" or "fix deferred" by Debian). Pillow shows up as medium
  with no fix.
- Web image (Debian 12.15): 1 critical (zlib, CVE-2023-45853, "will not fix" by Debian),
  34 high. The 22 high findings that had a fix were all in `tar` **inside npm** (and npm's
  `promzard` had one more, without a fix); the Node base image ships npm, but the server never
  uses it. The runtime stage now deletes npm, npx,
  corepack and yarn (`web/Dockerfile`); after that, the high/critical-with-fix scan passes for
  both images.
- `ignore-unfixed` is a policy, not a suppression of one advisory: a finding without a released
  fix can't be fixed by us, only by the distribution. Those are re-checked at every weekly scan
  and picked up by the monthly rebuild ([deploy-checklist.md](deploy-checklist.md)). CI builds
  amd64 images, so its counts may differ from these arm64 ones.

**The Pillow advisory** (GHSA-rr9w-vmjp-9cg9 / CVE-2026-137940). The evidence gathered in Phase 8B
([deploy-plan-8b.md, section 10](deploy-plan-8b.md#10-pillow-advisory-evidence-not-dismissal)):

- Affected version installed: 13.0.0, pulled in by fastembed 0.9.1. The Pillow project's own
  advisory says 13.1.0 fixes it, but 13.1.0 isn't released. Checked again on 2026-12-25: the
  newest release on PyPI and on GitHub is 13.0.0; GitHub's advisory database lists no patched
  version, and OSV lists 13.0.0 as the last affected version; `uv lock --upgrade-package pillow`
  finds nothing newer.
- Severity: medium (GitHub). CVSS 4.0 `AV:L/AC:H/AT:P/PR:N/UI:P/VA:H`: a crash (availability),
  no data read or changed.
- PIL is loaded in every API, worker and résumé-reader process (pypdf imports it).
- `PIL.ImageMath` was not loaded on any path tested (API and ingest imports, both models,
  embedding, reranking, a PDF without text, a PDF containing an image), and no installed package
  outside Pillow references it.
- Uploads are PDF or DOCX only, decided by the file's first bytes; the reader runs in a
  time-limited child process, so a crash there would fail one upload, not the API.
- The public demonstration accepts no uploads at all (below).

**Exposure and residual risk (2026-12-25).** The repository is public; the application is not
deployed, and the public demonstration, if hosted, accepts no uploads. Triggering the flaw needs
code that runs an `ImageMath` divide or modulo on an image an attacker supplies. JobMatch never
calls `ImageMath` and never decodes an image: résumés are read for text only (pypdf
`extract_text`, python-docx). Importing all 114 modules of the application loads `PIL.Image`
(fastembed and pypdf import it) but not `PIL.ImageMath`. Residual risk: low. It would grow if
image handling were added, or if a dependency started using `ImageMath`.

Options considered:

- Wait for the fixed release, then `uv lock --upgrade-package pillow` and the full test suite
  (chosen). fastembed accepts any Pillow below 14, so 13.1.0 fits.
- Remove Pillow: not possible. fastembed requires it and imports it when it loads.
- Install Pillow from an unreleased upstream commit: rejected, not an official release.
- Ignore the advisory in pip-audit: rejected. Nothing is suppressed.

Mitigation until a fix exists: the points above and the failing pip-audit check that keeps it
visible. Dependabot security updates are on, so a pull request should appear when a fix is
released; once the workflows are on `main`, the Monday scan also re-checks it every week.
**Status: open, not resolved.**

## The portfolio demonstration (Phase 8B)

With `JOBMATCH_DEMO_MODE=true` ([demo-mode.md](demo-mode.md)) the API answers only
`GET /health`, `/ready`, `/config`, `/jobs/{id}`, `/demo/walkthrough`, `POST /search` and
`GET /auth/me`; everything else gets 403 `demo_mode` before any handler runs, whatever cookie is
sent. It is an allow-list, so an endpoint added later stays closed in the demonstration until
someone adds it on purpose; a test walks every route in the OpenAPI schema to prove it. No LLM
client is ever built, search queries aren't stored, every answer carries
`X-Robots-Tag: noindex, nofollow`, and `/ready` fails if the database contains any account, so the
demonstration can't be pointed at a database with people's data by mistake.
