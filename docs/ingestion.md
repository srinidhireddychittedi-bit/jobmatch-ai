# Ingestion: keeping a constantly changing jobs index fresh

Code: [`src/jobmatch_ai/ingest/`](../src/jobmatch_ai/ingest/). Run with:

```bash
uv run python -m jobmatch_ai.ingest seed-skills     # once, and after editing the vocabulary
uv run python -m jobmatch_ai.ingest sync            # every source that is due
uv run python -m jobmatch_ai.ingest sync --source jobicy --no-llm
```

## Sources, and why these three

Each source's API documentation and terms were read again on 2026-12-20,
before the first sync of this project. All three offer a free public JSON API
meant for re-display, and every job keeps its source URL and attribution
(`sources.attribution`, `jobs.url`).

| Source | What it adds | Conditions we follow | Min interval |
|---|---|---|---|
| [Remotive](https://github.com/remotive-com/remote-jobs-api) | Remote jobs worldwide, free-text salaries | Max ~4 fetches/day. Link back to the Remotive URL **and** name Remotive. Don't pass jobs on to other job sites. **Don't collect sign-ups to show a listing.** Listings are delayed by 24 h. | 6 h |
| [Arbeitnow](https://www.arbeitnow.com/blog/job-board-api) | Europe/Germany, on-site and remote, multilingual | "Please do not abuse"; link back; non-commercial (commercial use needs an agreement) | 3 h |
| [Jobicy](https://github.com/Jobicy/remote-jobs-api) | Remote jobs, structured salary and seniority for some postings | Credit Jobicy with a direct link; "Apply" must go to the original URL; at most hourly, away from minute 00. The feed covers **only the last seven days**, and a job that leaves it may still be open. | 1 h |

**Product consequence:** because of Remotive's terms, job search and job
pages must work without signing in (Phase 6). Sign-in is only for personal
features (saved jobs, recommendations, the agent).

## The sync, step by step

`sync_source()` in [`sync.py`](../src/jobmatch_ai/ingest/sync.py):

1. **Respect the interval.** Skip a source synced more recently than its
   `min_sync_interval`, however often the scheduler fires. The run is recorded as `skipped`.
2. **Fetch** with retries ([`http.py`](../src/jobmatch_ai/ingest/http.py)):
   network errors, 429 and 5xx are retried with exponential backoff
   (honouring `Retry-After`); other 4xx errors are not. Each connector reports
   whether it fetched the **complete** listing. It isn't complete if it stopped
   at the page cap, if a malformed posting was skipped, or for Jobicy (ever).
   A response in an unexpected format fails that source only.
3. **Upsert** by `(source_id, external_id)`. `content_hash` (SHA-256 of the
   normalised source record) sorts each posting into new / changed /
   unchanged. Unchanged postings cost nothing. Each posting is written inside
   its own savepoint, so one malformed posting is counted as `failed` and
   skipped without aborting the sync. Job URLs must be `http(s)`, because they
   become links.
4. **Expire missing jobs**, but only when the fetch was complete *and*
   returned at least 50% of the jobs we hold as active for that source. A
   failed or half-empty API response must never look like "every job was
   removed". Jobs are marked `expired`, never deleted.
5. **LLM extraction** for jobs whose `extraction_hash` ≠ `content_hash`
   (newest first, capped per run to bound cost).
6. **Embed** jobs whose embedding is missing or was computed from older
   content (`job_embeddings.content_hash` ≠ `jobs.content_hash`).
7. **Deduplicate** new or changed jobs against other sources.

After all sources: expire jobs past `expires_at` or older than 60 days
(the tested [`expire_stale_jobs.sql`](../src/jobmatch_ai/db/sql/expire_stale_jobs.sql)),
and un-mark duplicates whose original has expired, so they show again.

**Work queues are queries.** Steps 5 and 6 find their work by comparing
hashes in the database, not from memory. Work is committed in small
batches, so if a sync crashes, the next run picks up exactly what's left.
The same comparison is what makes the sync **idempotent**: a second run with
identical data makes no LLM calls and no embedding calls (tested).

## LLM extraction

[`extraction.py`](../src/jobmatch_ai/ingest/extraction.py) and [`llm/structured.py`](../src/jobmatch_ai/llm/structured.py):

- **Schema:** `JobExtraction` (Pydantic): required / nice-to-have skills,
  seniority, remote type, employment type, salary min/max/currency/period.
  Sent to Groq as a strict JSON Schema (`response_format: json_schema`,
  `strict: true`; model `openai/gpt-oss-20b`, the cheapest Groq model with
  strict mode), then **validated again** with Pydantic, which also checks
  rules the schema can't express (e.g. a 3-letter currency code).
- **One retry:** if validation fails, the model sees its own output and
  the validation errors once. If it still fails, the job is kept without
  extraction, counted as `failed`, and retried on the next run.
- **Cache:** keyed by a hash of the exact LLM input plus `PROMPT_VERSION`.
  The same text is never paid for twice, even when the same posting appears
  on another source (tested). Bumping `PROMPT_VERSION` invalidates old results on purpose.
- **Prompt injection:** postings are third-party text. The system prompt
  says the posting is data, and the posting is sent as a JSON string
  value, never mixed into the instructions (tested).
- **Provider outages:** after three calls in a row fail because the provider is
  unavailable (bad key, rate limit, network), extraction stops for that source.
  The rest stay queued. Errors about one posting don't count towards this.
- **Graceful without an LLM:** with no API key (or `--no-llm`) jobs are still
  stored, embedded and searchable. Source fields, title rules and source
  tags still apply.

**Which value wins** ([`enrich.py`](../src/jobmatch_ai/ingest/enrich.py)):
the source's structured fields beat the LLM, and the LLM beats keyword rules.
The final row is a pure function of (source record, extraction), and the
source record is kept in `jobs.source_payload`, so extraction can be
re-run later without re-fetching anything.

**Skills** are mapped to the canonical vocabulary in
[`skills_vocabulary.json`](../src/jobmatch_ai/ingest/skills_vocabulary.json)
by name or alias ("Postgres" → `postgresql`). Unknown mentions are dropped
rather than added. The LLM and source tags produce a lot of noise, and an
uncurated vocabulary would ruin skill reports and matching.

### First live check (2026-12-20)

Five postings, the newest from Arbeitnow, through the real Groq API
([report](../evals/results/llm_extraction_20261220_072743_c8dd92f-dirty.md), repeat with
`uv run python experiments/live_llm_check.py extract`). The expected answers were written
before the run **by an AI assistant and not reviewed by a human**, and five postings show
only that the pipeline works, not how accurate it is.

| | Result |
|---|---|
| Valid structured output | 5 of 5, none needed the validation retry |
| Fields matching the expected answer | 33 of 35 (both misses are seniority) |
| Expected key skills found | 23 of 25 |
| Skills with no basis in the posting | 0 of 57, but 3 (`openai`, `anthropic`, `google`) were listed as required when the posting offers them as a perk |
| Tokens per posting | 1,613 in, 229 out on average |
| Time per call | 0.7 to 0.9 s. The fifth took 7.0 s because it waited out a rate limit (HTTP 429) |
| Saved to the database | 5 of 5, and a second run was answered from the cache |

The report's "skills not in the text" column is only a string comparison. It also lists
translations of German phrases and spellings such as "iso27001", which are correct.

Problems it showed, **not fixed yet**:

- **Skills are lost when linked.** "hashicorp terraform", "aws outposts", "azure stack" and
  "technical product management" match nothing in the vocabulary, so one posting kept 1 of
  5 expected skills.
- **The 6,000-character cut hides facts.** Two of the three English postings state their salary
  after it. In the whole index it may hide the only salary mention in 43 postings. Cutting at 10,000
  would leave 2 and add about 10% more text.
- **"Manager" in a title means `lead`** (a rule from the original project). The model
  correctly gave no seniority for a "Social Media Manager" training advert, and the rule then
  stored `lead`. It decides 132 postings, 51 of which say senior or junior in the title.

### API limits

The response headers report **100 requests a day** and 8,000 tokens a minute for this account
and model. [Groq's documentation](https://console.groq.com/docs/rate-limits) also lists 10
requests a minute and 200,000 tokens a day for the free plan, which the headers don't show.
Search query parsing uses the same quota.

At about 1,840 tokens per posting, that is fewer than 100 postings a day. The sources published
300 to 400 a day that week, so the free plan can't keep up with the feed. `sync`
without `--no-llm` tries up to 200 extractions per source and would use up the day's quota.

## Deduplication

The same company is required. Then either the normalised titles are equal
("Sr. Data Engineer (m/w/d)" = "Senior Data Engineer"), or the embeddings'
cosine similarity is at least 0.95 **and** the titles share at least half their
words. The location must match too, unless both postings are remote. The newer
row points at the older one with `duplicate_of_id`. From Phase 3, search shows
only rows where it is NULL.

**What the first real sync showed.** Only 9 same-company pairs across sources
reached 0.95. Judged by eye from their titles, the 5 with the same title were
real duplicates and the 4 with different titles were not (for example, two
different engineering roles at ElevenLabs): one company's postings share most
of their text. That is why the title condition was added. Nine pairs are far
too few to tune the 0.95 itself.

**Known misses.** Four of those five real duplicates are not marked, because
the sources describe the location differently ("Switzerland" and "EMEA") or
only one is labelled remote. A looser location rule would also merge the same
role in two cities, and hiding a real job is worse than showing one twice.

## Metrics

Every run writes a row to `ingest_runs`: status, fetched, new, updated,
unchanged, expired, duplicates, extracted, extraction cache hits, embedded,
failed, input/output tokens and estimated cost (prices in
[`llm/pricing.py`](../src/jobmatch_ai/llm/pricing.py)). The same numbers are
logged as one JSON line per run. The admin dashboard (Phase 8) reads this table.

## Scheduling

The sync is a plain CLI command run on a schedule (cron locally, the
host's cron-job feature in production), not an in-process scheduler like
APScheduler. A cron'd command has no long-running process to babysit, a
crash affects one run only, and each source's minimum interval is
enforced in code whatever the schedule. Hourly is a sensible schedule, at a minute other than 00 because Jobicy asks for that: every
source then syncs as often as its terms allow, and no more. The command
exits with code 1 if any source failed, so the scheduler can alert.

## First real sync (2026-12-20)

Full numbers: [`evals/results/`](../evals/results/). No LLM key was set, so no
extraction ran.

| Source | Fetched | New | Malformed | Time, including embedding |
|---|---|---|---|---|
| Remotive | 13 | 13 | 0 | 2 s |
| Arbeitnow | 900 (3-page cap) | 900 | 0 | 168 s |
| Jobicy | 300 (3-page cap) | 300 | 0 | 54 s |

Replaying the same recorded responses gave 0 new, 0 updated, 1,213 unchanged
and 0 embedded. A checksum of every job row was the same before and after.

**Correction (2026-12-20).** 171 of the 900 Arbeitnow descriptions (19%) still
contained HTML tags, because part of each posting was escaped twice. The cleaner
now handles this. The stored jobs were cleaned again from their saved source
records and re-embedded, so no new requests were made.

### Data quality limits

- **It's a recent sample, not the job market.** Arbeitnow and Jobicy stop at
  the page cap, which covered about 3 days and 2 days of postings. Remotive
  returned only 13 jobs.
- **Salary:** 166 of 1,213 jobs (14%), all from Jobicy. Amounts are in several
  currencies (PHP, KRW, CZK, ...) and aren't converted. Yearly figures for hourly
  jobs assume 40 hours for 52 weeks.
- **Skills:** only 46 jobs (4%) have one, because without an LLM they come only
  from source tags.
- **Remote type:** known for 369 jobs (30%). Arbeitnow's `remote: false` doesn't
  distinguish on-site from hybrid, so it is stored as unknown.
- **Seniority:** known for 728 jobs (60%). Jobicy's "Director" and our title
  rule both map managers to `lead`, which mixes different kinds of role.
- **Language:** a rough word count finds at least 208 German postings (23% of
  Arbeitnow), and there are French ones too. The embedding model is
  English-only, so expect weaker matches for them.
- **Truncation:** 96% of descriptions are longer than the 2,000 characters we
  embed, so later sections never affect similarity.

## Tests (no network, no real LLM)

- Connectors: fixtures with the real response structure (recorded by
  the original project on 2026-12-05) but made-up content, served by `httpx.MockTransport`.
- The sync: real Postgres, with fake sources, a scripted fake LLM and a
  deterministic fake embedder ([`tests/fakes.py`](../tests/fakes.py)).
  Covers idempotency, change detection, all expiry rules and guards,
  fetch failures, bad postings, extraction failure and retry, the cache,
  the cost cap, the minimum interval, and deduplication.
