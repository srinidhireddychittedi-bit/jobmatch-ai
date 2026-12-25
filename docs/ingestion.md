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
  seniority, remote type, employment type, salary min/max/currency/period, and quotes as evidence.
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
  Remotive's skill tags still apply.

**Which value wins** ([`enrich.py`](../src/jobmatch_ai/ingest/enrich.py)), highest first:

1. The source's own structured fields.
2. For seniority, a level named in the title.
3. What the LLM extracted, if the posting supports it (see below).
4. Otherwise the value stays unknown.

The final row is a pure function of (source record, extraction), and the source record is kept in
`jobs.source_payload`. So after a rule changes, `python -m jobmatch_ai.ingest rebuild`
recalculates every job without fetching anything or calling the LLM.

### No value without evidence

The original project's own test found that the model often filled in facts the posting didn't
state: remote type in 10 of 13 such postings. A stricter prompt helps but can't guarantee
anything, so the code checks every answer ([`grounding.py`](../src/jobmatch_ai/grounding.py)):

- The model must **quote** the words that state the seniority, remote type, employment type and
  salary. The quote must be in the posting, and it must contain a word for that value, such as
  "hybrid" or "3 days per week" for `hybrid`. The word lists cover English, German, French and Dutch.
- Salary amounts must be in the quote, and so must the pay period. The currency can also
  stand elsewhere in the posting if the quote has none.
- A skill must be in the posting by name or by a known alias. The employer's name is never a skill.
- A quote that names several levels ("Mid- oder Senior-Level") gives no seniority.

Anything else is dropped and logged. The cache keeps the model's original answer, so these rules can
be improved without paying again.

**Seniority.** "Manager" says what someone does, not how senior they are, so it is no longer
read as `lead`. A lead, staff engineer, head, director or engineering manager still counts as `lead`.
A title that names two levels ("(Senior) Consultant") stays unknown. Jobicy's own
levels "Manager" and "Director" are ignored: 48 of 96 "Director" postings had no leadership word
in the title. After this change, `lead` fell from 338 jobs to 140 and unknown rose from 484 to 615.

**Skills** are mapped to the canonical vocabulary in
[`skills_vocabulary.json`](../src/jobmatch_ai/ingest/skills_vocabulary.json)
by name or alias ("Postgres" → `postgresql`). A few fixed rewrites handle vendor names
("HashiCorp Terraform"), products of a cloud platform ("AWS Outposts" → `aws`), endings ("Python
programming") and lists ("JavaScript (Node.js)"). There is no fuzzy matching: "java" is too close to
"javascript", and a wrong skill is worse than a missing one. Unknown mentions are dropped, because an
uncurated vocabulary would ruin skill reports and matching.

### How much of the posting the model sees

The first 10,000 characters. Comparison on all 1,213 postings, without an LLM
([report](../evals/results/description_limits_20261220_083023_d849825-dirty.md), repeat with
`uv run python experiments/description_limits.py`):

| What the model sees | Postings with every salary mention kept | Skill mentions kept | Mean length |
|---|---|---|---|
| First 6,000 (before) | 255 of 321 | 96.7% | 4,557 |
| **First 10,000 (chosen)** | 318 of 321 | 99.7% | 5,037 |
| First 8,000 and last 2,000 | 316 of 321 | 99.9% | 5,037 |
| First 3,000 and last 3,000 | 290 of 321 | 89.6% | 4,557 |
| Most relevant paragraphs, 6,000 in total | 295 of 321 | 100% | 4,544 |

A longer limit costs about 11% more text on average and needs no extra logic. Choosing paragraphs
needs rules about what is relevant, and its row is flattered, because it chooses with the same
patterns that the table counts.

### Pilot on 40 postings (2026-12-20)

[Final report](../evals/results/extraction_pilot_20261220_084402_d849825-dirty.md) ·
[before the last fixes](../evals/results/extraction_pilot_20261220_084058_d849825-dirty.md) ·
code: [`extraction_eval.py`](../src/jobmatch_ai/evals/extraction_eval.py)

**Sample.** 40 postings from all three sources in four languages, 2,452 to 18,398 characters long,
drawn at random with a fixed seed from groups such as "salary only after 6,000 characters" and
"manager in the title". It contains many known problem cases on purpose, so the results
**don't estimate quality over all postings**.

**Labels.** For 20 postings, the expected answers were written before the run **by an AI
assistant. No human has reviewed them yet.** Three of the 20 had been seen in the earlier check.

| Cost and reliability | Result |
|---|---|
| Valid structured output | 39 of 40 at first. One was rejected because its salary had cents and the schema allowed only whole numbers. After the fix, 40 of 40 |
| Retries after invalid output, rate limits | 0 and 0 (the run waits between calls) |
| Time per call | 0.96 s median, 1.5 s at most (39 calls; one wasn't measured) |
| Tokens per posting | 2,325 in and 304 out on average (39 calls) |
| Saved to the database | 40 of 40; a second run was answered from the cache |

| On the 20 labelled postings | The model's answer | After the evidence check |
|---|---|---|
| Values the posting doesn't state | 9 | **0** |
| Wrong values | 1 | 0 |
| Stated values missed | 2 | 6 |
| Salary amounts and currency (7 postings state pay) | all right | all right |
| Seniority | 15 of 17 | 17 of 17 |
| Remote type | 12 of 18 | 15 of 18 |
| Employment type | 18 of 19 | 17 of 19 |
| Vocabulary skills, precision / recall | 0.94 / 0.79 | 0.96 / 0.79 |

So the check removed every invented value and lost 3 correct ones. No company was extracted as a
skill: the report flags two names, but "Lambda" is AWS Lambda and "Databricks" is a tool there.

**The right-hand column is slightly flattered.** Some rules were corrected after
seeing these postings. Before that, the check left one wrong seniority, and skill recall was
0.74. Only new postings can show how well the corrected rules generalise.

**Bugs the pilot found, all fixed and covered by tests:**

| Bug | Effect |
|---|---|
| "**un**befristet" (permanent) contains "befristet" (temporary), and "indefinite contract" contains "contract" | 115 stored jobs had a wrong employment type, mostly permanent jobs marked `temporary`. This rule came from the original project |
| A `$` anywhere in a posting hid a `£` salary's currency | Currency lost |
| Salaries with cents were rejected | No extraction for that posting |
| "Mid- oder Senior-Level" became `mid` | Invented level |
| "JavaScript (Node.js)" and "observability tools" lost a skill | Lower recall |

**Still weak**

- **Skills in the duties are missed**, for example CI/CD and Terraform in an internship.
  Required skills have a recall of only 0.72.
- **Translated skills are dropped.** The prompt asks for the posting's own words, but the model
  turned 8 French skills in one posting into English. The check then can't find them.
- **Most skill names aren't in the vocabulary:** 417 of 513. About 4 in 10 of them are useful
  ([analysis](#skill-vocabulary-why-417-of-513-names-didnt-match)).
- **Evidence in unexpected words is rejected.** "You can choose to work from home" wasn't accepted as remote.

An [earlier check](../evals/results/llm_extraction_20261220_072743_c8dd92f-dirty.md) with the first
prompt on five postings led to these changes.

### Second, automated review

The same 20 postings were reviewed again **by the same AI assistant, not by a human**
([labels](../evals/data/extraction_pilot_labels_automated_review.json),
[report](../evals/results/extraction_pilot_automated_review_20261220_155841_d4f8b70-dirty.md)). It worked from the posting text alone, without opening the
earlier labels or the model's answers. Every labelled value has a quote, and `score` stops if a quote isn't in the posting.
Missing information is `null`. Fields that the posting leaves ambiguous are skipped.

| Saved extraction, scored with | First AI labels | Automated review |
|---|---|---|
| Seniority | 17 of 17 | 17 of 17 |
| Remote type | 15 of 18 | 15 of 19 |
| Employment type | 17 of 19 | 17 of 18 |
| Salary amounts and currency | all right | all right |
| Salary period | 19 of 20 | 19 of 20 |
| Skills: precision / recall / F1 | 0.96 / 0.79 / 0.87 | 0.96 / 0.82 / 0.88 |
| Required skills: precision / recall / F1 | 0.81 / 0.72 / 0.76 | 0.81 / 0.76 / 0.78 |

**All seven fields agree** wherever both sets have a label. The skill lists differ in five postings, always
about what counts as a skill: whether a duty ("product management", "data analysis") or a tool in the team's stack
(PostgreSQL) is a requirement. That is a question for the labelling rules.

**Six stated values are still missing, and none is wrong:** remote type in four postings ("work from home or use one of our
offices", "im Homeoffice", "working from home regularly", an internship in an office and on a quay), "Vollzeit" in a list of job
details, and "Annually". The 11 missed skills are mostly tools in duties or examples: AWS, Azure and GCP, CI/CD, dbt, Terraform, Looker.

**Agreement here isn't proof.** One assistant made both sets, had worked with these results before, and shares
its own blind spots. No model from another family was available. It also knew the skill proposals below when it
wrote the skill lists. The review by a person is planned for phase 7.

### Review the postings yourself

```bash
uv run python -m jobmatch_ai.evals.extraction_eval review     # writes the page
open evals/review/extraction_review.html                      # macOS; or open it in a browser
```

The posting is on the left, the questions are on the right, and the page includes rules for unclear
cases. The seven factual fields start empty so that the model's answer can't influence the reviewer. The
skill lists start with the model's answer, because typing 20 lists from nothing takes too long, so
**skill recall may look better than it is**. Progress is kept in the browser. At the end, download the result:

```bash
uv run python -m jobmatch_ai.evals.extraction_eval import ~/Downloads/extraction_review.json
uv run python -m jobmatch_ai.evals.extraction_eval score
```

This creates `evals/data/extraction_pilot_labels_human.json` and a separate report. AI-made labels stay
in their own file. The report scores the same extraction with both sets of labels, side by side, and lists every
difference between them. It also records the vocabulary version, because skill scores change when the
vocabulary does. The review page contains full
postings, so Git ignores its folder.

### Skill vocabulary: why 417 of 513 names didn't match

Every unmatched name of the pilot was classified **by an AI assistant**
([all names](../evals/data/skill_mentions_classified.csv)):

| Kind | Mentions | Example | What to do |
|---|---|---|---|
| Missing skill | 61 | "prompt engineering", "iam" | Propose it |
| Other or narrower name for a skill | 78 | "Red Hat OpenShift", "HashiCorp Vault" | Propose it as an alias |
| Translated skill | 20 | "Steuerrecht" → tax | Propose it as an alias |
| Too specific | 83 | "KV-cache behavior", "I²C" | Leave out |
| Too general | 47 | "data", "reporting" | Leave out |
| Not a skill | 128 | "English", "travel", "3–5 years of SDR experience" | Leave out |

So the vocabulary explains only 159 of the 417. The other 258 show a different problem: the model lists things
that the prompt tells it to leave out. They do no harm, because unmatched names aren't stored.

**The proposals** are in [`skill_candidates.csv`](../evals/data/skill_candidates.csv): 110 rows, of which 77 were
recommended and 33 marked "unsure". **An AI assistant has decided on each row: 83 accepted, 8 rejected, 19 deferred to
phase 7.** The `automated_decision`, `automated_aliases` and `automated_reason` columns hold the result. The `decision`
column is kept for a person and always wins.

| Rule | Example |
|---|---|
| Accept a tool, standard or method with one clear meaning | `slurm`, `hgb` (German accounting law), `it-grundschutz` |
| Accept exact translations | "regeltechniek" → control engineering, "automates" → plc |
| Map a narrower name to the broader skill | "month-end close" → accounting |
| Leave out a name with a second meaning | "PCI" (also a hardware bus), "EMR" (also an Amazon service), "Lambda" and "Aladdin" |
| Reject what is too general or a soft skill | cloud computing, AI tools, software engineering, negotiation |
| Defer when one name covers several skills, or the evidence is thin | audit, process automation, telephony |

Unfamiliar names were checked in documentation or reference works, for example at the
[BSI](https://www.bsi.bund.de/EN/Themen/Unternehmen-und-Organisationen/Standards-und-Zertifizierung/Zertifizierung-und-Anerkennung/Zertifizierung-von-Managementsystemen/ISO-27001-Basis-IT-Grundschutz/iso-27001-basis-it-grundschutz.html),
[Slurm](https://slurm.schedmd.com/overview.html),
[KPMG](https://kpmg.com/de/en/home/insights/overview/accounting-financial-reporting-ifrs-hgb.html) (HGB) and
[Techniques de l'Ingénieur](https://www.techniques-ingenieur.fr/base-documentaire/automatique-robotique-th16/automatique-sequentielle-42395210/automates-programmables-industriels-s8015/) (PLC).

**Applied on 2026-12-20.** The project owner approved the decisions as a whole, without checking single rows. Measured in
the database before and after ([before](../evals/results/vocabulary_coverage_20261220_161230_d4f8b70-dirty.md),
[after](../evals/results/vocabulary_coverage_20261220_161338_d4f8b70-dirty.md)):

| | Before | After |
|---|---|---|
| Skills in the vocabulary | 126 | 204 |
| Pilot: names that match | 96 of 513 | 211 of 515 |
| Pilot: translated names that match | 0 of 20 | 15 of 20 |
| Pilot: postings without a known skill | 17 of 40 | 5 of 40 |
| Backfill: names that match | 21 of 133 | 31 of 133 |
| Backfill: postings without a known skill | 4 of 10 | 2 of 10 |
| Skills, automated review labels: right / extra / missed | 49 / 2 / 11 | 104 / 4 / 15 |
| Required skills, automated review labels: precision / recall | 0.81 / 0.76 | 0.86 / 0.85 |
| Required skills, first AI labels: precision / recall | 0.81 / 0.72 | 0.77 / 0.85 |
| Stored jobs with at least one skill | 81 | **48** |
| Stored links between jobs and skills (required ones) | 206 (103) | 254 (194) |

The pilot has two more names because the text check now knows more aliases.

**Fewer jobs have a skill, on purpose.** A tag can no longer prove a skill on its own:

| Source tags | Problem | Rule now |
|---|---|---|
| Arbeitnow, Jobicy | They name departments and job categories. "Sales" would have given 110 postings the skill `sales`, "Cybersecurity" gave auditors `security` | Never a skill |
| Remotive | They name skills, but an office assistant was tagged `php` and `git` | Nice-to-have, and only if the posting's text contains it |
| Remotive, ordinary words ("REST", "Go", "Excel", "R") | "The rest of the team" looks like REST | Never a skill |

Two postings now have the skill `sales`, both from extracted requirements. The jobs that lost their skills
get them back, from their text, when they are extracted.

**What these numbers don't show**

- **This is the fit to known postings, not a forecast.** The proposals were made from the names in these postings.
  Only new backfill batches and the reserved set can show how the list generalises.
- **Precision depends on the labels.** It rises with one set and falls with the other, because the first labels
  don't list some of the new skills. No human has checked either set.
- **More matches don't prove better recommendations.** That can only be measured in phase 4B.

Further vocabulary work waits for phase 7. To change a row, write `accept` or `reject` in the `decision` column, which
always wins. `apply` only adds names; to remove one, edit `skills_vocabulary.json`. Then:

```bash
uv run python -m jobmatch_ai.evals.vocabulary apply --automated    # without the flag: only a person's decisions
uv run python -m jobmatch_ai.ingest rebuild                        # offline, no API calls
uv run python -m jobmatch_ai.evals.vocabulary coverage             # measures and saves a report
```

`rebuild` loads the vocabulary and updates all jobs in one transaction, so an error changes nothing. A second run
changes 0 jobs. It refuses to start while a backfill batch is running.

`vocabulary new` then lists the names that nobody has classified yet.

### Backfill: up to 200 more postings

```bash
uv run python -m jobmatch_ai.evals.backfill status       # progress and what is allowed now
uv run python -m jobmatch_ai.evals.backfill run          # the next batch, then it ends
```

**Daily budget** (free plan: 100 requests and 200,000 tokens a day):

| | Requests | Tokens |
|---|---|---|
| Provider limit | 100 | 200,000 |
| Reserved for search and development (about 70 queries) | 30 | 60,000 |
| Left for extraction | 70 | 140,000 |
| Enough for, at 2,630 tokens per posting | 70 | 53 |
| **Maximum per day** | | **45**, because long postings need up to 3,700 tokens |

At that rate, the 200 postings take five days. Before each batch the tool subtracts the use of the last 24 hours. During
a batch it also stops when the provider reports that only 30 requests are left.

- **Resumable:** each posting is saved as soon as it is done. The next run continues with the rest.
- **Never paid twice:** finished postings are skipped, and the same text comes from the cache.
- **No background process:** one command runs one batch and ends. Two at once aren't possible.

**Choice of postings** ([plan](../evals/data/extraction_backfill_plan.json)). One posting at a time is added,
always from the groups that are furthest below their share: source, field of work, language, seniority in the
title, and length. Small groups count for at least 5%, so some of them are included. The fields of
work come from simple word rules and are only rough. Any first part of the plan is balanced too.

**First batch, 2026-12-20:** 10 of 10 extracted, 2,466 tokens on average
([report](../evals/results/extraction_backfill_20261220_121105_d849825-dirty.md)).

**Second batch, 2026-12-21:** 18 of 18 extracted, 0 failed, 44,332 tokens (2,463 on average);
82 requests were left that day for development, and the script allowed no more
([report](../evals/results/extraction_backfill_20261221_180557_c768773-dirty.md)). 28 of the
200 planned postings are done; at 45 a day the rest takes about 4 more days.

**Coverage snapshot** (`uv run python -m jobmatch_ai.evals.coverage`, no API calls): counts the
visible active jobs with each kind of data, the backfill's progress, and how many reserved
postings were extracted, which must stay 0. Phase 7B compares recommendations before and after
the backfill, and these snapshots record how much data changed between the two. On 2026-12-21
([report](../evals/results/coverage_20261221_181335_c768773-dirty.md)): 1,212 jobs, all
embedded; 68 LLM-extracted (5.6%); 56 with required skills, 25 with preferred skills, 63 with
any; no salary 1,027 (84.7%), no seniority 615 (50.7%), remote type unknown 827 (68.2%),
employment type unknown 311 (25.7%); ingest runs 6 succeeded, 3 skipped, 0 failed postings;
reserved postings extracted: 0 of 60.

### Reserved for the final test

60 postings are [set aside](../evals/data/extraction_holdout.json) for the final extraction test in phase 7. They were
drawn at random before the backfill plan and the vocabulary proposals were made. Their companies appear in neither the
pilot nor the plan. `backfill`, `ingest sync` and `ingest extract` all refuse to extract them.
Their keys (no labels) are also shipped inside the package
([reserved_postings.json](../src/jobmatch_ai/ingest/reserved_postings.json)) and excluded where
every extraction passes (`extract_pending`). The check fails closed: if that list can't be read,
`ingest extract` and `ingest sync` without `--no-llm` stop with exit code 2 before fetching
anything ([reserved.py](../src/jobmatch_ai/ingest/reserved.py), since 2026-12-25; before, a
missing file meant "nothing reserved"). The set was used once, by the Phase 7C test, and stays
excluded; a new confirmatory test needs a new set.

They are unseen by extraction, but not by the whole project: checks over the full index, such as counting
title words, included them, and 25 of their titles were graded for search. Unlike the pilot, this is a
random sample, so it can estimate the quality over the whole index. Use it once, after the rules, prompt and
vocabulary are final. If anything is changed because of its result, a new set is needed.

### API limits

The response headers report **100 requests a day** and 8,000 tokens a minute for this account
and model. [Groq's documentation](https://console.groq.com/docs/rate-limits) also lists 10
requests a minute and 200,000 tokens a day for the free plan, which the headers don't show.
Search query parsing uses the same quota.

At about 2,630 tokens per posting, the daily token limit is reached first, after about 76 postings. The sources published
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

**Phase 8A** adds `python -m jobmatch_ai.ingest schedule`, the same sync in a loop with a sleep,
for the worker container, so the production setup needs no cron of its own. It keeps the
properties above (each run is independent, a failed run doesn't stop the loop) and adds an
advisory lock against overlapping runs, stage checkpoints, dead letters, jittered backoff and a
cap on how long a `Retry-After` is honoured. A run that would start in minute 00 of the hour
(UTC) waits until minute 01, for Jobicy. Details: [operations.md](operations.md#scheduled-ingestion).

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

Counts are from the end of the pilot. Every backfill batch changes them a little; the coverage
snapshot above has the latest.

- **It's a recent sample, not the job market.** Arbeitnow and Jobicy stop at
  the page cap, which covered about 3 days and 2 days of postings. Remotive
  returned only 13 jobs.
- **Salary:** 179 of 1,213 jobs (15%), mostly from Jobicy. Amounts are in several
  currencies (PHP, KRW, CZK, ...) and aren't converted. Yearly figures for hourly
  jobs assume 40 hours for 52 weeks.
- **Skills:** only 48 jobs (4%) have one: 43 of the 50 extracted with the LLM, and 5 through Remotive's
  tags.
- **Remote type:** known for 380 jobs (31%). Arbeitnow's `remote: false` doesn't
  distinguish on-site from hybrid, so it is stored as unknown.
- **Seniority:** known for 598 jobs (49%), less than before because vague titles are no longer guessed.
- **Employment type:** known for 901 jobs (74%). Many German postings only say "permanent", which
  doesn't tell full time from part time.
- **Language:** a rough word count finds at least 208 German postings (23% of
  Arbeitnow), and there are French ones too. The embedding model is
  English-only, so expect weaker matches for them.
- **Truncation:** 96% of descriptions are longer than the 2,000 characters we
  embed, so later sections never affect similarity.

## Frozen for the final test (Phase 7C)

On 2026-12-22 the prompt (`extract-v2`), schema, grounding code, vocabulary (516a4788c756) and
model settings were frozen in
[evals/protocols/extraction_final.json](../evals/protocols/extraction_final.json) before the 60
reserved postings were labelled or extracted. Holdout answers are kept in
`evals/results/extraction_final_answers.json` and are never written to the extraction cache or
the jobs table. Changing any frozen part means the reserved set can't be used again.

## Tests (no network, no real LLM)

- Connectors: fixtures with the real response structure (recorded by
  the original project on 2026-12-05) but made-up content, served by `httpx.MockTransport`.
- The sync: real Postgres, with fake sources, a scripted fake LLM and a
  deterministic fake embedder ([`tests/fakes.py`](../tests/fakes.py)).
  Covers idempotency, change detection, all expiry rules and guards,
  fetch failures, bad postings, extraction failure and retry, the cache,
  the cost cap, the minimum interval, and deduplication.
