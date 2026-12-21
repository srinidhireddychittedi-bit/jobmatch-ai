# Web app

Phase 6A. A Next.js app in [web/](../web/), talking to the FastAPI backend.

## Run it

Three terminals, from the repository root:

```bash
# 1. Database
docker compose up -d db --wait && uv run alembic upgrade head

# 2. API on port 8000. JOBMATCH_WEB_ORIGINS must name the web app's address.
uv run uvicorn jobmatch_ai.api.app:app --reload

# 3. Web app on port 3000
cd web && npm ci && npm run dev
```

Open <http://localhost:3000>. If port 3000 is taken, use `npm run dev -- -p 3001` and start the
API with `JOBMATCH_WEB_ORIGINS='["http://localhost:3001"]'`, or changes will be refused with
"Cross-site request refused".

Production build: `npm run build && npm start`. **`API_URL` (default `http://127.0.0.1:8000`)
is read when the app is built**: change it, then build again.

## Architecture

```text
             browser (React pages, no secrets)
                │  same origin: http://localhost:3000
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
would read whole bodies into memory and need its own streaming code. The documentation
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
| `/search` | no | Plain-words query, optional filters, the filters actually used. Save/dismiss when signed in |
| `/jobs/[id]` | no | One posting with its skills. `null` skills = "not read yet", shown as unknown |
| `/recommendations` | yes | Ranked jobs, score explained as rule-based, reasons, concerns, matched/missing/unknown skills, save, dismiss, undo |
| `/profile` | yes | Upload (PDF/DOCX ≤ 5 MB), consent box for the AI, draft with warnings, edit, save, delete |
| `/saved` | yes | Saved jobs with undo, and the history of decisions |
| `/assistant` | yes | Conversations, streamed answers, job cards, changes made, expandable steps, stop, retry |
| `/settings` | yes | Stated preferences (excluded words, places, workplace, salary), what was inferred, sign out |
| `/memories` | yes | What the assistant was asked to remember: edit, delete, delete all |

Private pages show "sign in first" to visitors. That is only a courtesy: the API refuses the data
anyway.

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
    ProfileEditor.tsx     the profile form, for drafts and the saved profile
    ListField.tsx         "a, b, c" text box ⇄ list
    Status.tsx            Loading, ErrorMessage, Empty
  lib/
    api.ts                fetch wrapper: /api prefix, friendly errors, SSE requests
    sse.ts                Server-Sent Events parser
    useApi.ts             load one resource: data, error, reload
    format.ts             salary, workplace, dates, safe links, "Not stated"
    files.ts              résumé type and size check
    types.ts              the backend's response shapes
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

or `event: error` with `{"detail": "…"}`. Every 15 seconds of silence the server sends a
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
| Script injection (XSS) from postings or résumés | All text is rendered by React, which escapes it. No `dangerouslySetInnerHTML` anywhere. Links only for `http(s)` URLs, opened with `rel="noopener noreferrer"` |
| Open redirect after sign-in | `?next=` must be a path on this site (`/…`, not `//…`) |
| Keys in the browser | None exist there. `API_URL` is server-only |
| Clickjacking, MIME sniffing | `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff` on pages |
| Uploads | Checked in the browser (type, size, empty) for a quick answer; checked again on the server by content, size, pages and encryption |
| Double clicks | Buttons are disabled while a request runs; the API treats a repeated save as one decision |

Not done: a Content-Security-Policy header. Next.js needs a nonce per request for a strict one,
which means server rendering every page; listed for 8A.

## Accessibility

Skip link, visible focus outline, every input has a label, live regions for loading and errors,
`aria-current` in the menu, `aria-expanded` on the phone menu button, 44 px touch targets,
reduced motion respected. Hidden text gives buttons a full name ("Save Junior Python
Developer"). Checked by the browser tests for keyboard-only sign-in and a 390 px screen; not
audited with a screen reader.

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
and a scripted assistant, then builds the web app into `.next-e2e` and runs 16 tests in the
Chrome installed on the machine. It needs the Docker database running. No AI service is called.
Screenshots go to `web/e2e/.generated/screenshots/` (not committed).

The scripted assistant reacts to words: "find …" searches, "save #2" saves job 2, "remember that
…" remembers, "slow" waits 3 seconds before answering, "fail" makes the provider fail after the
tool ran. So the tests check the page and the safeguards, not how good real answers are.
