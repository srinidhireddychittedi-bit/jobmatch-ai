# The portfolio demonstration

A public, read-only version of JobMatch AI on made-up data. Visitors can search and open job
pages; nothing personal can be entered, no LLM is called, and nothing a visitor types is stored.
The features that need a person's data (résumé, recommendations, the assistant) are shown in a
**recorded walkthrough** on fictional people, clearly marked where a script stood in for the
model.

Not deployed anywhere yet (Phase 8B preparation). Tested locally: [Verification](#verification).

## Switching it on

| Setting | Demonstration | Effect |
|---|---|---|
| `JOBMATCH_DEMO_MODE` | `true` | API and web app (both read it at run time) |
| `JOBMATCH_JOB_SOURCES` | `["demo"]` | only the synthetic jobs are synced and shown |
| `JOBMATCH_LLM_PROVIDER` | anything | ignored: demo mode never builds an LLM client |

```sh
export JOBMATCH_DEMO_MODE=true JOBMATCH_JOB_SOURCES='["demo"]'
docker compose -f docker-compose.prod.yml up -d --wait          # no worker profile
docker compose -f docker-compose.prod.yml run --rm --no-deps api python -m jobmatch_ai.demo seed
python3 scripts/demo_smoke_test.py http://127.0.0.1:8480
```

Every sync also expires jobs older than `JOBMATCH_JOB_MAX_AGE_DAYS` (60), and the demo jobs are
dated relative to the day they were seeded, so **demo mode refuses to ingest**: `ingest sync`
and `ingest extract` stop with exit code 2, and a worker started by mistake logs the refusal at
every cycle and keeps waiting instead of syncing (exiting would only make its container restart
in a loop). Loading the demo dataset (`python -m jobmatch_ai.demo seed`) is unaffected. To
refresh the dates, recreate the database volume and seed again: the demonstration database
holds nothing else.

## What the API enforces (not only the web app)

`api/middleware.py`, `demo_mode_middleware`, installed only in demo mode:

- **An allow-list.** Only `GET /health`, `/ready`, `/config`, `/jobs/{id}`,
  `/demo/walkthrough`, `POST /search` and `GET /auth/me` (always "not signed in") are answered.
  Every other method and path gets `403 {"code": "demo_mode"}` before any handler or dependency
  runs, with or without a valid session cookie. A new endpoint is closed in the demonstration
  until it is added to the list on purpose.
- **No LLM.** `llm/factory.py` returns no client in demo mode, whatever the provider settings say.
- **Nothing typed is stored.** Search normally keeps a `query_log` row; in demo mode it is rolled
  back. Rate limits still count requests per address (the counters expire).
- **No indexing.** Every API answer carries `X-Robots-Tag: noindex, nofollow`; so does every
  page (`web/proxy.ts`), the pages carry a robots meta tag, and `/robots.txt` disallows
  everything. The Remotive terms forbid submitting their listings to Google Jobs; this keeps the
  option open of showing real Remotive or Jobicy jobs later.
- **No people's data in the database.** `/ready` answers 503 if the database contains any user
  account, so the stack never becomes healthy on a database with accounts, and
  `python -m jobmatch_ai.demo seed` refuses such a database.
- **Sources.** `JOBMATCH_JOB_SOURCES` hides other sources from search, recommendations and job
  pages, even if their jobs are stored, and refuses to sync them (`ingest sync --source
  arbeitnow` fails with "disabled"). Arbeitnow stays out of any public deployment until its
  terms for public display are clarified (decision of 2026-12-23).

The web app hides the account pages, shows a banner on every page and replaces sign-in,
registration and the private pages with a short explanation. That is a courtesy: the
restrictions above hold without it.

## The synthetic dataset

`src/jobmatch_ai/demo/dataset.json`, version `demo-v1`: 28 job postings, 2 fictional profiles
and 1 fictional résumé, all made up by an AI assistant (Claude) on 2026-12-23 and not reviewed by
a human. Every company name ends in "(demo)", every description ends with "Fictional posting for
the JobMatch AI demonstration", every link goes to `example.com` (reserved for examples), and the
source's credit line reads "Synthetic demonstration posting, not a real job". Each posting's skill
list was written with it; they are not LLM extractions. One posting (d14) contains an instruction
to AI assistants, to show that postings are treated as untrusted text.

## The recorded walkthrough

`python -m jobmatch_ai.demo record --database-url URL --commit SHA` runs nine steps of the real
application on the dataset and writes `src/jobmatch_ai/demo/walkthrough.json` (served at
`/demo/walkthrough`, shown at `/demo`) and [demo/walkthrough.md](demo/walkthrough.md). It needs
an empty, migrated database and rolls back everything it wrote.

| Step | How it ran |
|---|---|
| Hybrid search, filters from plain words, recommendations, skill gaps | real code, no model |
| Résumé extraction, tool calling, memory, guarded writes | real code; the model's replies are **scripted** (`scripted-demo`), not live LLM output |
| Fallback during provider failures | real code with a simulated outage |

A scripted step shows what the application does with a model's decision (validating tool
arguments, grounding an extraction, refusing a write the person didn't ask for), never how a real
model would decide. The recording on file was made on 2026-12-23 in the production API image
(real FastEmbed models, no network) at commit `c76b38f-dirty`; no LLM provider was contacted.
Re-record after changing the dataset or any of these features.

## Verification

2026-12-23, locally (details in the Phase 8B report):

- `tests/test_demo.py`: 27 tests, including a walk over every route in the OpenAPI schema with a
  valid session cookie (all refused), registration and résumé upload refused with nothing
  stored, no query logged, `noindex` on refused and allowed answers, hidden sources, `/ready`
  failing with accounts present, the walkthrough's nine steps with a fake embedder.
- `web/e2e/demo.spec.ts` (`npm run e2e:demo`): 5 browser tests against a demo-mode API.
- `scripts/demo_smoke_test.py`: 19 checks against the production images through the proxy.
