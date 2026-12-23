# Privacy: what is stored, what is shared, export and deletion

Phase 8A. This describes what the code does; it is not legal advice and has not been reviewed
by a lawyer or a data-protection officer. The project has **no real users**: every account in
tests, the smoke test and the restore rehearsal is fictional (`@example.com`/`@example.org`).

Code: [privacy.py](../src/jobmatch_ai/privacy.py), [api/account.py](../src/jobmatch_ai/api/account.py),
[maintenance.py](../src/jobmatch_ai/maintenance.py), the settings page
([web/app/settings/page.tsx](../web/app/settings/page.tsx)).
Tests: [test_privacy.py](../tests/test_privacy.py) (16), the browser test "a user can download
their data and delete their account" ([web/e2e/account.spec.ts](../web/e2e/account.spec.ts)),
and the Compose smoke test.

## What is stored about a user

| Data | Table | Why | Kept |
|---|---|---|---|
| Email, password hash, admin flag | `users` | sign-in | until the account is deleted |
| Sign-in sessions (start, expiry, end; no IP address) | `auth_sessions` | sign-out everywhere, revocation | ended sessions 30 days |
| Reviewed profile and preferences | `user_profiles`, `user_skills`, `profile_embeddings` | recommendations | until deleted by the user |
| Saves, dismissals, views, apply clicks | `interactions` | saved jobs, personalisation | until undone or the account goes |
| Jobs shown in recommendations | `recommendation_impressions` | click-through and save rate | 180 days |
| Assistant conversations and messages | `agent_sessions`, `agent_messages` | the conversation itself | 180 days after the last message |
| Remembered sentences | `agent_memories` | the assistant's memory | until deleted by the user |
| Ratings and comments | `feedback` | quality | until the account goes |
| Search queries | `query_log` | evaluation, debugging | 90 days |
| Wrong-password and rate-limit counters | `rate_limit_counters` (keys are SHA-256 hashes, never an email or IP) | slowing down guessing | 1 day |

**Not stored:** the résumé file (read in memory and discarded), IP addresses (only hashed
counter keys), anything in the metrics tables that identifies a person (route templates,
counts, durations; no user id, no query text).

## What is sent to the AI provider

The LLM provider is Groq (`openai/gpt-oss-20b`) when `JOBMATCH_LLM_PROVIDER=groq`; the
production Compose file defaults to `none`, and then **nothing** leaves the server. Every call
is listed by purpose on the admin page (`llm_by_purpose`), counted by `MeteredClient`.

| Purpose | Sent | When | Without the LLM |
|---|---|---|---|
| `query_parsing` | The search text (≤ 500 characters) | every search, signed in or not, while the LLM is configured | filters read by rules only |
| `resume` | Résumé **text** after redaction: emails, links, phone numbers, labelled personal lines (name, address, birth date, nationality…), street addresses, five-digit postcodes and a likely name line removed | only after the user ticks the consent box; default is rules on our server, nothing sent | rule-based reader |
| `agent` | The user's message, the last 12 messages of the conversation (or their summary), the profile summary and stated preferences, up to 8 remembered sentences, and this turn's tool results (job data) | each assistant message; the page says so above the message box | the assistant says it is unavailable |
| `extraction` | Public job postings (title, company, description) | the manual `extract` command only; never on the schedule | no LLM fields; rules and embeddings only |

The redaction is a set of rules, not anonymisation: a name in an unusual form, or a postcode in
another format, can remain ([security.md](security.md#privacy-and-the-ai-provider)). Groq's own
retention of API data is governed by its terms, which must be re-read before any public
deployment (roadmap 8B). Embeddings are computed **locally** (FastEmbed); no text is sent to an
embedding service.

## Export

`GET /me/export` (Settings → "Download my data") returns one JSON file with every row that
belongs to the account, table by table: profile and skills, interactions, impressions,
conversations with their messages, memories, feedback, searches, and sign-in sessions (times
only). It is a download (`Content-Disposition: attachment`), limited to 10 per hour.

Left out, and listed in the file's `omitted` field: the password hash, session ids, and the
384-number embedding vectors (the text they were computed from is included).

Tested: the export covers every table with a `user_id` column (the test lists them from the
models, so a new table that isn't added to the export fails it), contains no other user's rows,
and no password hash or session id.

## Account deletion

`POST /me/account/delete` with `{"password": "...", "confirmation": "DELETE"}`. The settings page
asks for both and keeps the button disabled until `DELETE` is typed.

- **Authentication:** a valid session **and** the current password (a stolen session alone
  can't delete the account). Wrong password: 403 `wrong_password`, limited to 5 attempts per
  hour per user, so it can't be used to guess the password.
- **CSRF:** like every change, refused with 403 `cross_site` if sent from another origin.
- **What is deleted:** the `users` row; foreign keys with `ON DELETE CASCADE` delete the profile,
  skills, embeddings, interactions, impressions, conversations and messages, memories,
  feedback and sign-in sessions in the same transaction. Searches would otherwise be kept
  anonymously (`SET NULL`), but a search text can be personal, so they are deleted first. The
  wrong-password counter for the email is deleted too.
- **Sessions:** because the session rows are deleted, every token of the account stops working
  at once, on every device (smoke test: the old cookie gets 401 right after deletion). The
  response also clears the cookies in the current browser.

Tested (`test_privacy.py`): after deletion, no row in any table that references `users`
mentions the user's id, and no text or JSON column in the whole database contains the user's
email or a planted secret sentence; another user's data is untouched; a second session of the
same user is rejected.

**Not deleted:** copies of the database in **backups** remain until those backups are rotated
out (`BACKUP_KEEP_DAYS`, default 14). A restore from an older backup brings deleted accounts
back; the restore procedure says to re-apply deletions made since the backup
([backup-restore.md](backup-restore.md)). This is a known gap: deletions aren't logged
separately, so re-applying them after a restore is manual.

## Retention

Periods are settings (see [operations.md](operations.md#retention)); the worker applies them
after each scheduled sync, and `cleanup --dry-run` shows what would go.

| Data | Default | Reasoning |
|---|---|---|
| Searches | 90 days | enough to debug and evaluate recent behaviour; free text can be personal |
| Conversations | 180 days after the last message | users return to job searches over months |
| Recommendation impressions | 180 days | needed for click-through over a season |
| Request and LLM metrics | 90 days | contain no personal data; trends beyond 3 months aren't needed yet |
| Sync runs | 365 days | no personal data; source reliability over a year |
| Ended sessions | 30 days | revocation and expiry history for a recent incident |

These periods are choices for a demo, not values derived from a legal requirement.

## Isolation between users

Every query for user data filters by the signed-in user; someone else's row answers 404, never
403, so ids can't be probed (tests in `test_auth.py`, `test_agent.py`, `test_profile_api.py`,
`test_privacy.py`). Export and deletion take no user id at all: they act only on the session's
user, so there is no parameter to tamper with.
