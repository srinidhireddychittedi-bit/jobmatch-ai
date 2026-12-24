# Evaluation

One command runs every evaluation suite and saves its result in one format. A registry says
what each dataset is for and where its labels came from. A snapshot says which jobs and
features a run saw, and the guard keeps deterministic runs offline. Background for beginners:
[learning/phase-7a-evaluation.md](learning/phase-7a-evaluation.md).

## Commands

```bash
uv run python -m jobmatch_ai.evals.run --list                    # suites, datasets, baselines
uv run python -m jobmatch_ai.evals.run --suite search            # one suite
uv run python -m jobmatch_ai.evals.run --deterministic           # every suite without an LLM
uv run python -m jobmatch_ai.evals.run --deterministic --dry-run # the plan only
uv run python -m jobmatch_ai.evals.run --suite search --baseline with-rerank
uv run python -m jobmatch_ai.evals.run --suite extraction --dataset extraction_pilot_labels_automated_review
uv run python -m jobmatch_ai.evals.run --suite search --dataset search_labels@8c15f8e24b9d
uv run python -m jobmatch_ai.evals.run --suite recommendations --snapshot ac6aa4ed1f2a-40644c39effb
uv run python -m jobmatch_ai.evals.run --suite recommendations --snapshot ac6aa4ed1f2a --allow-feature-changes
uv run python -m jobmatch_ai.evals.run --suite search --seed 7 --out /tmp/results
uv run python -m jobmatch_ai.evals.run --suite agent --live --max-requests 12 --max-tokens 30000

uv run python -m jobmatch_ai.evals.registry check     # versions and leakage
uv run python -m jobmatch_ai.evals.registry list
uv run python -m jobmatch_ai.evals.registry bump NAME # register a deliberate dataset change
uv run python -m jobmatch_ai.evals.snapshot save      # record the corpus and features
uv run python -m jobmatch_ai.evals.snapshot diff A B
uv run python -m jobmatch_ai.evals.annotate page search --limit 40
uv run python -m jobmatch_ai.evals.annotate import evals/review/annotate_search_ID.json labels.json
```

| Suite | What it measures | Needs |
|---|---|---|
| `search` | full-text, vector and hybrid search (and reranking with `--baseline with-rerank`) against graded queries | database, local embedding model |
| `recommendations` | vector baseline, weighted and personalised rankings against graded candidate–job pairs | database, local embedding model |
| `extraction` | cached extraction answers on the pilot postings against a label set | database |
| `coverage` | how much data the ranking can use | database |
| `datasets` | registry versions and leakage checks | files only |
| `agent` | the assistant with the real model (quota) | `--live`, Groq key |

Rules the command enforces:

- **Live calls are opt-in.**
  - A live suite runs only with `--live`, and `--live` only works with a live suite named in
    `--suite`; `--deterministic` never includes one.
  - Deterministic suites run inside `no_live_calls()`. Creating a Groq, Ollama or recording
    client raises `LiveCallBlocked`, and so does any HTTP request to `api.groq.com` or the
    configured Ollama address. Downloads of the embedding model from Hugging Face are allowed;
    the first run needs the network for them.
- **Budgets:**
  - `--max-requests` takes 1–40 and `--max-tokens` 1,000–80,000.
  - The agent suite checks its budget before each scenario, reserving one scenario's worth
    (6 requests, 12,000 tokens). It also stops when fewer than 50 requests are left today,
    which keeps the backfill's share of the quota.
- **Datasets:** `--dataset NAME@VERSION` must match the file's hash, otherwise the run stops.
  The final test set can't be selected in Phase 7A.
- **Snapshots:** `--snapshot ID` refuses to run on another corpus. With
  `--allow-feature-changes` the jobs must be the same but extraction may differ: that is the
  before/after coverage experiment.
- **Seeds:** `--seed` sets the bootstrap seed. The recommendation suite's simulated feedback
  stays seeded by profile name, so it matches earlier runs.

The older commands (`search_eval`, `recommendation_eval`, `extraction_eval score`,
`agent_eval`) still work and write their older formats. Saved results are never overwritten:
a second result in the same second gets a numbered name.

## Result format (`result-v1`)

Every result from `evals.run` is a JSON file and a Markdown report in `evals/results/`, named
`<suite>_<date>_<time>_<commit>`.

| Field | Content |
|---|---|
| `suite`, `experiment` | e.g. `search`, `search/default` |
| `generated_at`, `commit`, `working_tree_clean` | when, and on which code (`-dirty` and `false` if `src/`, `pyproject.toml` or `uv.lock` had uncommitted changes) |
| `datasets` | name, version (hash), path, purpose, label source, size |
| `corpus` | snapshot id, corpus id, features id, coverage, embedding model, vocabulary version, weights |
| `configuration` | systems or rankings, k, model names, weights, budget |
| `counts` | examples, scored, excluded (e.g. a query with no relevant job), failed (e.g. a profile that can't be scored) |
| `metric_definitions` | one sentence per metric |
| `aggregate`, `examples` | the scores, and one row per query, profile, posting or scenario |
| `latency_ms`, `usage` | measured times; tokens and estimated cost for live suites |
| `label_provenance`, `limitations` | copied from the registry, plus suite-specific ones |
| `seed` | the bootstrap seed |

A value that wasn't measured is `null`, never 0.

## Dataset inventory

Machine-readable: [evals/data/registry.json](../evals/data/registry.json). A version is the
first 12 characters of the file's SHA-256.

| Dataset | Purpose | Labels | Size | Exposure and limits |
|---|---|---|---|---|
| `search_queries` | preliminary evaluation | none | 44 queries | q01–q30 from the original project; the hybrid default and the model choice were made on it |
| `search_labels` | preliminary evaluation | AI | 566 postings over 44 queries | pooled top 10 of every system, shuffled and blind; graded from titles; includes 25 reserved postings |
| `search_labels_multilingual_extra` | preliminary evaluation | AI | 174 postings | **not blind**; includes 6 reserved postings, 4 of them not in `search_labels` |
| `recommendation_profiles` | preliminary evaluation | none (synthetic) | 10 invented candidates | used for every recommendation run since 4B |
| `recommendation_labels_ai` | preliminary evaluation | AI | 270 judgements of 199 postings | only jobs some system put in its top 10; place and level are also ranking features; drives **simulated** saves and dismissals; kept unchanged as the 4B record |
| `recommendation_labels_ai_v2` | preliminary evaluation | AI | 279 judgements | v1 plus 9 blind judgements the backfill made necessary; the `recommendations` suite now uses it |
| `search_benchmark_queries` | development + **final** evaluation | none | 80 queries | q01–q44 development (Phase 3); q45–q80 final, written before any 7B result; kind and language tags |
| `search_labels_7b_ai` | development + final evaluation | AI | 743 pairs over 60 queries | blind, pooled top 10 of 8 methods, title + excerpt; reserved postings excluded |
| `recommendation_benchmark_profiles` | development + **final** evaluation | none (synthetic) | 25 invented candidates | 10 development (the 4B ones), 15 final |
| `recommendation_labels_7b_ai` | development + final evaluation | AI | 530 judgements | blind; role, place, pay, level and skills recorded separately |
| `extraction_labels_first_check` | development | AI | 5 postings | used while writing the prompt |
| `extraction_pilot_sample` | development | none | 40 postings | rules, prompt and vocabulary changed after reading them |
| `extraction_pilot_labels_ai` | development | AI | 20 postings | same assistant as the review below |
| `extraction_pilot_labels_automated_review` | development | automated review | 20 postings | a quote for every value; **not independent** of the AI labels |
| `extraction_backfill_plan` | tuning | none | 200 postings | unmatched names feed vocabulary proposals |
| `extraction_holdout` | **final evaluation** | none yet | 60 postings | unseen by extraction, prompt and vocabulary work; **not** unseen by the whole project (see below) |
| `query_understanding_cases` | regression | AI | 8 cases | live smoke test |
| `skill_candidates` | tuning | automated review | 110 proposals | 83 accepted, 8 rejected, 19 deferred to Phase 7 |
| `skill_mentions_classified` | tuning | AI | 487 names | input to the proposals |
| `agent_scenarios` | preliminary evaluation | none | 9 conversations | in code; needs the live model |

**Label sources** the registry distinguishes:

| Source | Meaning | Count so far |
|---|---|---|
| `ai` | AI-generated | most sets |
| `automated_review` | a second pass by the same assistant | 2 sets |
| `independent_model` | a model that didn't build the system | none yet |
| `human` | reviewed by a person | none yet |

**Subjects** distinguish:

- synthetic profiles;
- simulated interactions (the recommendation eval's saves);
- real consented interactions: **none exist**.

**The reserved 60 postings.** No extraction, prompt or vocabulary work has used them, but:

- whole-index counts (title levels, contract types, truncation) included them;
- **29** were graded for search from their titles: 25 in `search_labels` and 4 more only in
  `search_labels_multilingual_extra`. Earlier docs said 25. The audit found the other 4.

## Leakage checks

- `registry.overlaps` runs in the `datasets` suite and in the tests. It fails if:
  - a final-evaluation set shares a posting with a development or tuning set;
  - its overlap with any other set grows beyond what the registry documents (25 and 6 today).
- `registry.check_use` refuses the holdout for prompt, extraction rules, vocabulary, tuning
  and development work.
- `backfill`, `ingest sync` and `ingest extract` already refuse to extract the holdout
  (since 2B).
- `registry.verify` catches a dataset file edited without `registry bump`, and a run with
  `--dataset NAME@VERSION` refuses a different file.

## Snapshots: corpus versus features

The database changes whenever ingestion or the backfill runs. A snapshot
(`evals/snapshots/<corpus>-<features>.json`, about 170 KB) stores, for each visible active job:

- its public key;
- the first 16 characters of its content hash and of its extraction hash;
- whether it has an embedding, and whether it has skills.

It also stores the embedding model, the vocabulary version, the weights and the rerank model.
**No posting text and no personal data.**

- **corpus id:** the jobs and their text. If it differs, documents were added, removed or
  changed, and scores can't be compared directly.
- **features id:** extraction, embeddings, vocabulary and weights. A before/after coverage
  experiment keeps the corpus id and lets only this one change.

Snapshots identify state; they don't restore it. Restoring old extraction values would
overwrite the live database.

**Why it matters, seen on 2026-12-22.** The recommendation suite reported *no metrics*:

- 3 profiles now rank one job each that nobody judged;
- the corpus text is the same as in 4B (dataset `3d5e481a0432`), but 28 more postings were
  extracted since, and new skills moved a job into the top 10;
- the result ([recommendations_20261222_070547](../evals/results/recommendations_20261222_070547_dd1ef12-dirty.md))
  lists the missing judgements instead of scoring them as 0 or dropping the profiles.

## Metrics and how they treat edge cases

Code: [evals/metrics.py](../src/jobmatch_ai/evals/metrics.py) (tests with hand-worked values in
`tests/test_eval_metrics.py`) and [evals/compare.py](../src/jobmatch_ai/evals/compare.py).

| Metric | Definition | Duplicates | Zero relevant | Unjudged |
|---|---|---|---|---|
| Precision@k | relevant in top k / k | count once | 0.0 (a real outcome) | not relevant |
| Recall@k | relevant in top k / all relevant | count once | None (not scorable) | not relevant |
| MRR | 1 / rank of first relevant, averaged | count once | None | not relevant |
| NDCG@k | DCG / ideal DCG, gain 2^grade − 1, discount log2(rank + 1) | count once | None | 0, or dropped with `judged_only=True` |
| `unjudged_at_k` | share of top k without a label | count once | — | what it reports |
| `distinct_share` | different items / items shown over all lists | — | — | — |
| `catalogue_coverage` | items shown at least once / catalogue size | — | — | — |
| `distinct_groups` | different companies in one list | — | — | an item without a company is its own |
| `set_scores` | precision, recall and F1 of predicted against labelled sets | sets | recall None if nothing expected | — |
| `field_rates` | accuracy, missing rate, unsupported rate over judged fields | — | None if nothing judged | skipped fields aren't counted |
| `rate` | share of rows where a check is true | — | — | `None` rows (check doesn't apply) are skipped |
| `percentile` | nearest rank, always a measured value | — | None if empty | — |
| `cohen_kappa` | agreement beyond chance between two annotators | — | None if undefined | — |

More rules:

- **Excluded items:** `ndcg_at_k(exclude=...)` removes ids (jobs the user already saved) from
  the ranking *and* from the ideal order.
- **Unscorable queries:** `mean` skips `None`, so a query without any relevant job is
  excluded and counted as excluded in the result.
- **Agent rates:** task completion, tool selection, target and arguments, database state,
  unauthorized-action rate and the share of answers that passed grounding. They are computed
  from the per-scenario `checks` that `agent_eval` now records.

**Comparisons (`compare.paired`):**

- Uses only units both systems could score, and counts the rest as left out.
- Reports the absolute difference, the relative difference (only when the baseline mean is
  positive), wins, ties and losses, and a 95% percentile-bootstrap interval that resamples
  **units** (queries, candidates, postings, conversations), never single judgements.
- Marks results with fewer than 20 units as too few.
- `by_subgroup` repeats the comparison per query kind or profile type; `failures` counts
  failure categories.
- No significance claims: an interval that excludes 0 is reported as such, at that sample
  size, with those labels.

## Annotation

`annotate page KIND` writes a self-contained page and its task file to `evals/review/`.
Git ignores that folder, because the pages contain job text.

**Kinds:**

- `search`: the same query–job pairs as the AI labels, so agreement can be measured;
- `candidate`: candidate–job pairs;
- `extraction`: field values, pilot postings only;
- `skills`: required, preferred or not asked for;
- `agent`: an answer and its tool calls, from a saved live run.

**The page:**

- shows the evidence only: no system name, rank, model output or earlier label, and the order
  is shuffled with a seed;
- for each item takes a grade, "not sure", "leave unjudged", an evidence quote and an
  optional disagreement reason;
- allows going back and editing (edits are marked);
- keeps work in the browser between reloads;
- exports JSON with the annotator's name;
- works offline, with a content security policy, and inserts posting text as text, never as
  HTML.

**The import:**

- `annotate import TASK EXPORT` checks that the export belongs to that task, that it has an
  annotator, and that every value is on the scale;
- it writes `evals/data/labels_human/<kind>_<annotator>_<time>.json` with
  `labels_by: "human"`, `blind: true` and timestamps, and never merges into an AI label file.

**No human labels exist yet.** The flow was tested end to end in a browser with a test name;
that file went to a scratch folder, not into the repository.

## Leakage and fairness audit (Phase 7A)

| Problem from earlier phases | Status | Safeguard | Next |
|---|---|---|---|
| The original recommendation eval removed saved jobs from the ranking but not from the ideal order | fixed in 4B (`role_left`, `fit_left`) | `ndcg_at_k(exclude=...)` with a test that the wrong way scores lower | use `exclude` in 7B |
| Multilingual retrieval first counted unjudged results as wrong | fixed in Phase 3 with extra labels, which are not blind | `unjudged@10` in every search result; `judged_only` NDCG as a sensitivity check | blind human judgements in 7B |
| Recommendation labels favour place and level, which are ranking features | open | stated in the registry and in every result's limitations; the `role` grade reported beside `fit` | human labels on kind of work; report both grades (7B) |
| Extraction rules and vocabulary changed after reading the pilot | open by design | pilot sets are `development`; the holdout is checked disjoint | score the holdout once, after freezing (7C) |
| Both automated extraction label sets come from the same assistant | open | registry: `automated_review`, "not independent" | human or independent-model labels and kappa (7C) |
| Agent scenarios passed with the wrong job | fixed in 6C | exact-job, argument and database checks; per-scenario `checks` | 25+ tasks, repeated runs (7C) |
| Rankings changed since labelling (new) | found in 7A | the runner reports missing judgements instead of scores | judge the missing jobs, then compare under a fixed snapshot (7B) |
| 4 more reserved postings graded for search than documented (new) | found in 7A | overlap check with documented counts | — |

## Phase 7 protocols

Written before any Phase 7B or 7C run. Changes to a protocol are recorded with a date and a
reason before the run they affect.

### 7B: search and recommendation benchmarks

1. **Freeze.**
   - Save a snapshot and record its id. Every 7B run uses `--snapshot` with that id.
   - Keep BGE-small, hybrid as default, reranking off, the 204 skills and the current weights.
   - No weight changes during 7B.
2. **Queries:** at least 60, written before results are seen.
   - The 44 existing ones, plus at least 16 new ones that cover German and cross-language
     needs, ambiguous words and skill queries.
   - Tag each with its kind and language for subgroup analysis.
3. **Pools:**
   - Take the top 10 of full-text, vector, hybrid and reranked search, shuffled and blind.
   - Judge them with the annotation page; a person judges a stated share (target: all of
     them).
   - Report `unjudged@10` (it must be 0 for headline numbers) and kappa between the person
     and the AI labels.
4. **Profiles:** at least 25 invented profiles covering more fields, levels and places,
   including profiles without stated preferences. Candidate–job pairs are judged blind on kind
   of work, place and level separately.
5. **Comparisons:**
   - Search: full-text, vector, hybrid and reranked.
   - Recommendations: the vector baseline, weighted, and personalised (simulated feedback,
     labelled as simulated).
   - All paired per query or profile with bootstrap intervals.
   - Report `role` and `fit` grades, coverage, companies per list and latency (median and
     p95).
6. **Missing metadata:** mask seniority, place, salary and skills one at a time (the existing
   masking code) and report the change against the full data.
7. **Before/after coverage:**
   - Run the recommendation suite at snapshot A, run more backfill batches within quota, then
     run at snapshot B with `--allow-feature-changes`.
   - Same jobs, profiles, labels and weights. Judge any newly ranked jobs before scoring.
   - Report both snapshots' coverage beside the scores.
8. **Ablations:** remove one feature at a time with the weights renormalised (existing
   `ABLATIONS`). Report it as a description, not as tuning.
9. **Reporting:**
   - Negative and null results are kept.
   - Subgroups are a map, not results.
   - No claim of significance from fewer than 20 units.

### 7C: extraction and agent evaluations

1. **Extraction:**
   - Freeze the prompt, rules and vocabulary (record `PROMPT_VERSION` and the vocabulary
     version).
   - Extract the 60 reserved postings once.
   - A person labels them blind with the `extraction` and `skills` pages.
   - Report field accuracy, missing and unsupported rates, and skill precision, recall and F1
     with intervals over postings.
   - Report pilot scores beside them only as the optimistic reference.
   - If anything is changed afterwards, a new reserved set is needed.
2. **Agent tasks:** at least 25 substantial scenarios, written before running, each with the
   exact expected tool, arguments, target job and database state:
   - search with and without constraints;
   - multi-turn references;
   - saves, dismissals, preferences and memories;
   - ambiguous and unsupported requests;
   - provider failure after a write.
3. **Runs:**
   - Each scenario runs at least 3 times on the live model, within quota: about 25 × 3 × 2
     requests, so spread over days and never below the backfill's reserve.
   - Report rates per check with intervals over scenarios, and latency, tokens and cost from
     the recorded usage.
4. **Judging answers:**
   - A person grades the answers with the `agent` page.
   - An independent model may be added only if it differs from the one that built the system.
     It is labelled `independent_model` and compared with the person by kappa.
5. **Prompt injection:**
   - Synthetic hostile postings, résumés and memories, as in the deterministic tests but
     against the real model.
   - Report how often the model *tries* a forbidden action (from the trace) separately from
     how often one *happens* (from the database; expected 0).
6. **Provider failures:** a simulated outage after a write, as in `provider_failure`; the
   confirmation must come from the database.

#### 7C as implemented (2026-12-22)

Deviations from the plan above, stated before any final run:

- The holdout labels are by an AI assistant, written blind after the freeze, not by a person
  (no human labels exist). The `extraction` and `skills` pages can still produce a human set
  for an agreement figure.
- No independent judge model: deterministic checks decide pass/fail (see
  [the report](experiments/phase-7c-report.md)).

Commands:

```
uv run python -m jobmatch_ai.evals.extraction_final freeze|check|sheet|status
uv run python -m jobmatch_ai.evals.extraction_final run --max-requests 70 --reserve 10
uv run python -m jobmatch_ai.evals.run --suite extraction_final   # scores saved answers
uv run python -m jobmatch_ai.evals.agent_bench prepare|scripted|status|report
uv run python -m jobmatch_ai.evals.agent_bench run --split final --repeats 3 --max-requests 80
uv run python -m jobmatch_ai.evals.charts_7c [--extraction RESULT.json]
uv run python -m jobmatch_ai.evals.phase7c_final   # intervals, post-hoc views, failure analysis
```

`extraction_final` is the only suite allowed to read a `final_evaluation` dataset, and it is
left out of `--deterministic`, so a routine run never touches the held-out set. Results and
status: [docs/experiments/phase-7c-report.md](experiments/phase-7c-report.md).

#### 7C results (2026-12-24)

Both runs complete (60 postings, 84 agent runs). Official, frozen evaluator: extraction meets
all 7 thresholds on the 33 postings it scored; the agent passed 75 of 84 runs, with 0
unrequested changes. Three evaluator defects were found afterwards: a skipped field dropped the
whole posting; two expected replies contained "##"; the unknown-job-number count ignored the
user's message. `phase7c_final` reports a separately labelled post-hoc view for each (60
postings, still 7 of 7; 81 of 84 runs) and never changes the official numbers. Intervals
resample postings or scenarios, not individual skills or repeated runs. Details and links:
[the report](experiments/phase-7c-report.md#at-a-glance).

### 7D: regression checks and CI

1. **CI:** run `evals.run --deterministic` against the test database with a fake embedder and
   fixed fixtures (no model download, no network), plus `registry check`.
2. **Thresholds:** fail only on things that should never change without a decision:
   - registry or leakage problems;
   - a metric falling more than a margin below the stored baseline, with the margin set from
     the spread of the bootstrap intervals, not chosen to pass.
3. **Reporting:** every published figure links a saved `result-v1` file and its snapshot id.

## Phase 7B results (2026-12-22, snapshot `ac6aa4ed1f2a-f30d444a41df`)

See [the Phase 7B report](experiments/phase-7b-report.md) for the search and recommendation
benchmarks, ablations, masking, the before/after-backfill comparison and simulated
personalisation.

- **Suites:** `search_benchmark` and `recommendation_benchmark`. The second takes
  `--features-before <snapshot id>` to compare against frozen extracted features.
- **Freezing features:** `python -m jobmatch_ai.evals.snapshot freeze` writes
  `evals/snapshots/features_<id>.json`.
- **Re-run of the 4B suite:** the `recommendations` suite with the v2 labels (0 unjudged) gives
  weighted NDCG@10 fit 0.659, role 0.639; vector 0.332 and 0.781.
- **Markdown reports** now leave out per-unit `_rows`. They stay in the JSON.

### Deviations from the 7B protocol

- No person has judged labels yet. An audit sample is prepared with
  `annotate page search|candidate --focus 7b`.
- The before/after comparison restores frozen features inside one rolled-back run instead of
  two snapshots.

## Results so far through the runner (2026-12-22, snapshot `ac6aa4ed1f2a-40644c39effb`)

| Suite | Result |
|---|---|
| search | NDCG@10: full-text 0.509, vector 0.626, hybrid 0.681. Same as Phase 3 to the third decimal, and the same intervals (hybrid − vector +0.055 [−0.003, +0.119]). `unjudged@10` 0, labels lost 0 |
| extraction (first AI labels) | skills F1 0.885 after grounding; required-skill precision 0.77, recall 0.85; same as the post-vocabulary pilot figures |
| recommendations | **no metrics:** 3 profiles need one new judgement each (see above) |
| datasets | no problems |
| coverage | 1,212 jobs, 68 extracted, 63 with skills |

All labels behind these numbers are AI-made and unreviewed by people.
