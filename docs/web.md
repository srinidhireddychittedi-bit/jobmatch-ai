# Web app

Phases 6A and 6B. A Next.js app in [web/](../web/), talking to the FastAPI backend.

## Run it

Three terminals, from the repository root:

```bash
# 1. Database
docker compose up -d db --wait && uv run alembic upgrade head

# 2. API on port 8000. --no-proxy-headers: see docs/security.md ("Which address is the client?")
uv run uvicorn jobmatch_ai.api.app:app --reload --no-proxy-headers

# 3. Web app on port 3100
cd web && npm ci && npm run dev
```

Open <http://localhost:3100> (or <http://127.0.0.1:3100>; both are allowed by default).

**Why port 3100, not Next's usual 3000?** The API accepts changes (sign-in, save, upload) only
from the addresses in `JOBMATCH_WEB_ORIGINS`. When port 3000 is taken by another program,
`next dev` without a port quietly moves to 3001, and then every change is refused with
"Cross-site request refused" (`cross_site`). The scripts now name the port, so `next dev` stops
with an error instead of moving. To use another port, run `npm run dev -- --port 3200` and start
the API with `JOBMATCH_WEB_ORIGINS='["http://localhost:3200"]'`. The API logs the refused origin
to make this easy to spot. `localhost` and `127.0.0.1` are different origins to a browser, which
is why the default lists both.

**localhost and https.** Locally the app is plain http: cookies are not `Secure` (they would
not be sent), there is no HSTS header and no `upgrade-insecure-requests`. With
`JOBMATCH_ENVIRONMENT=production` the cookies are `Secure`, and served over https the pages get
HSTS and `upgrade-insecure-requests` (proxy.ts). Random message ids use
`crypto.getRandomValues`, which, unlike `crypto.randomUUID`, also works on plain http at an
address other than localhost (a phone on the same network, for example).

Production build: `npm run build && npm start`. **`API_URL` (default `http://127.0.0.1:8000`)
is read when the app is built**: change it, then build again.

## Architecture

```text
             browser (React pages, no secrets)
                │  same origin: http://localhost:3100
                │  /search, /profile, …  → pages
                │  /api/*                 → forwarded
                ▼
        Next.js server (next.config.ts rewrites /api/:path* → API_URL/:path*)
                │
                ▼
        FastAPI (port 8000) ── PostgreSQL + pgvector
                │
                └── Groq (LLM), only from the server, only with a key in the server's .env
```

**Why forward through Next.js?** The browser sees one site. The session cookie is then a
first-party cookie, no CORS setup is needed, and the backend's address stays on the server
(`API_URL` has no `NEXT_PUBLIC_` prefix, so Next.js never puts it in browser code). The web
app holds no keys at all: the Groq key is only in the API's environment.

Next.js 16 has two other ways to forward requests. Both were rejected: the `proxy` buffers
request bodies (1 MB limit by default), which breaks a 5 MB résumé upload, and a route handler
would read whole bodies into memory and need its own streaming code. (Phase 6B does use
`proxy.ts`, but only to set the content security policy on pages: its matcher leaves `/api`
alone, so uploads and streams don't pass through it.) The documentation
recommends rewrites for this. Compression is off (`compress: false`) so that Server-Sent Events
aren't held back; a browser test checks that a step appears 3 seconds before the answer.

**Pages fetch in the browser.** Every page is a client component that calls `/api/...` with the
user's cookie. There is no server-side rendering of user data, so there is nothing to cache
and no way for one user's page to be served to another.

## Pages

| Path | Account | What it shows |
|---|---|---|
| `/` | no | What the app does |
| `/register`, `/login` | no | Forms; errors from the API shown as they are |
| `/search` | no | Plain-words query, optional filters, the filters actually used. Only filters set or cleared in the form are sent, so the ones read from the words apply otherwise; *Reset filters* undoes the form ([filters.ts](../web/lib/filters.ts)). Save/dismiss when signed in |
| `/jobs/[id]` | no | One posting with its skills. `null` skills = "not read yet", shown as unknown |
| `/recommendations` | yes | Ranked jobs, score explained as rule-based, reasons, concerns, matched/missing/unknown skills, save, dismiss, undo, "Is this job relevant to you?" |
| `/profile` | yes | Upload (PDF/DOCX ≤ 5 MB), consent box saying exactly what is sent to the AI, draft with warnings and what was removed, edit, save, delete |
| `/saved` | yes | Saved jobs with undo, and the history of decisions |
| `/assistant` | yes | Conversations, streamed answers, job cards, changes made, expandable steps, stop, retry, "Was this answer helpful?" |
| `/settings` | yes | Stated preferences (excluded words, places, workplace, salary), what was inferred, sign out |
| `/memories` | yes | What the assistant was asked to remember: edit, delete, delete all |
| `/admin` | admin | Counts with their definitions and denominators; "not recorded" where nothing is measured. Linked in the menu only for admins |

Private pages show "sign in first" to visitors. That is only a courtesy: the API refuses the data
anyway. If a session ends while a page is open (expired, or signed out in another tab), the
next request gets 401 `session_expired`; the page then signs out and says "Your session has
ended, so you were signed out. Please sign in again." instead of showing errors.

## Feedback

Two small controls, both from [FeedbackButtons.tsx](../web/components/FeedbackButtons.tsx):
"Is this job relevant to you?" on each recommendation and "Was this answer helpful?" under
each assistant answer. 👍 or 👎 is stored at once; "Add a reason (optional)" opens a short list
of reasons and a comment box of at most 500 characters. Pressing the other thumb changes the
stored feedback; "Remove my feedback" deletes it. The buttons show the stored state after a
reload (`aria-pressed`). A thumbs up does not save the job: saving is a separate decision
(browser test). See [security.md](security.md) for what is stored and
[recommendations.md](recommendations.md) for how it could be used.

## Errors on the page

The API answers every error as `{detail, code}` ([security.md](security.md#one-error-shape)).
[lib/api.ts](../web/lib/api.ts) turns it into an `ApiError` with `status`, `message` and `code`,
and pages show `message`. For answers that aren't JSON (a proxy's own error page) it falls back
to a sentence per status. 429 messages say how long to wait ("Please try again in 40 seconds");
a sign-in pause adds "or from a browser you have signed in with before" when that would help.

## Code map

```text
web/
  app/layout.tsx          header, footer, the AuthProvider around every page
  app/globals.css         all styles: plain CSS, mobile first
  app/<page>/page.tsx     one file per page
  components/
    AuthProvider.tsx      who is signed in (asks GET /auth/me), sign-out
    RequireAuth.tsx       wrapper for private pages
    Nav.tsx               responsive menu, skip link
    JobCard.tsx           the one job card, used everywhere
    DecisionButtons.tsx   save / not for me / undo, confirmed by the server
    FeedbackButtons.tsx   thumbs up/down, optional reason and comment
    ProfileEditor.tsx     the profile form, for drafts and the saved profile
    ListField.tsx         "a, b, c" text box ⇄ list
    Status.tsx            Loading, ErrorMessage, Empty
  lib/
    api.ts                fetch wrapper: /api prefix, error codes, session-ended event, SSE requests
    sse.ts                Server-Sent Events parser
    useApi.ts             load one resource: data, error, reload
    format.ts             salary, workplace, dates, safe links, safe redirects, "Not stated"
    files.ts              résumé type and size check
    types.ts              the backend's response shapes
  app/admin/page.tsx      admin counts
  proxy.ts                content security policy with a fresh nonce per page view
  e2e/                    Playwright browser tests
```

No CSS framework, state library or data-fetching library: the app is small enough without
them, and each would be one more thing to learn and keep up to date.

## Streaming the assistant

`POST /me/agent/sessions/{id}/stream` with `{message, client_message_id}` answers with
`text/event-stream`:

```text
event: step
data: {"tool": "search_jobs", "status": "ok", "latency_ms": 41}

event: reply
data: {"session_id": 3, "message": "…", "jobs": [...], "actions": [...], "trace": [...], ...}
```

or `event: error` with `{"detail": "…", "code": "turn_failed"}`. Every 15 seconds of silence the server sends a
comment line (`: ping`) so that proxies don't close the connection. Steps carry no arguments
or results; the final reply has the full trace, which the page shows folded.

The browser's `EventSource` can only send GET requests, so the page uses `fetch()` and reads the
body as a stream ([lib/sse.ts](../web/lib/sse.ts), tested for split chunks, CRLF, comments and
bad JSON).

**Server side.** 404 (not your conversation) and 409 (already answering) are sent as normal
responses before the stream starts. Then the turn runs in its own thread with its own
database session and writes events into a queue that the response reads. If the browser goes
away, the thread still finishes the turn and stores the reply.

**Retries never run twice.** Each message gets a random `client_message_id`. Sending the
same id again returns the stored reply (marked `replayed`) or 409 if it is still running. The
"Try again" button and a retry after "Stop" reuse the id.

**A completed save stays confirmed.** Each write is committed as soon as it runs. If the AI
provider fails afterwards, the fallback reply still lists it under "Changes made", read back
from the database. If the stream itself breaks, the page lists the write steps that finished
("These changes were made and stay made"), and reloading the conversation shows them from the
stored tool messages.

**Stop** aborts the browser's request only. The page says so: the answer may still be
finished on the server, and "Reload conversation" shows it.

## Security choices

| Risk | What the app does |
|---|---|
| Stolen session token | HttpOnly cookie, never in a response body or `localStorage` |
| Cross-site requests | SameSite=Strict + Origin check on the API ([auth.md](auth.md)) |
| Script injection (XSS) from postings or résumés | All text is rendered by React, which escapes it. No `dangerouslySetInnerHTML` anywhere. Links only for `http(s)` URLs without a user name in them, opened with `rel="noopener noreferrer"`. A content security policy with a per-request nonce stops injected scripts |
| Open redirect after sign-in | `?next=` must be a path on this site: `//…`, `/\…` and control characters are refused (unit-tested) |
| Keys in the browser | None exist there. `API_URL` is server-only |
| Clickjacking, MIME sniffing, window references | `X-Frame-Options: DENY` and `frame-ancestors 'none'`, `X-Content-Type-Options: nosniff`, `Cross-Origin-Opener-Policy: same-origin` |
| Uploads | Checked in the browser (type, size, empty) for a quick answer; checked again on the server by content, size, pages and encryption |
| Double clicks | Buttons are disabled while a request runs; the API treats a repeated save as one decision |

**Content security policy (6B).** [proxy.ts](../web/proxy.ts) makes a random nonce for every
page view and sends a strict policy with it; Next.js puts the nonce on its own scripts. That
needs every page rendered per request (`await connection()` in the layout), which costs a
little server time but no user data is rendered on the server. Inline `style` attributes were
replaced by CSS classes so styles need no `'unsafe-inline'` either. In `next dev` the policy
allows `'unsafe-eval'` and inline styles, which development tools need. The full header list
and how it was verified are in [security.md](security.md#browser-security-headers).

## Accessibility

Skip link, visible focus outline, every input has a label, live regions for loading and errors,
`aria-current` in the menu, `aria-expanded` on the phone menu button, 44 px touch targets,
reduced motion respected. Hidden text gives buttons a full name ("Save Junior Python
Developer"). The feedback buttons say which job they belong to and use `aria-pressed`. Checked
by the browser tests for keyboard-only sign-in and for 375 px and 390 px screens (no sideways
scrolling on the main pages); not audited with a screen reader.

## Tests

```bash
cd web
npm run lint && npm run typecheck   # ESLint (Next.js rules), TypeScript
npm test                            # unit tests of lib/ with Node's built-in runner
npm run build                       # production build
npm run e2e                         # browser tests (see below)
```

`npm run e2e` starts [tests/e2e_server.py](../tests/e2e_server.py), which recreates a database
called `jobmatch_e2e_test`, adds five made-up jobs and runs the real API with a fake embedder
and a scripted assistant, then builds the web app into `.next-e2e` and runs 30 tests in the
Chrome installed on the machine. It also creates a made-up admin account directly in that
throwaway database, raises the per-address limits (every test arrives from 127.0.0.1) and runs
uvicorn without proxy headers. It needs the Docker database running. No AI service is called.
Screenshots go to `web/e2e/.generated/screenshots/` (not committed).

The scripted assistant reacts to words: "find …" searches, "save #2" saves job 2, "remember that
…" remembers, "slow" waits 3 seconds before answering, "fail" makes the provider fail after the
tool ran. So the tests check the page and the safeguards, not how good real answers are.
