# Sign-in and access control

Phase 6A. Code: [accounts.py](../src/jobmatch_ai/accounts.py) (passwords, sessions, slowing
down guessing), [api/auth.py](../src/jobmatch_ai/api/auth.py) (the endpoints),
[api/deps.py](../src/jobmatch_ai/api/deps.py) (who is asking), and
[api/middleware.py](../src/jobmatch_ai/api/middleware.py) (cross-site requests). Tests:
[tests/test_auth.py](../tests/test_auth.py).

## What a user can do

| Endpoint | Account needed | What it does |
|---|---|---|
| `POST /auth/register` | no | Creates an account and signs in (201). 409 if the email is taken |
| `POST /auth/login` | no | Signs in (200). 401 for a wrong email or password, 429 after 5 failures |
| `POST /auth/logout` | no | Ends the session on the server and clears the cookie (204) |
| `GET /auth/me` | yes | Who is signed in, and until when |
| `POST /search`, `GET /jobs/{id}`, `/health`, `/ready` | no | Public. Remotive's terms don't allow an account to be required to see a listing |
| everything under `/me/...` | yes | The user's own profile, recommendations, saved jobs, conversations, memories and preferences |

The answer to register and login is `{id, email, session_expires_at}`. The token itself is
only ever in the `Set-Cookie` header.

## Design

```text
browser ──POST /auth/login {email, password}──▶ API
                                               1. too many recent failures for this email? → 429
                                               2. Argon2 check (also run for unknown emails)
                                               3. new row in auth_sessions (id = random sid)
                                               4. JWT {sub: user id, sid, iat, exp}, signed HS256
browser ◀── Set-Cookie: jobmatch_session=<JWT>; HttpOnly; SameSite=Strict; Path=/; Max-Age; (Secure)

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

**Cross-site requests (CSRF).** A cookie is sent automatically, so another site could try to
make the browser post to us. Two locks:

1. `SameSite=Strict`: the browser doesn't send the cookie with requests started by another site.
2. Every `POST`, `PUT` and `DELETE` whose `Origin` header names another site gets 403. The
   allowed sites are the API's own origin and `JOBMATCH_WEB_ORIGINS`. Requests without
   `Origin` (curl, scripts) are allowed: they don't carry a visitor's cookie.

**The secret.** `JOBMATCH_JWT_SECRET`, at least 32 characters. In production the settings
refuse to load without it, so the app doesn't start. Locally, a missing secret means a random
one per process: restarting the API signs everyone out, which is fine for development and much
safer than the original's fixed default secret, which anyone could read on GitHub.

Make one with: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

**Session length.** `JOBMATCH_SESSION_HOURS`, default 8, at most 720. Expired rows of a user
are deleted when they sign in again.

**Slowing down guessing.** Each failed sign-in stores `sha256(lowercased email)` and a time in
`login_failures` (not the email itself). Five failures within 15 minutes give 429 with a
`Retry-After` header, for that email only. A success clears them. Rows older than a day are
deleted.

**Ownership.** Every `/me` endpoint takes the user id from the session, never from the request.
Rows that belong to someone are looked up with that id (`found.user_id != user_id` → 404, not
403, so ids of other users' data aren't confirmed). `test_auth.py` reads the list of `/me`
endpoints from the OpenAPI document, so a new endpoint without sign-in fails a test, and
signs in two users to check that neither can read, change or delete the other's data.

## Settings

| Variable | Default | Notes |
|---|---|---|
| `JOBMATCH_JWT_SECRET` | random per process | Required in production, ≥ 32 characters |
| `JOBMATCH_SESSION_HOURS` | 8 | 1 to 720 |
| `JOBMATCH_WEB_ORIGINS` | `["http://localhost:3000"]` | JSON list. Sites allowed to send changes. Set it to the web app's public address in production |

In production (`JOBMATCH_ENVIRONMENT=production`) the cookie also gets `Secure`: it is only
sent over HTTPS.

## Differences from the original

| | Original | Here |
|---|---|---|
| Hashing | Argon2 | Argon2id (pwdlib), dummy hash for unknown emails |
| Token storage | `sessionStorage`, readable by scripts | HttpOnly, SameSite=Strict cookie |
| Sign-out | client forgets the token; it stays valid | revoked on the server |
| Dev secret | fixed string in the code | random per process; production refuses to start without one |
| Guessing | no limit | 5 failures per email in 15 minutes |
| Search | needs an account | public |

## Known limits

- **No limit per IP address.** One address can try many emails, five each. A limit per address
  needs to know the real client address behind a proxy: 8A.
- **Locking by email can be abused**: anyone can block an account's sign-in for 15 minutes by
  failing on purpose. That is the usual trade-off; a CAPTCHA or per-IP limit would soften it.
- **No email check, password reset or account deletion.** Email needs an external service
  (6B, needs approval). Deleting an account needs deciding what happens to its data (8A, privacy).
- **No "sign out everywhere"** button, though the table makes it a one-line query.
- **One process.** Failures and sessions are in PostgreSQL, so several API processes would
  share them, but this hasn't been tested.
- Not reviewed by a security professional. Not production-ready.
