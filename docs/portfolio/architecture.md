# Architecture

How JobMatch AI fits together, for someone reading the code for the first time. The container
layout with its networks and users is in [deploy.md](../deploy.md#architecture); this page shows
the parts of the application and the path of each kind of request.

## Components

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart TB
    browser([Browser])

    subgraph server["One machine: docker-compose.prod.yml, published only on 127.0.0.1"]
        proxy["<b>proxy</b> · Caddy<br/>plain HTTP, 6 MB body limit"]
        web["<b>web</b> · Next.js 16, React 19<br/>pages; forwards /api/* to the API"]
        subgraph api["api · FastAPI, 2 processes"]
            guard["<b>request checks</b><br/>origin check, rate limits, demo allow-list"]
            subgraph features["features"]

                search["<b>search</b><br/>full text + vector,<br/>RRF fusion, filters"]
                recs["<b>recommendations</b><br/>weighted score,<br/>reasons, skill gaps"]
                profile["<b>résumé → profile</b><br/>rules or LLM,<br/>every value grounded"]
                agent["<b>assistant</b><br/>tools incl. search and recs,<br/>write guard, answer checks, memory"]
            end
            models["<b>FastEmbed</b> (ONNX, in the image)<br/>bge-small-en-v1.5 embeddings · MiniLM reranker, off by default"]
        end
        worker["<b>worker</b> (optional, same image)<br/>scheduled sync: fetch, clean, embed,<br/>deduplicate; retention cleanup"]
        db[("<b>PostgreSQL 17 + pgvector</b><br/>jobs, skills, embeddings, accounts, memories, metrics<br/>internal network, no published port")]
    end

    sources["<b>Job sources</b><br/>Remotive, Jobicy, Arbeitnow"]
    llm["<b>LLM provider</b> (optional)<br/>Groq gpt-oss-20b or Ollama"]

    browser --> proxy --> web --> guard --> features
    features --> models
    features --> db
    features -. optional .-> llm
    worker --> sources
    worker --> db
    worker -. optional extraction .-> llm
```

Dotted lines are optional. With `JOBMATCH_LLM_PROVIDER=none` (the production default) and in the
portfolio demonstration, no box talks to an LLM: query filters come from rules, résumés are read
by rules, recommendation summaries come from templates, and the assistant answers from a template
built from tool results. Postgres sits on a network with no route to the internet; only the proxy
has a published port, and only on 127.0.0.1. The proxy serves plain HTTP; HTTPS is a step of the
deployment checklist ([deploy-checklist.md](../deploy-checklist.md)), not something this setup
does. The worker runs the same image in its own container and loads its own copy of the
embedding model.

Checked on 2026-12-25 by rendering this diagram with Mermaid 13.0.0, in light and dark themes, and
comparing each label with the code (weights, 11 tools, RRF k = 60, two API processes, batch 16,
60-day expiry, the Caddyfile).

## Request paths

**Search** (`POST /api/search`): the query's filters (remote, salary, seniority, …) are read by
the LLM when one is configured, otherwise (or when it fails) by rules; either way, code keeps a
filter only if the query has words that can mean it → the same query runs as
Postgres full-text search and as a pgvector nearest-neighbour search over the query's embedding →
the two ranked lists are merged with Reciprocal Rank Fusion (k = 60) → optional cross-encoder
reranking → results with highlighted matches. Code: [search/](../../src/jobmatch_ai/search/).

**Recommendations** (`GET /api/me/recommendations`): a few hundred candidates (nearest to the
profile's vector, most skills in common, nearest to saved jobs) → a hand-weighted score (similarity 0.50, required skills 0.15, location 0.12,
seniority 0.10, preferred skills 0.05, salary 0.05, freshness 0.03) → each job shown with its
reasons and missing skills. Nothing is trained. Code:
[recommendations/](../../src/jobmatch_ai/recommendations/).

**Résumé** (`POST /api/me/resume`): first bytes decide PDF or DOCX → text read in a separate,
time-limited process → email, phone, links and a likely name redacted → skills and roles by rules
or by the LLM → every value the LLM returns must be backed by a quote from the résumé, or it is
dropped → the user reviews the draft before it becomes their profile. Code:
[profile/](../../src/jobmatch_ai/profile/), [grounding.py](../../src/jobmatch_ai/grounding.py).

**Assistant** (`POST /api/me/agent/sessions/{id}/messages`): the model chooses among 11 tools
(search, recommend, get a job, compare with the profile, get the profile, saved jobs, cover
letter, save, dismiss, update preferences, remember) → arguments validated → **writes run only if the
user's own words in this turn ask for them** (code, not the model, decides) → the reply is
checked against tool results and replaced by a template if it claims anything they don't
contain → memories are stored per user and recalled by similarity. Code:
[agent/](../../src/jobmatch_ai/agent/).

**Ingestion** (worker, every 6 hours when enabled; each source's own minimum interval is
enforced in code): fetch each enabled source →
clean, deduplicate → embed in batches of 16 → optional LLM extraction of skills and conditions,
grounded like résumés → expire postings older than 60 days. Code:
[ingest/](../../src/jobmatch_ai/ingest/).

## The portfolio demonstration

The same images with `JOBMATCH_DEMO_MODE=true`: the API answers only health, configuration,
search, job pages and the recorded walkthrough, and refuses everything else with 403; no LLM
client is created; only the synthetic `demo` source is shown. See
[demo-mode.md](../demo-mode.md).

## Where the evidence lives

| Part | Tests | Evaluation |
|---|---|---|
| Search | `tests/test_search*.py`, regression gate (`python -m jobmatch_ai.evals.regression run`) | [design-comparisons.md §1–3](../design-comparisons.md) |
| Recommendations | `tests/test_recommendation*.py` | [design-comparisons.md §4](../design-comparisons.md) |
| Grounding | `tests/test_extraction.py`, `tests/test_resume_extraction.py` | [design-comparisons.md §5](../design-comparisons.md) |
| Assistant | `tests/test_agent*.py`, injection tests | [design-comparisons.md §6](../design-comparisons.md) |
| Containers | `scripts/smoke_test.py`, `scripts/demo_smoke_test.py`, restore rehearsal | [deploy.md](../deploy.md), [backup-restore.md](../backup-restore.md) |
