# Phase 6A: sign-in and a web app

The exact rules are in [auth.md](../auth.md) and [web.md](../web.md). This guide explains the
ideas from the beginning, using this project's code as the example.

## The whole picture

```text
┌──────────────────────────── your computer ─────────────────────────────┐
│                                                                         │
│  Browser                                                                │
│  ┌───────────────────────────────┐                                      │
│  │ React pages (web/app/*)       │  HTML, CSS, JavaScript               │
│  │ state: user, results, form    │  no keys, no token visible           │
│  └──────────────┬────────────────┘                                      │
│                 │ fetch("/api/me/saved")  + cookie added by the browser │
│                 ▼                                                       │
│  Next.js server :3100  ── rewrites /api/* ──▶  FastAPI :8000            │
│  (serves the pages)                            │ checks the session     │
│                                                │ runs search, ranking,  │
│                                                │ the assistant          │
│                                                ▼                        │
│                                         PostgreSQL + pgvector           │
└───────────────────────────────────────────────┬─────────────────────────┘
                                                 │ only from FastAPI, only with a key
                                                 ▼
                                           Groq (LLM)
```

## Frontend and backend

The **backend** is a program on a server: it owns the data and the rules. Here it is FastAPI
in Python, with PostgreSQL. It decides who may see what, and it is the only part that holds
secrets like the Groq key.

The **frontend** is what runs in the user's browser: pages, buttons, forms. Anyone can read
and change frontend code (open the browser's developer tools), so it can never be trusted to
enforce anything. Hiding the "Saved" page from visitors is a convenience; the real protection
is that `GET /me/saved` returns 401 without a valid session.

**Rule:** the frontend makes things pleasant, the backend makes them correct and safe.

## REST: how they talk

The frontend asks the backend over HTTP. **REST** is a style for that: URLs name things,
methods say what to do with them.

| Request | Meaning |
|---|---|
| `GET /jobs/12` | read job 12 |
| `POST /me/interactions {"job_id": 12, "type": "save"}` | create a decision |
| `DELETE /me/interactions/12` | forget my decisions on job 12 |
| `PUT /me/preferences {...}` | replace my preferences |

The answer has a **status code**: 200 OK, 201 created, 204 done (no body), 401 not signed in,
403 refused, 404 not found, 409 conflict ("already exists", "still answering"), 422 invalid
input, 429 too many attempts, 5xx a server bug. The body is JSON.

All of this is wrapped in one function, [lib/api.ts](../../web/lib/api.ts):

```ts
const saved = await api<JobCard[]>("/me/saved");
```

It adds the `/api` prefix, sends JSON, and turns a failure into an `ApiError` with a sentence a
person can read, taken from FastAPI's `detail` field.

## TypeScript

JavaScript doesn't check types: `job.salary_min.toFixed()` crashes at run time if the value is
`null`. **TypeScript** adds types that are checked before the code runs:

```ts
export type JobCard = { id: number; title: string; salary_min: number | null; ... };
```

Now the compiler refuses `job.salary_min.toFixed()` until the code handles `null`. The types in
[lib/types.ts](../../web/lib/types.ts) mirror the backend's Pydantic models, so the
frontend's idea of the data is written down in one place. They are not checked against the
real API automatically: if the backend changes a field, this file must change too.

## React: components and state

React builds a page out of **components**: functions that take inputs (**props**) and return
what to show.

```tsx
export function JobCard({ job, children }: Props) {
  return (
    <article className="card">
      <h3>{job.title}</h3>
      <dd>{salary(job)}</dd>
      {children}
    </article>
  );
}
```

The same `JobCard` appears in search, recommendations, saved jobs and the assistant: one place
to fix, one look everywhere.

**State** is data that can change while the page is open. When it changes, React draws the
component again:

```tsx
const [decision, setDecision] = useState<"save" | "dismiss" | null>(null);
// after the server confirms:
setDecision("save");          // the buttons turn into "Saved · Undo"
```

**Effects** run code after drawing, for example to load data. React 19's linter warns when an
effect sets state immediately, because that draws twice. [lib/useApi.ts](../../web/lib/useApi.ts)
sets state only when the answer arrives and ignores answers for a page that was already left.

**Context** shares state with every component without passing it down by hand.
[AuthProvider](../../web/components/AuthProvider.tsx) asks the backend once who is signed in;
any component can read it with `useAuth()`.

## Next.js

React draws components; **Next.js** is a framework around it: one folder per page
(`app/search/page.tsx` is `/search`), building and serving the app, and settings like the
`/api` forwarding in [next.config.ts](../../web/next.config.ts).

A component with `"use client"` at the top runs in the browser. Without it, it may run on the
Next.js server. Every page here is a client component that loads its data in the browser with
the user's cookie. That is simpler and means no user's data is ever rendered or cached on the
server.

## Authentication and authorization

Two different questions:

- **Authentication: who are you?** Prove it with a password, get a session.
- **Authorization: what may you do?** Every request for `/me/...` uses the user id from the
  session, and each query filters by it. Asking for another user's conversation 42 answers 404,
  exactly as if it didn't exist.

A system can get the first right and the second wrong: a perfect sign-in is useless if
`GET /conversations/42` returns anyone's conversation. `tests/test_auth.py` signs in two users
and tries every kind of cross-access.

## Password hashing

Never store the password. Store a **hash**: a one-way function of it. At sign-in, hash what was
typed and compare.

A fast hash like SHA-256 is wrong for passwords: a graphics card tries billions per second, so
a leaked table falls to guessing. **Argon2id** is slow and needs a lot of memory on purpose,
and it adds a random **salt** per password, so two users with the same password get different
hashes and precomputed tables don't help. A stored hash looks like
`$argon2id$v=19$m=65536,t=3,p=4$<salt>$<hash>`: the settings travel with it.

One more detail: for an email with no account, the code still checks the password against a
dummy hash. Otherwise "unknown email" would answer faster than "wrong password", and an attacker
could find out who has an account by timing.

## Sessions and JWT

After sign-in, the user shouldn't send the password with every request. They get a **token**.

A **JWT** (JSON Web Token) is three base64 parts: header, claims, signature.

```text
{"alg": "HS256", "typ": "JWT"} . {"sub": "7", "sid": "Xk2…", "iat": …, "exp": …} . <signature>
```

The signature is an HMAC of the first two parts with a secret only the server knows. Anyone can
*read* the claims, but changing `sub` to `8` breaks the signature. So the server can trust a
token it signed without a database lookup.

That strength is also the weakness: a JWT is valid until `exp`, even after sign-out. So here
each token also names a row in `auth_sessions` (`sid`), and the server checks that the row
isn't revoked. Sign-out revokes it, and a stolen copy stops working at once. This is in effect
a server-side session that uses a JWT as a signed, tamper-proof ID.

Classic mistakes this avoids: accepting `alg: none` (decoding names the one allowed
algorithm), a secret in the source code (production refuses to start without one), and
tokens that never expire (8 hours by default).

## Where to keep the token

| Place | Readable by page scripts? | Sent automatically? |
|---|---|---|
| `localStorage` / `sessionStorage` | yes, so injected scripts can steal it | no |
| `HttpOnly` cookie | no | yes, so cross-site requests must be blocked |

This project uses the cookie, with `SameSite=Strict` (the browser doesn't send it with
requests started by other sites) and an `Origin` check on every change. The original kept the
token in `sessionStorage`.

## XSS and CSRF in one paragraph each

**XSS (cross-site scripting):** attacker-controlled text that becomes code in your page. Job
postings and résumés are attacker-controlled. React escapes text in `{...}`, so
`<script>` in a posting is shown as characters. The dangerous exits are
`dangerouslySetInnerHTML` (not used anywhere) and links: `<a href="javascript:...">` runs
code, so [format.ts](../../web/lib/format.ts) only allows `http:` and `https:` links.

**CSRF (cross-site request forgery):** another website makes your browser send a request to
ours, with your cookie. SameSite=Strict stops the cookie; the `Origin` check stops the request.

## Server-Sent Events and streaming

A normal response arrives all at once. The assistant can take several seconds: searching,
reading a job, then writing. **Streaming** sends parts as they are ready, so the user sees
"Searched jobs: done" before the answer.

**Server-Sent Events (SSE)** is a simple streaming format over one HTTP response:

```text
event: step
data: {"tool": "search_jobs", "status": "ok", "latency_ms": 41}

event: reply
data: {...}

```

Lines of `field: value`, a blank line ends an event, a line starting with `:` is a comment
(used as a keep-alive). It goes one way, server to browser. **WebSockets** go both ways but need
more machinery; a chat where the user sends one message and then reads only needs one way.

The browser's built-in `EventSource` only does GET, and a message must be POSTed, so
[lib/sse.ts](../../web/lib/sse.ts) reads the `fetch()` body chunk by chunk. A chunk can end
in the middle of an event, so unfinished text is kept for the next chunk (there is a test
for exactly that).

**Streaming makes failures messier.** The connection can drop halfway. So:

1. The server runs the turn in its own thread and finishes it even if nobody listens.
2. Every message has a random id. Sending it again returns the stored answer instead of
   running the tools again: an **idempotent** retry.
3. Saves are committed as they happen. A broken stream or a failed AI call can't undo them,
   and the page says which ones were made.

## Frontend error handling

Every page that loads data is in one of four states: loading, error, empty, or data. Each
gets a visible, specific message:

- loading: a spinner with words, announced to screen readers (`role="status"`);
- error: the backend's sentence ("Save a profile first, so that jobs can be compared with it.")
  and a "Try again" button where retrying makes sense;
- empty: what to do next ("Nothing saved yet. Save jobs from search");
- network failure: "Can't reach the server", not a stack trace.

The server's message is used as written, because only the server knows what went wrong;
the frontend only replaces technical ones (a bare 500) with a calm sentence.

## End-to-end testing

Unit tests check one function. **End-to-end (E2E)** tests drive a real browser through the real
app: click, type, wait, check what is on screen. They catch what unit tests can't: a button
that calls the wrong URL, a cookie the browser doesn't send, a layout that breaks on a phone.

[Playwright](https://playwright.dev) starts both servers
([playwright.config.ts](../../web/playwright.config.ts)), opens Chrome and runs
[web/e2e/](../../web/e2e/). Tests find elements the way a user does, by role and label:

```ts
await page.getByLabel("Email").fill(email);
await page.getByRole("button", { name: "Sign in" }).click();
await expect(page).toHaveURL(/\/recommendations$/);
```

So a test fails if a label is missing, which is also an accessibility bug. The backend for these
tests uses made-up jobs and a scripted assistant, so runs are fast, free and identical each time.
The price: they say nothing about real AI answers.

## Try it

```bash
docker compose up -d db --wait && uv run alembic upgrade head
uv run uvicorn jobmatch_ai.api.app:app --reload          # terminal 1
cd web && npm ci && npm run dev                            # terminal 2
```

Open <http://localhost:3100> (3000 before Phase 6B), create an account with a made-up email, then open the browser's
developer tools. Under Application → Cookies you see `jobmatch_session` marked HttpOnly; in the
Console, `document.cookie` doesn't show it. Under Network, send an assistant message and click the
`stream` request to watch the events arrive.

## Interview questions

**1. What's the difference between authentication and authorization?**
Authentication proves who you are (password → session). Authorization decides what you may
do: here every `/me` query is filtered by the session's user id, and other users' rows answer
404. I test both, including two signed-in users trying to read each other's data.

**2. Why hash passwords with Argon2 rather than SHA-256?**
SHA-256 is designed to be fast, so leaked hashes can be guessed by the billion. Argon2id is
slow and memory-hard on purpose and salts each password, which makes guessing expensive and
precomputed tables useless.

**3. What is a JWT, and what is its main weakness?**
A signed set of claims: anyone can read it, nobody can change it without the secret. Its
weakness is that it can't be withdrawn before it expires. I pair each token with a session row
so that sign-out really ends it.

**4. Why put the token in an HttpOnly cookie instead of localStorage?**
Scripts can read localStorage, so one XSS bug leaks every session. Scripts can't read an
HttpOnly cookie. The cost is that cookies are sent automatically, so CSRF must be handled: I use
SameSite=Strict and an Origin check.

**5. What is CSRF and how did you prevent it?**
Another site making the browser send a request to ours with the user's cookie. SameSite=Strict
stops the browser from attaching the cookie, and the API refuses changes whose Origin is not an
allowed site. Both are tested.

**6. What is XSS and where could it happen in this app?**
Untrusted text becoming code. Postings and résumés are untrusted. React escapes text, I never
use `dangerouslySetInnerHTML`, and links are allowed only for http(s), so a `javascript:` URL
in a posting isn't clickable.

**7. How do you slow down password guessing?**
Five failures per email in 15 minutes give 429 with Retry-After. I store a hash of the email,
not the email. Limitations: no per-IP limit yet, and someone can lock an account for 15 minutes
by failing on purpose.

**8. Why does the app refuse to start in production without a secret?**
The original signed tokens with a default secret in its public code, so anyone could forge one.
Failing at start-up is better than running insecurely. Locally a random secret per process is
used.

**9. Why did you use Server-Sent Events instead of WebSockets?**
The data flows one way: the user sends a message, then reads the answer as it's built. SSE is
plain HTTP, works through the same proxy and cookie, and is simple to parse. WebSockets would
add a second protocol for no gain.

**10. What can go wrong with streaming, and how do you handle it?**
The connection can drop mid-answer, the user can press Stop, or the AI provider can fail
after a tool ran. The turn finishes on the server anyway, a retry with the same message id
returns the stored reply instead of running again, and saves are committed and confirmed from
the database, so they stay confirmed whatever happens to the stream.

**11. What does idempotent mean, and where did you use it?**
Doing it twice has the same effect as once. Retrying a message with the same id replays the
answer; saving an already-saved job records nothing new. It makes retries safe.

**12. Why forward API calls through Next.js instead of calling FastAPI directly?**
The browser talks to one site, so the cookie is first-party, CORS isn't needed, and the
backend's address and any keys stay on the server. I checked that the forwarding doesn't
buffer the stream; a browser test checks a step appears seconds before the answer.

**13. How do you keep API keys out of the frontend?**
The frontend has none. Only the backend calls Groq. In Next.js only variables starting with
`NEXT_PUBLIC_` are put in browser code; `API_URL` doesn't, and holds just an address.

**14. What is React state, and why does a page "re-render"?**
Data owned by a component that can change, like whether a job was saved. Setting it tells React
to call the component again and update the screen to match. Keeping state close to where it is
used keeps the code easy to follow.

**15. How do you handle errors in the frontend?**
Every request goes through one wrapper that turns a failure into a readable message, from the
server's `detail` when it has one. Each page shows loading, error (with retry), empty and data
states, and a lost network connection gets its own message.

**16. What do your end-to-end tests cover, and what don't they?**
Sixteen tests in a real Chrome: sign-up, sign-in errors, sign-out, keyboard-only sign-in, a
phone screen, search without an account, résumé upload and review, save/undo/dismiss, excluded
words, streaming, stop and retry, a save surviving an AI failure, memories. They use a scripted
assistant and made-up jobs, so they don't measure real answer quality, and nothing was tested
with a screen reader or in Safari or Firefox.

**17. Why not show a percentage for the match score?**
A percentage reads like a probability of being hired. It is a weighted sum of rule-based
features that orders the list, so the page shows "0.40 (rule-based, 0 to 1)" and says it is
not a chance of being hired.

**18. Why must uploads be checked on the server if the browser already checks them?**
Anyone can send a request without the page, so browser checks are only for quick feedback. The
server checks the real file content, size, page count and encryption.
