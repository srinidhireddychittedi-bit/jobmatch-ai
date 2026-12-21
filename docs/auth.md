# Sign-in and access control

Phases 6A and 6B. Code: [accounts.py](../src/jobmatch_ai/accounts.py) (passwords, sessions,
device cookies), [api/auth.py](../src/jobmatch_ai/api/auth.py) (the endpoints and sign-in
limits), [api/deps.py](../src/jobmatch_ai/api/deps.py) (who is asking, admin check, client
address), [api/middleware.py](../src/jobmatch_ai/api/middleware.py) (cross-site requests) and
[admin.py](../src/jobmatch_ai/admin.py) (the admin role). Tests:
[tests/test_auth.py](../tests/test_auth.py), [tests/test_admin.py](../tests/test_admin.py).
Limits and errors in general: [security.md](security.md).

## Authentication and authorization

- **Authentication** answers *who are you?* Here: email and password, then a session cookie.
- **Authorization** answers *what may you do?* Here: your own data only (every `/me` endpoint),
  and the admin statistics only with the admin role.

## What a user can do

| Endpoint | Account needed | What it does |
|---|---|---|
| `POST /auth/register` | no | Creates an account and signs in (201). 409 `email_taken` |
| `POST /auth/login` | no | Signs in (200). 401 `invalid_credentials`; 429 `login_paused` or `rate_limited` |
| `POST /auth/logout` | no | Ends the session on the server and clears the session cookie (204) |
| `GET /auth/me` | yes | Who is signed in, whether they are an admin, and until when |
| `POST /search`, `GET /jobs/{id}`, `/health`, `/ready` | no | Public. Remotive's terms don't allow an account to be required to see a listing |
| everything under `/me/...` | yes | The user's own profile, recommendations, feedback, saved jobs, conversations, memories and preferences |
| `GET /admin/stats` | admin | Counts for an administrator (403 `admin_only` for everyone else) |

The answer to register and login is `{id, email, is_admin, session_expires_at}`. The token
itself is only ever in the `Set-Cookie` header.

## Design

```text
browser ──POST /auth/login {email, password}──▶ API
                                               1. sign-in attempts from this address (30 / 15 min) → 429
                                               2. paused for this email? (see "Slowing down guessing") → 429
                                               3. Argon2 check (also run for unknown emails)
                                               4. new row in auth_sessions (id = random sid)
                                               5. JWT {sub: user id, sid, iat, exp}, signed HS256
browser ◀── Set-Cookie: jobmatch_session=<JWT>; HttpOnly; SameSite=Strict; Path=/; Max-Age; (Secure)
browser ◀── Set-Cookie: jobmatch_device=<JWT typ=device>; HttpOnly; SameSite=Strict; 180 days

browser ──GET /me/saved (cookie sent by the browser)──▶ API
                                               1. JWT signature, expiry, claims
                                               2. auth_sessions row exists, not revoked, not expired,
                                                  belongs to the same user
                                               3. the query filters by that user id
```

**Passwords.** Hashed with Argon2id through `pwdlib` (`PasswordHash.recommended()`), the
choice in the current FastAPI security tutorial. Argon2 is slow and memory-hungry on purpose,
so a stolen table is expensive to guess through. 8 to 128 characters; the password may not be
the email. An unknown email is checked against a dummy hash, so both failures take about the
same time and give the same message: nobody can test which emails have accounts by timing.
Registration does say "already exists", which is a deliberate trade-off: the user needs to know.

**Tokens.** A JWT signed with HS256 using `JOBMATCH_JWT_SECRET` (PyJWT). Decoding names the
one allowed algorithm, so an `alg: none` token is refused (tested). A JWT alone can't be
withdrawn before it expires, so each one also names a row in `auth_sessions`: sign-out sets
`revoked_at`, and a copied token stops working at once (tested). The row is checked on every
request, one primary-key lookup.

**Where the token lives.** In an `HttpOnly` cookie. Page scripts can't read it, so a script
injected into the page (XSS) can't steal it; the original kept it in `sessionStorage`, where
any script can. The browser tests check that `document.cookie` doesn't contain it.

**When a session ends.** No cookie gives 401 `not_signed_in`; an expired, revoked or forged
one gives 401 `session_expired` ("Your session has ended. Please sign in again."). The web
app listens for both: any request that gets them signs the page out and shows a sign-in link
with that sentence, instead of a page full of errors (browser test).

**Cross-site requests (CSRF).** A cookie is sent automatically, so another site could try to
make the browser post to us. Three locks:

1. `SameSite=Strict`: the browser doesn't send the cookie with requests started by another site.
2. Every `POST`, `PUT` and `DELETE` whose `Origin` header names another site gets 403
   `cross_site`. The allowed sites are the API's own origin and `JOBMATCH_WEB_ORIGINS`.
   Requests without `Origin` (curl, scripts) are allowed: they don't carry a visitor's cookie.
3. A request the browser marks `Sec-Fetch-Site: cross-site` is refused too (pages can't set it).

**The secret.** `JOBMATCH_JWT_SECRET`, at least 32 characters. In production the settings
refuse to load without it, so the app doesn't start. Locally, a missing secret means a random
one per process: restarting the API signs everyone out, which is fine for development and much
safer than the original's fixed default secret, which anyone could read on GitHub.

Make one with: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

**Session length.** `JOBMATCH_SESSION_HOURS`, default 8, at most 720. Expired rows of a user
are deleted when they sign in again.

## Slowing down guessing, without locking people out

Phase 6A counted failures per email only. That had two problems: one address could try
thousands of different emails, and anyone could block an account on purpose by failing five
times (a *lockout attack*). Phase 6B counts in four places, all in PostgreSQL
([ratelimit.py](../src/jobmatch_ai/ratelimit.py)):

| Counter | Counts | Limit | Stops |
|---|---|---|---|
| `login_ip` | every sign-in attempt from one address | 30 in 15 min | one address trying many emails |
| `login_fail_account_ip` | wrong passwords for one email from one address | 5 in 15 min | guessing one password |
| `login_fail_account` | wrong passwords for one email from all addresses | 20 an hour | guessing from many addresses |
| `login_fail_device` | wrong passwords from one known browser | 5 in 15 min | guessing with a stolen device cookie |

The **device cookie** is the mitigation for lockouts, as described in OWASP's guidance on
blocking brute force: after a successful sign-in the browser gets a second httpOnly cookie,
`jobmatch_device`, a signed token naming the user and a random device id, valid 180 days. A
sign-in from a browser with a device cookie *for that account* is checked against its own
counter (`login_fail_device`) instead of the email-wide one. So an attacker who fails on
purpose from many addresses pauses the account everywhere except in the browsers the owner
already used. A device cookie of another account doesn't help (tested). Sign-out keeps the
device cookie: it says "this browser signed in before", not "signed in now".

A success resets that email's counters. The paused answer is 429 `login_paused` with
`Retry-After`, and says "or from a browser you have signed in with before" when that would
help. Wrong email and wrong password still look the same.

**Which address?** The address is the TCP peer, not an `X-Forwarded-For` header, unless the
peer is listed in `JOBMATCH_TRUSTED_PROXIES`; then the rightmost address in the header that
isn't one of our proxies. Anything to the left of that was written by the client. See
[security.md](security.md#which-address-is-the-client) for why Next.js on its own is not a
trusted proxy and uvicorn must run with `--no-proxy-headers`.

## The admin role

`users.is_admin`, false by default. It is set **only** from the command line, by whoever can
reach the server and its database:

```bash
uv run python -m jobmatch_ai.admin grant someone@example.com   # the account must exist
uv run python -m jobmatch_ai.admin revoke someone@example.com
uv run python -m jobmatch_ai.admin list
```

- No request body accepts `is_admin`: registration refuses unknown fields (422), and a test
  walks every request body in the OpenAPI document to check none has it.
- The role is read from the database on every admin request (`AdminUserId` in deps.py), not
  stored in the token, so revoking works on the next request (tested).
- The web app shows the Admin link only to admins, but that is a convenience: the API decides.

## Ownership

Every `/me` endpoint takes the user id from the session, never from the request. Rows that
belong to someone are looked up with that id (`found.user_id != user_id` → 404, not 403, so
ids of other users' data aren't confirmed). `test_auth.py` reads the list of `/me` endpoints
from the OpenAPI document, so a new endpoint without sign-in fails a test, and signs in two
users to check that neither can read, change or delete the other's data. Feedback follows the
same rule: feedback on an assistant answer is only accepted for an answer in one of your own
conversations.

## Settings

| Variable | Default | Notes |
|---|---|---|
| `JOBMATCH_JWT_SECRET` | random per process | Required in production, ≥ 32 characters |
| `JOBMATCH_SESSION_HOURS` | 8 | 1 to 720 |
| `JOBMATCH_WEB_ORIGINS` | `["http://localhost:3100", "http://127.0.0.1:3100"]` | JSON list. Sites allowed to send changes. Set it to the web app's public address in production |
| `JOBMATCH_TRUSTED_PROXIES` | `[]` | JSON list of proxy addresses whose `X-Forwarded-For` is believed |
| `JOBMATCH_RATE_LIMITS` | `{}` | Overrides, e.g. `{"login_ip": [60, 900]}` (count, seconds) |

In production (`JOBMATCH_ENVIRONMENT=production`) both cookies also get `Secure`: they are only
sent over HTTPS.

## Differences from the original

| | Original | Here |
|---|---|---|
| Hashing | Argon2 | Argon2id (pwdlib), dummy hash for unknown emails |
| Token storage | `sessionStorage`, readable by scripts | HttpOnly, SameSite=Strict cookie |
| Sign-out | client forgets the token; it stays valid | revoked on the server |
| Dev secret | fixed string in the code | random per process; production refuses to start without one |
| Guessing | no limit | per address, per email and address, per email, per device |
| Admin | none | role set only on the command line, checked on every request |
| Search | needs an account | public |

## Pending, and known limits

- **Email verification and password reset are not built.** Both need an email-sending service,
  which means an external account (needs approval). Until then a mistyped email can't be
  corrected by its owner, and a forgotten password means a new account.
- **No account deletion yet** (8A, with the retention rules). Profile, conversations, memories
  and feedback can each be deleted already.
- **No "sign out everywhere"** button, though the table makes it a one-line query.
- **Shared addresses.** Everyone behind one office or mobile-network address shares
  `login_ip` (30 attempts in 15 minutes). Generous on purpose; a CAPTCHA would be the next step.
- **A stolen device cookie** lets its holder skip the email-wide counter for that account, but
  only for 5 guesses per 15 minutes, and it is httpOnly like the session.
- Not reviewed by a security professional. Not production-ready.
