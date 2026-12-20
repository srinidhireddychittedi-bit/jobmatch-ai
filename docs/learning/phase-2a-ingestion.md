# Phase 2A: collecting jobs

The full design is in [ingestion.md](../ingestion.md). This guide covers the ideas behind it.

## The ideas

| Idea | Meaning | Where |
|---|---|---|
| API | A URL that answers programs instead of people | Each connector's `api_url` |
| HTTP GET | "Give me this." Status 2xx means success, 4xx your mistake, 5xx theirs | `get_json()` |
| JSON | Text made of objects, lists, strings and numbers | `response.json()` gives dicts and lists |
| Pagination | A long list served in parts | Page numbers (Arbeitnow), cursor (Jobicy) |
| Rate limit | How often you may ask. Status 429 means "slow down" | `min_sync_interval` |
| Retry with backoff | Try again after 1 s, 2 s, 4 s, so a struggling server can recover | `get_json()` |
| ETL | Extract, transform, load | `fetch()`, `parse()` + `enrich.py`, `sync.py` |
| Normalisation | One form for many spellings | "ACME, Inc." → `acme` |
| Idempotency | Running twice leaves the same result as running once | `content_hash`, unique key |

A **page number** can skip or repeat jobs if new ones arrive while you read. A
**cursor** is a bookmark from the server, so the position stays fixed. The sync
drops repeats either way.

**Retry only what can improve.** A 503 or a timeout may pass. A 404 won't, and
repeating a 403 is asking again after being told no.

## Three sources, one shape

Each connector turns its source's record into the same `RawJob`:

| `RawJob` field | Remotive | Arbeitnow | Jobicy |
|---|---|---|---|
| `external_id` | `id` | `slug` | `id` |
| `title` | `title` | `title` | `jobTitle` |
| `posted_at` | ISO text without a time zone, read as UTC | Unix seconds | ISO text with a time zone |
| `remote_type` | always `remote` | `remote` if true, else unknown | always `remote` |
| `employment_type` | `job_type` | keywords in `job_types` | `jobType` |
| `seniority` | not given | some `job_types` values | `jobLevel` |
| Salary | free text | not given | numbers, made yearly |
| `expires_at` | not given | not given | `expiryDate` |
| Pagination | none, one response | page number | cursor |
| Listing complete? | yes | only if the last page is reached | never |

Unknown stays `None`. A wrong guess is worse than a gap, because nobody can tell
it was a guess.

## How one posting moves through the sync

1. `fetch()` downloads it and `parse()` makes a `RawJob`.
2. The sync hashes all its fields with SHA-256.
3. Same id and same hash: nothing to do. Same id, new hash: update. New id: insert.
4. If the source's listing was complete and the job is missing from it, it is
   marked `expired`. It is never deleted, because saved jobs point to it.
5. It is compared with other sources' postings from the same company.

**Why "complete" matters.** "The job isn't in the response" can mean it was
removed, or that we only read three pages. Only a complete listing supports
the first conclusion.

## Try it

```bash
uv run python -m jobmatch_ai.ingest seed-skills
uv run python -m jobmatch_ai.ingest sync --no-llm
```

Run the second command again straight away: each source reports `skipped`. Please
don't use `--force` against the live APIs, since it bypasses the limits their terms set.

Inspect what happened:

```sql
SELECT s.name, r.status, r.fetched, r.new, r.unchanged, r.failed
FROM ingest_runs AS r
JOIN sources AS s ON s.id = r.source_id
ORDER BY r.id DESC
LIMIT 6;
```

## Interview questions

1. How does the sync avoid duplicate rows if it runs twice at once or crashes halfway?
2. Why are a 429 and a 404 handled differently?
3. How could a half-broken API response wipe out your index, and what prevents it?
4. Why store `content_hash` instead of comparing every column?
5. What did real data reveal about the duplicate rule that the tests had not?
