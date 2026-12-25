# JobMatch AI

A job search and recommendation system built on PostgreSQL, pgvector and
FastAPI. It is being built in phases. **So far it collects real job postings,
removes duplicates, searches them by keyword and by meaning, turns a résumé into a
profile that the user reviews, recommends jobs with reasons, and has a chat assistant that can
use these through tools. A Next.js web app with accounts puts it all in the browser.** It uses
pretrained models only; nothing has been trained. It runs locally, also as production-style containers, but has not been deployed, has no real users and is not ready for them.

| Phase | Scope | Status |
|---|---|---|
| 0 | Project setup, configuration, logging, health check | Done |
| 1 | PostgreSQL schema, migrations, SQL queries | Done |
| 2A | Job collection, cleaning, deduplication | Done |
| 2B | LLM extraction, skills, embeddings | Code done and piloted on 40 postings. Human review is open. The development database has 103 of 1,212 visible postings LLM-extracted and 92 with skills ([coverage, 2026-12-25](evals/results/coverage_20261225_104633_5b6159a.md)) |
| 3 | Full-text, vector and hybrid search, filters, optional reranking | Done |
| 4A | Résumé parsing, candidate profiles | Done. Checked on invented résumés only |
| 4B | Recommendations | Done. Evaluated on invented candidates with AI labels only |
| 5 | Tool-using assistant, memory | Done. Tested with a scripted model; a 9-conversation live smoke test only |
| 6A | Sign-in and web app | Done. Browser-tested with made-up jobs and a scripted assistant |
| 6B | Feedback, admin statistics, rate limits, error format, security headers | Done. Tested locally; not load-tested or security-reviewed |
| 6C | Reliability audit: agent guard, grounding and eval-check fixes, injection tests, coverage snapshot | Done. Scripted tests only; the live agent check was not rerun |
| 7A | Evaluation infrastructure: one command, dataset registry, corpus snapshots, common metrics, blind annotation | Done. No human labels yet; the recommendation suite needs 3 new judgements before it can score again |
| 7B | Search and recommendation benchmarks | Done. AI labels, not human-reviewed |
| 7C | Extraction and agent evaluation | Done. Held-out extraction meets all 7 registered thresholds; agent 75 of 84 live runs passed, 0 unrequested changes. AI labels, not human-reviewed ([report](docs/experiments/phase-7c-report.md)) |
| 7D | Regression checks, CI | Done. First GitHub Actions runs (2026-12-25): CI passed; Security fails only on the open Pillow advisory |
| 8A | Production images, scheduled worker, monitoring, privacy, backups | Built and checked locally on one machine; not deployed |
| 8B | Cloud deployment | Not deployed. Prepared locally: read-only demonstration mode on synthetic data, vulnerability scanning, deployment checklist ([plan](docs/deploy-plan-8b.md)) |
| 9A | Learning-to-rank | Blocked: no human labels and no real interactions to learn from |
| 9B | Documentation and portfolio | Done locally: screenshots, demonstration script, interview guide. The author's own reflections are still to be written |

[PROJECT_ROADMAP.md](PROJECT_ROADMAP.md) has the detailed phases, an audit against the original
project, acceptance criteria and open decisions.

## Run it locally

You need [uv](https://docs.astral.sh/uv/) and Docker.

```bash
uv sync                          # install Python 3.12 and the locked dependencies
docker compose up -d db --wait   # start PostgreSQL 17 with pgvector
uv run alembic upgrade head      # create the tables
uv run uvicorn jobmatch_ai.api.app:app --reload --no-proxy-headers
```

`--no-proxy-headers` keeps uvicorn from believing an `X-Forwarded-For` header from 127.0.0.1,
which is where the web app's server runs; the rate limits need the real address
([docs/security.md](docs/security.md#which-address-is-the-client)). Then open <http://localhost:8000/docs>, or check the two status endpoints:

- `/health` returns 200 while the process is running. It never touches the database.
- `/ready` returns 200 when the database answers and 503 when it doesn't.

The defaults work without a `.env` file. To change them, copy `.env.example` to `.env`.

For the web app, in a second terminal (Node.js 24):

```bash
cd web
npm ci
npm run dev                      # http://localhost:3100
```

It forwards `/api/*` to the API on port 8000. Search works without an account; everything about
you needs one. The port is fixed at 3100 because the API only accepts changes from the web
addresses it knows, and Next.js would silently move to another port if 3000 were taken. See
[docs/web.md](docs/web.md) and [docs/auth.md](docs/auth.md).

`docker compose down` stops the database and keeps its data.

## Production-style containers

The same system as containers, one machine, localhost only (Phase 8A):

```bash
docker build -t jobmatch-api:local . && docker build -t jobmatch-web:local web
scripts/make-secrets.sh                                   # random secrets in deploy/secrets/
docker compose -f docker-compose.prod.yml up -d --wait    # http://127.0.0.1:8480
python3 scripts/smoke_test.py http://127.0.0.1:8480
```

A Caddy proxy is the only open port; the web app, the API, a one-shot migration container and
PostgreSQL sit behind it, and an optional worker (`--profile worker`) syncs the job sources on a
schedule. Guides: [deploy](docs/deploy.md), [operations and metrics](docs/operations.md),
[privacy, export and deletion](docs/privacy.md), [backup and restore](docs/backup-restore.md),
[single-server checklist](docs/deploy-checklist.md).

## Portfolio demonstration

`JOBMATCH_DEMO_MODE=true` turns the same containers into a read-only demonstration on 28 invented
postings: search and job pages work; registration, sign-in, résumés, the assistant and every other
endpoint answer 403 from the API; no LLM is called and nothing typed is stored. The features that
need a person's data are shown in a recorded walkthrough on fictional profiles, with scripted
model replies labelled as such ([docs/demo-mode.md](docs/demo-mode.md),
[recording](docs/demo/walkthrough.md)). To run it from a fresh checkout, follow
[docs/portfolio/demo-script.md](docs/portfolio/demo-script.md#before-you-start).

| Hybrid search on synthetic jobs | Recommendations with reasons (recorded) |
|---|---|
| ![Search results for "payments": keyword and meaning matches, each card marked as a synthetic posting](docs/portfolio/screenshots/02-search-hybrid.png) | ![Walkthrough step 3: three jobs ranked for a fictional backend developer, each with its score, reason and missing skills](docs/portfolio/screenshots/06-recommendations.png) |
| **Skill gaps over saved jobs (recorded)** | **A write the user didn't ask for is refused (scripted model)** |
| ![Walkthrough step 4: the skills a fictional person's saved jobs need and their profile lacks](docs/portfolio/screenshots/07-skill-gaps.png) | ![Walkthrough step 8: a save requested by text inside a posting is blocked; the same save asked for by the person goes through](docs/portfolio/screenshots/11-guarded-writes.png) |

All 13 screenshots, with what each shows: [docs/portfolio/screenshots.md](docs/portfolio/screenshots.md).
Portfolio material: [docs/portfolio/](docs/portfolio/).

## Collect jobs

```bash
uv run python -m jobmatch_ai.ingest seed-skills      # load the skill vocabulary, once
uv run python -m jobmatch_ai.ingest sync --no-llm    # fetch, store, embed, deduplicate
```

The first sync takes about 4 minutes on a laptop, mostly embedding, and downloads
the embedding model. The first real sync stored 1,213 postings from
[Remotive](https://remotive.com), [Arbeitnow](https://www.arbeitnow.com) and
[Jobicy](https://jobicy.com); repeating it with the same data changed nothing.
See [docs/ingestion.md](docs/ingestion.md) for the sources' terms and the limits of the data.

LLM extraction of skills and salaries needs a Groq key or a local Ollama model:
see `.env.example`.

Extracted facts must be backed by a quote from the posting; anything else stays unknown. In a
pilot on 40 postings, with 20 labelled by an AI assistant and not yet reviewed by a human, this removed all
9 values that the postings didn't state, and lost 3 correct ones. Precision was 0.96 and
recall 0.79 for known skills. A second automated review, by the same assistant, gave 0.96 and 0.82. These figures use the first 126 skills; the vocabulary now has 204 ([effect](docs/ingestion.md#skill-vocabulary-why-417-of-513-names-didnt-match)). Some rules were fixed after seeing these postings, so expect less on new ones. See
[the pilot](docs/ingestion.md#pilot-on-40-postings-2026-12-20).

## Search

With the API running:

```bash
curl -s localhost:8000/search -H 'content-type: application/json' \
  -d '{"query": "remote python backend jobs in Europe", "limit": 5}'
```

Measured in Phase 3 on 1,213 jobs and 43 queries, with relevance graded by an AI assistant
([result, 2026-12-20](evals/results/search_20261220_064313_c8dd92f-dirty.md)):

| Method | NDCG@10 | Median time |
|---|---|---|
| Full-text | 0.509 | 12 ms |
| Vector | 0.626 | 27 ms |
| Hybrid (default) | 0.681 | 25 ms |
| Hybrid + reranking | 0.665 | 3,908 ms |

Hybrid is clearly better than full-text. Its lead over vector search is within the
range of chance, and reranking showed no gain. See [docs/search.md](docs/search.md).

**Search-page fix (2026-12-25):** the web app's search page used to send its empty filter fields
with every search, and those overrode the filters read from the typed words, so "remote … over
70k" in the browser searched without them. The page now sends only the filters a person sets or
clears, and *Reset filters* brings back the ones read from the words; six browser tests cover it
([search.spec.ts](web/e2e/search.spec.ts)). The API, the benchmarks and the recorded walkthrough
were not affected, so no result above changed.

## Candidate profile

`POST /me/resume` reads a PDF or DOCX and returns a draft; `PUT /me/profile` saves it after the user
has corrected it, and stores its embedding. Values that the résumé doesn't state are removed and
listed. The résumé goes to an LLM only if the request says `use_ai=true`, and the file is never stored.
These endpoints need sign-in. In the web app, sending the résumé to the AI needs a ticked
consent box. See [docs/profiles.md](docs/profiles.md).

## Recommendations

`GET /me/recommendations` compares the saved profile with the jobs and returns a ranked list. Each job comes
with its reasons, concerns, missing skills and what isn't known. Saved and dismissed jobs adjust
the ranking. It is a weighted formula with hand-chosen weights, not a trained model.

Preliminary results for 10 invented candidates, with relevance graded by an AI assistant and not
checked by a person:

| Ranking | NDCG@10, work + place + level | NDCG@10, kind of work only | Median time |
|---|---|---|---|
| Vector similarity | 0.332 | 0.781 | 24 ms |
| Weighted (default) | 0.659 | 0.639 | 27 ms |

The weighted ranking respects place and level better, and gives up some closeness of the work for it. The
first column favours it, because it uses the same facts. Adjusting to saves and dismissals showed no
measurable gain. When this was measured, skills were known for only 48 of 1,213 jobs
([result, 2026-12-20](evals/results/recommendations_20261220_171527_8866ee5-dirty.md)); the Phase 7B
benchmark below ran with 92 of 1,212, the same as the development database on 2026-12-25
([coverage](evals/results/coverage_20261225_104633_5b6159a.md)). See [docs/recommendations.md](docs/recommendations.md).
(Kind-of-work column re-run on 2026-12-22 with the completed v2 labels, [result](evals/results/recommendations_20261222_101851_7fc2a47-dirty.md); it was 0.648.)

### Phase 7B experiments

Larger benchmarks with development and final splits, all labels AI-made and blind, not yet
reviewed by a person: 80 search queries and 25 synthetic candidates.

- **Search.** On 30 unseen queries, hybrid beat vector by +0.125 NDCG@10 [+0.049, +0.210] and
  full text by +0.224. Reranking was −0.076 [−0.202, +0.039] and about 10 s per query.
- **Recommendations.** On 15 unseen candidates, the weighted ranking trades kind-of-work
  relevance (−0.068 against vector) for practical suitability (+0.189). Location drives the
  trade-off. There is no universal winner.

Full report, commands and charts: [docs/experiments/phase-7b-report.md](docs/experiments/phase-7b-report.md).

### Phase 7C evaluations

Live runs with `openai/gpt-oss-20b` on a frozen pipeline, scored against answer keys an AI
assistant wrote beforehand (not reviewed by a person):

- **Extraction, 60 held-out postings.** Every answer was valid. The official score covers 33
  postings and meets all 7 thresholds registered before the run; vocabulary skills: precision
  0.867, recall 0.788. A scorer defect left out 27 postings; a separately labelled re-score of
  all 60 also meets all 7 (precision 0.890, recall 0.765). Evidence grounding removed every
  invented field value in the official score (9 to 0) and 17 of 18 in the re-score, where it
  also lost 5 correct values.
- **Assistant, 28 scenarios × 3 runs.** 75 of 84 runs passed (95 % interval 0.75–1.00 over
  scenarios); no run changed anything the user didn't ask for, and the guard blocked the model
  each time it followed an instruction planted in its memory. One real failure: the model left
  out the currency of a salary preference (F15). The other two failing scenarios had a wrong
  expected reply in the benchmark itself; corrected, 81 of 84 (post-hoc, after correcting that
  defect).
- **After 7C.** F15 is fixed in code: a preference change now takes the currency from the user's
  own words ([fix plan](docs/fix-plan-7c.md)). Deterministic tests with a scripted model cover it,
  but no live model has been run since, so the official result stays 75 of 84 and there is no
  new live score.

Report with intervals, failure analysis and limits: [docs/experiments/phase-7c-report.md](docs/experiments/phase-7c-report.md).

## Career assistant

`POST /me/agent/sessions/{id}/messages` talks to an assistant that searches, recommends, compares
a job with the profile, saves or dismisses jobs, changes stated preferences, remembers what it's
asked to, and drafts cover letters. The model chooses the tools; the code checks each call:

- a save, dismissal, preference change or memory runs only if the user's latest message asks
  for it, for that job and those values. Text in a posting or résumé can't trigger one;
- an answer with a job number, figure, link, employer, skill or claimed action that no tool
  result supports isn't shown;
- if the model fails after a save, the reply still confirms the save, read back from the
  database. The original project showed an error in that case.

In Phase 5 it was tested with a scripted model (151 tests, 12 of them with a model that obeys injected
instructions). A live smoke test with `openai/gpt-oss-20b` passed 8 of 9 scenarios after fixes,
at 1 to 2 seconds and about 3,000 tokens per simple turn. That's 18 conversations in all, which
doesn't measure accuracy ([results](docs/agent.md#live-check-2026-12-21)). Reading those runs
again in Phase 6C showed that two of the passes were false (the checks didn't look at which job
or what changed); the checks and five defects were fixed and tested. Phase 7C then ran 28 new
scenarios three times each with the live model ([results](#phase-7c-evaluations)). `POST /me/agent/sessions/{id}/stream` sends the
steps and the reply as Server-Sent Events, which the web app shows as they arrive. Details:
[docs/agent.md](docs/agent.md).

## Accounts

Passwords are hashed with Argon2id. A signed token (JWT) in an `HttpOnly`, `SameSite=Strict`
cookie names a session row, so signing out ends it on the server. Failed sign-ins are limited
per address, per email and per browser; a browser that signed in before keeps working while
an attacker's guesses pause the account elsewhere. Production refuses to start without
`JOBMATCH_JWT_SECRET`. Every `/me` endpoint is tested against a second user. Email
verification and password reset are not built yet. Not reviewed by a security professional.
Details: [docs/auth.md](docs/auth.md).

The administrator role is given only on the command line, to an existing account:

```bash
uv run python -m jobmatch_ai.admin grant you@example.com   # also: revoke, list
```

An admin sees counts at `/admin` in the web app (`GET /admin/stats`): jobs, coverage, syncs,
users, impressions, saves, feedback and assistant use, each with its definition. Nothing
private is in it.

## Feedback, limits and errors

Recommended jobs and assistant answers have 👍/👎 with an optional reason. This *explicit*
feedback is stored apart from saves and dismissals and isn't used for ranking yet
([docs/recommendations.md](docs/recommendations.md#explicit-feedback-phase-6b)). Every
expensive endpoint has a rate limit counted in PostgreSQL (429 with `Retry-After`), request
bodies and inputs have size limits, résumé files are read in a separate process with a time
limit, and every error has the form `{"detail": ..., "code": ...}`. Pages get a content security
policy with a fresh nonce. Details and their limits: [docs/security.md](docs/security.md).

## Run the checks

```bash
export JOBMATCH_TEST_DATABASE_URL=postgresql+psycopg://jobmatch:jobmatch@localhost:5432/jobmatch_test
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src tests experiments scripts
uv run alembic check             # fails if models and migrations differ
uv lock --check
uv run python -m jobmatch_ai.evals.run --deterministic   # evaluation suites, no LLM calls
uv run python -m jobmatch_ai.evals.registry check        # dataset versions and leakage
uv run python -m jobmatch_ai.evals.regression run        # quality gate on fixed fixtures (CI)

cd web
npm run lint && npm run typecheck && npm test && npm run build   # typecheck runs next typegen first
npm run e2e                      # browser tests: needs the Docker database and Chrome
npm run e2e:demo                 # the same against the API in demonstration mode
```

The browser tests recreate a database called `jobmatch_e2e_test` with five made-up jobs and use
a scripted assistant: they call no AI service. On 2026-12-25 (commit 5b6159a plus the search-page
fix, before it was committed) all of this passed locally: 1,023 backend tests with every outbound
network request refused, 20 web unit tests, 30 browser tests, 5 demonstration browser tests and
11 of 11 regression thresholds.

GitHub Actions runs all of this on every push and pull request
([.github/workflows/ci.yml](.github/workflows/ci.yml)), with its own Postgres and no secrets;
[security.yml](.github/workflows/security.yml) runs pip-audit, npm audit and Trivy, also weekly
([docs/security.md](docs/security.md#dependency-and-container-scanning-phase-8b)). First hosted runs,
2026-12-25 (commit 63709bb, push and pull request): every CI job passed, with the same counts as
the local run; Security failed only in pip-audit, on the Pillow advisory, which has no fixed
release yet.
The quality gate fails the run if a metric falls below its threshold
([docs/evals.md](docs/evals.md#7d-regression-checks-and-ci)). Why each design was chosen, with
the measured evidence and its limits: [docs/design-comparisons.md](docs/design-comparisons.md).

The test run drops and recreates `jobmatch_test`. It refuses any database whose
name doesn't end in `_test`. Without the variable, the database tests are skipped.

## Layout

```text
src/jobmatch_ai/
  config.py            settings from JOBMATCH_* environment variables
  logging_config.py    JSON logs with a request ID on every line
  accounts.py          passwords, sessions, device cookies
  admin.py             command line for the admin role
  ratelimit.py         rate limits counted in PostgreSQL
  metrics.py           request and LLM counters, written to the database every minute
  privacy.py           data export and account deletion
  maintenance.py       retention cleanup
  api/                 FastAPI app, sign-in, feedback, admin stats, errors, middleware
  db/
    models.py          all tables, constraints and indexes
    session.py         engine and one session per request
    queries.py, sql/   hand-written SQL queries and their loader
    migrations/        Alembic migrations
  ingest/              source connectors, cleaning, extraction, sync job
  search/              retrieval, fusion, filters, query parsing, reranking
  profile/             résumé files, extraction, reviewed profile, its embedding
  recommendations/     candidates, features, scoring, personalisation, explanations
  agent/               assistant loop, tools, permission guard, memory, answer checks, cover letters
  grounding.py         checks that extracted values are really in the text
  llm/                 LLM and embedding clients behind small interfaces
  evals/               measures search, extraction, recommendations and the assistant; saves results
  demo/                synthetic jobs, the demonstration seed and the walkthrough recorder
experiments/           one-off comparisons and small educational scripts
scripts/               secrets, smoke test, backup, restore and the restore rehearsal
deploy/                Caddyfile and the database's init script for docker-compose.prod.yml
tests/                 unit tests, database tests against real PostgreSQL, the browser tests' API
web/                   Next.js web app: pages, components, API client, Playwright tests
docs/                  design documents, and a learning guide per phase
```

Read [docs/schema.md](docs/schema.md) for the design decisions,
[docs/security.md](docs/security.md) for limits, errors and headers, and
[docs/queries.md](docs/queries.md) for the SQL. The guides in
[docs/learning/](docs/learning/) explain the concepts behind each phase.

## Origin and AI assistance

This is a phase-by-phase reconstruction of my earlier project,
[jobmatch](https://github.com/srinidhireddychittedi-bit/jobmatch). Much of the
code is adapted from it, and the database schema is nearly the same. Fixes to problems found in the
original are covered by tests. Both
projects were developed with substantial help from Claude, an AI coding assistant.
