# Phase 6B: feedback, admin, limits and hardening

The exact rules are in [security.md](../security.md), [auth.md](../auth.md),
[web.md](../web.md) and [schema.md](../schema.md). This guide explains the ideas from the
beginning, using this project's code as the example.

## What changed, in one picture

```text
browser ──▶ Next.js :3100 ── proxy.ts: Content-Security-Policy with a fresh nonce per page
                 │
                 └─ /api/* ──▶ FastAPI :8000
                                 1. middleware: request id, security headers, same-origin check
                                 2. body size limit (64 KB, larger for uploads)  → 413
                                 3. Pydantic validation                           → 422
                                 4. who is asking: session cookie                 → 401
                                    admin? (read from the database)               → 403
                                 5. rate limit: counter in PostgreSQL             → 429 + Retry-After
                                 6. the actual work (search, LLM, database writes)
                                 every error: {"detail": "...", "code": "..."}
```

The order matters: the cheap checks come first, so a bad or abusive request is turned away
before it costs anything.

## Authentication vs authorization, again

- **Authentication**: *who are you?* The session cookie says "user 42".
- **Authorization**: *are you allowed to do this?* User 42 may read their own feedback, not
  user 43's, and may see `/admin/stats` only if `users.is_admin` is true.

A common mistake is to put the role into the token ("admin: true" in the JWT). Then taking the
role away does nothing until the token expires. Here the role is read from the database on
every admin request ([deps.py](../../src/jobmatch_ai/api/deps.py), `get_admin_user_id`). Another
common mistake is letting the role be set through the API, for example by sending
`"is_admin": true` when registering. Here every input model refuses unknown fields, and the
only way to grant the role is a command run on the server:
`uv run python -m jobmatch_ai.admin grant someone@example.com`.

## HTTP status codes

A status code is the first thing a client reads. Getting it right lets the web app react
correctly without parsing sentences.

| Code | Meaning | Example here |
|---|---|---|
| 200 / 201 / 204 | OK / created / OK with no body | feedback stored; account created; feedback deleted |
| 401 | not authenticated | no cookie, or the session ended |
| 403 | authenticated, but not allowed | not an admin; a change sent by another website |
| 404 | not found (or not yours) | someone else's conversation answers 404, so ids can't be probed |
| 409 | conflicts with the current state | the conversation is still answering |
| 413 | too large | a 70 KB JSON body |
| 422 | well-formed but invalid | a rating of 5; a comment of 501 characters |
| 429 | too many requests | the 6th wrong password in 15 minutes |
| 500 | our bug | the answer has a `request_id`, the log has the details |
| 503 | temporarily unavailable | two résumés are already being read |

On top of the code, every error has a `code` string (`session_expired`, `too_many_turns`, ...),
because one status can have several causes. The web app shows `detail` and decides by `code`.

## Input validation

**Validation** means refusing input that doesn't fit before using it. Pydantic models do most
of it: `Field(max_length=500)`, `Literal[-1, 1]`, `extra="forbid"`. Two lessons from this phase:

1. **Validate in the database too** when it is cheap. The feedback comment is limited to 500
   characters by the API *and* by a `CHECK` constraint, so a future script that writes directly
   can't break the rule.
2. **Never echo the bad value back.** The 422 answer says *which* field and *why*, not *what*
   was sent: the field might be a password. Tests check this.

Tests also check the *order*: an assistant message one character too long is refused with no
message row, no rate-limit count and no LLM call.

## Resource exhaustion

Some requests are cheap to send and expensive to answer. **Resource exhaustion** is when a
client, by accident or on purpose, uses up memory, CPU, time, money (LLM tokens) or worker
threads, so the service fails for everyone. Defences in this phase:

| Resource | Defence |
|---|---|
| Memory for request bodies | 64 KB limit, refused while the body arrives (even without a Content-Length) |
| Parser CPU and memory (PDF/DOCX) | page, part and size limits; zip-bomb check; a separate process killed after 10 s |
| API worker threads | at most 2 résumés read at once per process; at most 2 assistant answers per user at once |
| LLM tokens and money | per-user message limits (20 per 10 minutes, 200 a day); 6 tool calls and 60 s per turn |
| Database rows | rate-limit windows are deleted after a day; pagination limits on every list |

The résumé time limit is worth understanding. A thread can't be stopped from outside in Python,
so a parser stuck on a hostile file would hold the thread forever. A *process* can be killed.
`read_resume_bounded` starts a fresh process (`spawn`), waits at most
`JOBMATCH_RESUME_PARSE_SECONDS`, and terminates it.

## Rate limiting

A **rate limit** answers "how many times may *this client* do *this* in *this much time*?".
Three design questions:

1. **Who is "this client"?** For sign-in and public search: the IP address. For everything
   else: the signed-in user, which is fairer (many users can share one address) and harder to
   dodge. For guessing passwords: the email and the address together.
2. **Where are counts kept?** In a Python dictionary, counts would be lost on restart, not
   shared between processes, and could grow without bound. Here they are rows in PostgreSQL:
   one `INSERT ... ON CONFLICT DO UPDATE SET count = count + 1 RETURNING count` per request,
   shared by all processes, cleaned up after a day.
3. **Which algorithm?** A *fixed window* (count per whole minute) is the simplest. Its weakness:
   at the edge of two windows a client can send up to twice the limit. A *sliding window* or a
   *token bucket* smooths that out at the cost of more code. For slowing down abuse, fixed
   windows are good enough.

The answer to an exceeded limit is **429** with **`Retry-After`**: the number of seconds until
the window ends, which the page turns into "try again in 40 seconds".

### The trap: which IP address?

Behind a proxy, every request comes from the proxy's address. Proxies add an
`X-Forwarded-For` header with the real client, but **anyone can send that header**. If the API
believed it, an attacker could pick a new fake address for every guess. Two findings:

- Next.js forwards whatever `X-Forwarded-For` the browser sent.
- uvicorn, by default, believes `X-Forwarded-For` from 127.0.0.1, which is where Next.js runs.

So the API trusts the header only from addresses listed in `JOBMATCH_TRUSTED_PROXIES`, takes
the rightmost entry that isn't one of our proxies (each proxy appends; the left part is the
client's own writing), and uvicorn runs with `--no-proxy-headers`.

### The trap: limits as a weapon

If five wrong passwords block an account, anyone can block anyone by typing five wrong
passwords. This is a **lockout attack**. The mitigation used here is OWASP's *device cookie*:
a browser that signed in successfully before gets a signed, httpOnly cookie, and its attempts
are counted separately. The attacker can pause the account everywhere *except* in the owner's
browsers. A browser test runs this: five wrong passwords from a fresh browser, then the right
password from the owner's browser works.

## Browser security headers

Headers are instructions for the browser. The important one is the **Content Security Policy
(CSP)**: a list of where scripts, styles, images and connections may come from.

The danger it addresses is **XSS** (cross-site scripting): text from a job posting or a résumé
that contains `<script>` and somehow ends up as HTML. React already escapes text, so this
should not happen; CSP is the second lock if it ever does. With
`script-src 'self' 'nonce-abc123' 'strict-dynamic'`, a script only runs if it carries this page
view's random nonce. Next.js adds the nonce to its own scripts; an injected script can't know
it, because it changes every time.

Two consequences: every page must be rendered per request (a cached page would reuse its
nonce), and inline `style="..."` attributes had to become CSS classes, because the strict
policy doesn't allow inline styles either. In `next dev` the policy is looser, because the
development tools need `eval` and inline styles. The others (`X-Frame-Options`,
`nosniff`, `Referrer-Policy`, `Cross-Origin-Opener-Policy`, HSTS over https) are described in
[security.md](../security.md#browser-security-headers).

## Feedback collection: explicit vs implicit

Machine-learning systems learn from feedback. There are two kinds:

- **Implicit**: what people *did*. Shown a job (impression), opened it, saved it, dismissed it.
  Plentiful, but ambiguous: a save might mean "apply later" or "send to a friend", and a job at
  the top of the list is clicked more simply because it is at the top (*position bias*).
- **Explicit**: what people *said*. "Is this job relevant to you? 👍/👎", maybe with a reason.
  Clear, but rare: most people never click it.

This project keeps them in separate tables (`interactions` and `recommendation_impressions`
vs `feedback`) and never converts one into the other. A thumbs up does not save the job, and a
save is not counted as "relevant" (both tested). Neither is treated as "this person applied"
or "was hired": the app never learns that, and the admin page says so ("not recorded").

Design decisions in [api/feedback.py](../../src/jobmatch_ai/api/feedback.py):

- **One row per user and target**, enforced by a unique index. Sending again updates it and
  sets `updated_at`. Without this, double clicks would count twice.
- **Reasons from a fixed list**, plus an optional short comment. A fixed list can be counted;
  free text can't, and may contain personal details.
- **`impression_id`**: the last time that job was shown to that user. It records the position
  and ranking at the moment of judgement, which an evaluation of the ranking, or a future
  learning-to-rank model, needs.
- **Ownership**: feedback on an assistant answer is accepted only for a final answer in one of
  your own conversations; anything else is 404.

## Impressions and engagement metrics

An **impression** is "this item was shown to this user". Without impressions you can count
saves but not *rates*: 10 saves out of 20 showings is very different from 10 out of 10,000.

| Metric | Numerator | Denominator |
|---|---|---|
| Save rate | jobs saved | jobs shown (impressions) |
| Relevance rate | 👍 on jobs | 👍 + 👎 on jobs |
| Embedding coverage | active jobs with a vector | active jobs |
| Failed syncs | runs with status `failed` | all runs |

The admin page shows each metric with its definition and denominator. Two rules from this
phase: **a metric without a denominator is easy to misread**, and **"not measured" is not
zero**. "Visitors without an account" is shown as `not recorded`, not as 0, because the app
keeps no record of anonymous visits. "Active users" is labelled as a lower bound, because
reading pages leaves no trace.

## Privacy and data minimisation

**Data minimisation**: collect, keep and send only what a feature needs. Applied here:

- The résumé file is never stored. Its text goes to the AI provider only with a ticked consent
  box, and before that, rules remove emails, phone numbers, links, labelled personal lines,
  street addresses, postcodes and a name-like line at the top. The page lists what was removed.
- The redaction is **rules, not anonymisation**. "Mira Testperson" at the top is removed, but a
  name in a sentence or an unusual address format can remain, and the consent text says so.
- Rate-limit rows store a hash of the address or email, not the value.
- Admin statistics are counts only (tested by planting private text and checking it doesn't
  appear).
- Feedback asks for no personal details and keeps comments short.

## Integration testing

A **unit test** checks one function alone (`safeNextPath("//evil.example")` returns the
default). An **integration test** checks pieces working together: here, a real FastAPI app on
a real PostgreSQL database, called over HTTP with real cookies, with only the LLM and the
embedder replaced by fakes. A **browser test** (end-to-end) adds the real web app in a real
Chrome.

Each kind catches different bugs. During this phase the integration tests caught that the
64 KB limit answered in plain text instead of JSON (the limit runs before the error handlers),
and the browser tests caught a race in a test where the page signed out before the test
expected it to.

## Limits of security testing

Tests show that the protections we *thought of* behave as intended. They can't show that
there is nothing we didn't think of. Real assurance comes from code review by someone else,
dependency scanning, fuzzing, penetration testing and running the system under real load. None
of those happened. The honest summary is: "these specific protections exist and are tested",
not "the application is secure".

## Try it

```bash
# Backend tests, including the new ones
uv run pytest tests/test_feedback.py tests/test_admin.py tests/test_api_reliability.py

# Watch a rate limit: the 31st search in a minute from one address
for i in $(seq 31); do curl -s -o /dev/null -w "%{http_code} " localhost:8000/search \
  -H 'content-type: application/json' -d '{"query": "python"}'; done; echo

# The admin role
uv run python -m jobmatch_ai.admin grant you@example.com   # an account you registered
```

Then open <http://localhost:3100/admin>, and in the browser's developer tools look at the
response headers of any page for `Content-Security-Policy`.

## Interview questions

**1. How does your API decide whether someone is an admin, and why not put it in the JWT?**
`users.is_admin`, read from the database on every admin request by a FastAPI dependency. In a
JWT the role would stay valid until the token expires, so revoking it wouldn't work at once. A
test revokes the role and checks the very next request gets 403.

**2. How can a user become an admin?**
Only through `python -m jobmatch_ai.admin grant`, run on the server. No request body contains
`is_admin`: input models refuse unknown fields, and a test walks every request body in the
OpenAPI document to check.

**3. What's the difference between 401 and 403?**
401: we don't know who you are (no session, or it ended). 403: we know, and you may not do
this (not an admin, or a change sent from another site). I also return 404 instead of 403 for
another user's data, so ids can't be probed.

**4. How did you implement rate limiting, and why in PostgreSQL?**
Fixed-window counters, one upsert per request returning the new count; over the limit gives
429 with Retry-After. PostgreSQL because counts must survive restarts and be shared by several
API processes, and because it was already there. Old windows are deleted, so nothing grows
without bound. Redis would be the next step if the write per request became a bottleneck.

**5. What is the weakness of a fixed window?**
At the boundary of two windows a client can send nearly twice the limit in a short time. A
sliding window or token bucket fixes that. For slowing down abuse it is acceptable.

**6. Why don't you trust X-Forwarded-For?**
Any client can send it. I found that Next.js passes on the browser's value and that uvicorn
trusts it from 127.0.0.1 by default. So the API uses the connection's address, believes the
header only from configured proxies, takes the rightmost untrusted entry, and uvicorn runs with
`--no-proxy-headers`. A test sends a new fake header with every attempt and still gets 429.

**7. What is an account lockout attack, and how did you mitigate it?**
If failures lock an account, an attacker can lock anyone out on purpose. I count failures per
email and address, per email, per address and per device. A browser that signed in before has
a signed device cookie and is checked against its own counter, so the owner can still sign in
there while the account is paused elsewhere. That follows OWASP's device-cookie guidance.

**8. How do you stop a hostile résumé from taking down the server?**
Type by content, limits on size, pages, zip parts and compression ratio, and parsing in a
separate process that is killed after 10 seconds, with at most two at once. A thread can't be
stopped from outside in Python; a process can.

**9. Why does every error have a `code` as well as a message?**
Messages are for people and may be reworded; codes are a contract for programs. One status can
mean different things: 401 `session_expired` makes the web app sign out and explain, 429
`login_paused` adds advice about known browsers.

**10. What do you do so errors don't leak internals?**
An unexpected exception becomes a 500 with a generic sentence and a request id; the details
go to the log under that id. Validation errors name the field but never echo the value. A test
raises an error containing a fake password and a file path and checks neither appears.

**11. What is a Content Security Policy and how does yours work with Next.js?**
A header that tells the browser where scripts and other resources may come from. Mine allows
only scripts carrying a random per-request nonce, which Next.js adds to its own scripts. That
requires rendering each page per request and removing inline style attributes. A browser test
checks the header, that the nonce changes and that no page reports a violation.

**12. What is the difference between explicit and implicit feedback?**
Explicit is what users say (thumbs up, a reason); implicit is what they do (saw, saved,
dismissed). Implicit is plentiful but ambiguous and position-biased; explicit is clear but
rare. I store them separately and never convert one into the other.

**13. Why does each feedback row point to an impression?**
To know where the job was in the list, and which ranking produced it, when it was judged.
Evaluating the ranking or training learning-to-rank needs that, and position bias can only be
corrected if the position is known.

**14. How do you prevent duplicate feedback?**
A unique partial index on (user, job) and (user, message), and an `INSERT ... ON CONFLICT DO
UPDATE`. Two clicks at once can't make two rows, because the database decides, not the code.

**15. Why does your admin page show "not recorded" instead of 0?**
Because zero is a measurement. The app doesn't record anonymous visits or whether anyone was
hired; showing 0 would claim we measured it. Every metric also states its denominator.

**16. What exactly reaches the LLM provider when a user uploads a résumé?**
Nothing, unless they tick the consent box. Then the text, with emails, phone numbers, links,
labelled personal lines, street addresses, postcodes and a name-like top line removed by
rules. Never the file. The page lists what was removed and says that rules can miss things.

**17. How do you know validation happens before expensive work?**
Tests: an oversized assistant message creates no message row, no rate-limit count and no LLM
call; invalid feedback stores nothing; a 70 KB body gets 413 before parsing.

**18. What can't your tests tell you?**
Whether there are weaknesses I didn't think of, how the limits behave under real load with
several processes, and whether a real slow PDF is stopped (I test the timeout with a limit too
short to start the process). It hasn't been reviewed or penetration-tested.
