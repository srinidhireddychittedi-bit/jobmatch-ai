# Phase 7B report: search and recommendation experiments

Date: 2026-12-22. All numbers below come from three saved runs. Every run was made with
uncommitted Phase 7B code on top of commit `7fc2a47`. The ideas are explained in
[the learning guide](../learning/phase-7b-experiments.md).

| Run | File (`evals/results/`) |
|---|---|
| Search benchmark | `search_benchmark_20261222_101643_7fc2a47-dirty.json` |
| Recommendation benchmark | `recommendation_benchmark_20261222_102207_7fc2a47-dirty.json` |
| Phase 4B suite, re-run on v2 labels | `recommendations_20261222_101851_7fc2a47-dirty.json` |
| Extraction backfill (35 postings) | `extraction_backfill_20261222_091440_7fc2a47-dirty.json` |

**Every label in this report was made by an AI assistant (Claude), blind to the system that
ranked the job. No person has reviewed them.** The results measure agreement with that
assistant's judgement and are preliminary until a human audit (below) is done.

## 1. Setup

### Frozen state

| Item | Value |
|---|---|
| Corpus snapshot | `ac6aa4ed1f2a-f30d444a41df` (1,212 jobs; every run used `--snapshot`) |
| Features before backfill | `features_ac6aa4ed1f2a-40644c39effb.json`: 68 postings extracted |
| Features after backfill | `features_ac6aa4ed1f2a-f30d444a41df.json`: 103 extracted, 92 with skills |
| Embedding | BAAI/bge-small-en-v1.5, unchanged |
| Search default | hybrid, RRF k = 60, reranking off |
| Weights | semantic 0.50, required 0.15, location 0.12, seniority 0.10, preferred 0.05, salary 0.05, freshness 0.03 (unchanged) |
| Vocabulary | 204 skills, unchanged |
| Reserved postings | the 60 extraction-holdout postings are excluded from every pool and ranking |
| Time | `now` fixed at 2026-12-22 12:00 UTC for freshness |

`snapshot.unchanged` wrapped every run and would have refused to save a result if extracted
features had changed during it. The feature snapshots hold no descriptions: only ids, hashes,
extracted columns and skills.

### Datasets (registry versions)

| Dataset | Version | Size | Labelled by |
|---|---|---|---|
| `search_benchmark_queries` | `a435f8f55bf1` | 80 queries: 44 development (Phase 3), 36 final | written by the assistant before any 7B result |
| `search_labels` (Phase 3) | unchanged | 44 queries, 1,026 pairs | AI, from titles |
| `search_labels_7b_ai` | `63ac09f05a69` | 60 queries, 743 new pairs | AI, blind, from title + excerpt |
| `recommendation_benchmark_profiles` | `ddc30fdca095` | 25 synthetic profiles: 10 development, 15 final | invented, marked synthetic |
| `recommendation_labels_ai_v2` | `5e06fc4dfc72` | 10 profiles, 279 pairs (v1 + 9 new) | AI |
| `recommendation_labels_7b_ai` | `4d424ef4968b` | 25 profiles, 530 pairs (5 facts each) | AI, blind, from title + excerpt |

The historical `recommendation_labels_ai.json` (v1) was not modified. The 9 judgements the
backfill made necessary were added to a new version, v2. Phase 3 grades take precedence where
both files judge the same pair.

**Final query kinds (36):** exact title 4, paraphrase 4, skill 4, multiple constraints 4,
multilingual 4 (German, French), ambiguous 3, few or none 3, location 2, salary 2, seniority 2,
remote 2, hard negative 2.

**Final profiles (15):** account executive, junior data analyst, SAP consultant, recruiter,
Munich marketing manager, remote SRE, AI engineer, network engineer, FP&A manager, remote
support, a profile with only a title, Kotlin backend, Werkstudent, junior security analyst, and
a UX career changer.

### Pooling and judging

- **Search.** Top 10 of each of the 8 methods compared, per query. Pairs already graded in
  Phase 3 were not re-judged. 743 new pairs on 540 postings, judged blind.
- **Recommendations.** Stage 1: top 10 of every system list, ablation and masking run, per
  profile (482 pairs). Stage 2: the personalised lists (48 more pairs).
- **Judging.** Judging sheets showed opaque ids, titles, metadata and excerpts (search 250 +
  200 characters, candidates 300 + 350 characters of cue sentences). They never showed which
  system found a job.
- **Coverage.** `unjudged@10` is 0 for every headline list.
- **Pooling bias.** A relevant posting that no method placed in its top 10 was never judged
  and counts as not relevant. Recall is relative to the pool.

### Commands

```bash
export JOBMATCH_TEST_DATABASE_URL=postgresql+psycopg://jobmatch:jobmatch@localhost:5432/jobmatch_test
uv run python -m jobmatch_ai.evals.snapshot freeze                     # features_<id>.json
uv run python -m jobmatch_ai.evals.search_benchmark pool --out evals/review/search_pool.json
uv run python -m jobmatch_ai.evals.judging sheet search evals/review/search_pool.json srch
uv run python -m jobmatch_ai.evals.judging merge search srch evals/review/srch_answers.txt
uv run python -m jobmatch_ai.evals.recommendation_benchmark pool --out evals/review/rec_pool1.json --stage 1
uv run python -m jobmatch_ai.evals.recommendation_benchmark pool --out evals/review/rec_pool2.json --stage 2
uv run python -m jobmatch_ai.evals.registry bump search_labels_7b_ai      # and the other new files
uv run python -m jobmatch_ai.evals.registry check
uv run python -m jobmatch_ai.evals.run --suite search_benchmark --snapshot ac6aa4ed1f2a-f30d444a41df
uv run python -m jobmatch_ai.evals.run --suite recommendation_benchmark \
    --snapshot ac6aa4ed1f2a-f30d444a41df --features-before ac6aa4ed1f2a-40644c39effb
uv run python -m jobmatch_ai.evals.run --suite recommendations --snapshot ac6aa4ed1f2a-f30d444a41df
uv run python -m jobmatch_ai.evals.charts \
    evals/results/search_benchmark_20261222_101643_7fc2a47-dirty.json \
    evals/results/recommendation_benchmark_20261222_102207_7fc2a47-dirty.json
```

Rerunning gives the same rankings and metrics, because every random choice uses a fixed seed
and bootstrap resampling uses seed 0 with 10,000 rounds. Latency will differ.

## 2. Search

73 of 80 queries had at least one relevant judged posting and were scored. The other 7 have
nothing relevant in the pool, so NDCG is undefined for them. They are excluded, not scored 0:
"working with pythons", "salesforce administrator", and the five hard-negative and few-or-none
queries (security guard, data entry clerk, veterinarian, airline pilot, marine biologist).
Final: 30 scored queries; development: 43.

### Methods (NDCG@10, P@10 at grade 2, R@10, MRR)

| Method | Dev NDCG@10 | Final NDCG@5 | Final NDCG@10 | Final P@10 | Final R@10 | Final MRR |
|---|---|---|---|---|---|---|
| full text | 0.497 | 0.523 | 0.522 | 0.280 | 0.399 | 0.723 |
| vector | 0.610 | 0.583 | 0.622 | 0.257 | 0.565 | 0.663 |
| **hybrid (default)** | 0.660 | **0.720** | **0.746** | 0.300 | **0.636** | 0.845 |
| hybrid + rerank | 0.650 | 0.596 | 0.670 | **0.323** | 0.587 | 0.787 |
| hybrid, RRF k = 10 | **0.664** | 0.710 | 0.740 | 0.303 | 0.632 | **0.867** |
| hybrid, k = 30 | 0.661 | 0.713 | 0.745 | 0.303 | 0.634 | 0.845 |
| hybrid, k = 100 | 0.660 | 0.720 | 0.746 | 0.300 | 0.636 | 0.845 |
| hybrid, lexical gate | 0.560 | 0.696 | 0.681 | 0.287 | 0.534 | 0.843 |

### Confirmatory comparisons on the final split (paired bootstrap, 30 queries)

| Comparison | NDCG@10 difference | 95% interval | wins / ties / losses | Top-3 share of gain |
|---|---|---|---|---|
| hybrid − vector | **+0.125** | [+0.049, +0.210] | 18 / 7 / 5 | 55% |
| hybrid − full text | **+0.224** | [+0.135, +0.320] | 22 / 4 / 4 | 35% |
| hybrid + rerank − hybrid | −0.076 | [−0.202, +0.039] | 13 / 2 / 15 | n/a (loss) |
| k = 10 − hybrid (chosen on development) | −0.007 | [−0.038, +0.021] | 6 / 16 / 8 | n/a (loss) |

- **Hybrid beats both single retrievers on queries never seen before.** This confirms the
  Phase 3 default. Over half of the gain over vector comes from three queries (q69 "swift" is
  the largest), so the gain is real but concentrated.
- **Reranking did not help.** Its mean is lower, the interval includes zero, and it is
  hundreds of times slower.
- **The best RRF variant on development (k = 10, +0.004 there) gave nothing on final.** That is
  the expected result when a tiny development lead is mostly noise. The default k = 60 stays.
- **The lexical gate** (hybrid only over postings that match a query word) was clearly worse on
  development (−0.101 [−0.164, −0.046]) and wasn't promoted.

### Subgroups (all 73 scored queries, exploratory)

| Subgroup | n | hybrid − vector | hybrid − full text | rerank − hybrid |
|---|---|---|---|---|
| English | 64 | +0.076 [+0.026, +0.129] | +0.176 [+0.119, +0.237] | −0.033 [−0.100, +0.029] |
| German | 8 | +0.131 [+0.015, +0.297] | +0.233 [+0.156, +0.317] | −0.007 [−0.066, +0.055] |
| ambiguous | 8 | +0.270 [+0.081, +0.472] | +0.248 [+0.057, +0.469] | **−0.342** [−0.613, −0.080] |
| exact title | 4 | −0.033 [−0.119, +0.031] | +0.015 [−0.011, +0.042] | +0.065 [+0.007, +0.163] |
| paraphrase | 4 | +0.036 [−0.135, +0.164] | +0.190 [+0.076, +0.352] | +0.187 [+0.006, +0.369] |
| skill | 3 | +0.345 [+0.109, +0.623] | +0.220 [+0.085, +0.389] | −0.341 [−0.645, −0.049] |

Each of these subgroups has fewer than 20 queries, so every interval here is rough.

- Hybrid helps German queries at least as much as English ones. The English-only embedding
  model is partly rescued by the full-text side.
- Reranking hurts ambiguous and short skill queries such as "agent", "architect" and "kotlin".
  It helps exact titles and paraphrases. This matches the Phase 3 finding that the
  cross-encoder over-reads company names and topical words.
- The one French query, "ingénieur commercial", can't support any conclusion.

### Filters (12 final queries with structured constraints)

- **Parser.** The rule parser read every constraint in 10 of 12 queries. It missed the
  seniority in "head of sales" and "entry level data analyst".
- **With the intended filters,** hybrid returned only postings known to meet the location,
  seniority and remote constraints (share 1.0 in every case).
- **Salary.** Under salary floors only 0–10% of the results are *known* to meet the floor
  ("data scientist in Munich over 70k": 0.0; "engineer salary over 100k": 0.1). The production
  filter deliberately keeps postings with no stated salary, and 74% of postings state none.
  This is a design trade-off, not a filter bug. A stricter "only stated salaries" option
  would be a product decision.

### Latency (240 calls per method, warm, local, single user)

| Method | median | p95 |
|---|---|---|
| full text | 9 ms | 20 ms |
| vector | 31 ms | 55 ms |
| hybrid | 37 ms | 65 ms |
| hybrid + rerank | 10,369 ms | 11,877 ms |

Phase 3 measured about 3.9 s for reranking on the same laptop. This run's 10.4 s shows how much
CPU-bound cross-encoder timing varies with machine load. Either figure rules reranking out as a
default.

## 3. Recommendations

### Main comparison (NDCG@10 by kind of relevance)

| System | Final role (A) | Final practical (B) | Final qualified (C) | All-25 role | All-25 practical | All-25 qualified |
|---|---|---|---|---|---|---|
| vector | **0.821** | 0.461 | 0.654 | **0.802** | 0.416 | **0.660** |
| original formula | 0.684 | 0.495 | 0.612 | 0.665 | 0.496 | 0.577 |
| weighted (production) | 0.753 | **0.650** | **0.677** | 0.705 | **0.636** | 0.617 |

Confirmatory comparisons, final split (15 profiles, paired bootstrap):

| Comparison | role | practical | qualified |
|---|---|---|---|
| weighted − vector | −0.068 [−0.121, −0.003] | **+0.189** [+0.096, +0.286] | +0.023 [−0.048, +0.110] |
| weighted − original | +0.069 [+0.001, +0.139] | **+0.155** [+0.069, +0.255] | +0.065 [−0.025, +0.155] |

15 is below the 20-unit threshold, so `too_few_units` is set. Over all 25 profiles (≥ 20) the
pattern is the same: weighted − vector is −0.097 [−0.137, −0.052] on role and +0.220
[+0.139, +0.299] on practical.

**There is no universal winner.** Vector similarity puts the most relevant *kinds of work* at
the top. The weighted formula gives up some of that to show jobs the person could practically
take. Both differences hold on unseen profiles.

### Why location/seniority and work relevance pull apart

Facts about the top 10, averaged over all 25 profiles:

| System | other profession | place known bad | level off | skills "no" |
|---|---|---|---|---|
| vector | 14% | **62%** | 13% | 10% |
| original formula | 28% | 46% | 10% | 17% |
| weighted | 25% | **29%** | 10% | 16% |

Vector similarity fills the top 10 with the right kind of job in the wrong place. The location
feature (weight 0.12) swaps some of those for jobs in the right place but a neighbouring
profession. The ablation confirms it: removing location raises role NDCG by +0.119 and lowers
practical NDCG by −0.206.

### Ablations (all 25 profiles, difference from weighted, exploratory)

| Removed / kept | role | practical | qualified |
|---|---|---|---|
| without semantic | −0.502 [−0.561, −0.445] | −0.370 [−0.475, −0.262] | −0.447 [−0.523, −0.370] |
| without location | +0.119 [+0.084, +0.155] | −0.206 [−0.275, −0.139] | +0.120 [+0.065, +0.177] |
| without seniority | +0.003 [−0.030, +0.031] | −0.022 [−0.080, +0.024] | −0.048 [−0.092, −0.010] |
| without required skills | −0.005 [−0.024, +0.016] | −0.010 [−0.043, +0.021] | +0.002 [−0.019, +0.024] |
| without preferred skills | +0.000 | −0.003 | −0.003 |
| without salary | +0.002 | −0.003 | +0.003 |
| without freshness | +0.002 | +0.001 | −0.000 |
| similarity only | +0.095 [+0.050, +0.134] | −0.226 [−0.302, −0.149] | +0.042 [−0.027, +0.103] |
| similarity + skills | +0.097 | −0.214 | +0.029 |
| similarity + preferences | −0.008 | −0.022 | −0.052 [−0.106, −0.006] |
| similarity + skills + level | +0.118 | −0.204 | +0.118 |

Removing a feature rescales the remaining weights to sum to 1.

- **Semantic similarity does most of the work.**
- **Location sets the role/practical trade-off.**
- **Seniority mostly protects grade C** (qualification).
- **Skills, salary and freshness hardly change anything.** With skills on only 92 of 1,212
  postings and salaries on about a quarter, those features are rarely present to make a
  difference.

These are properties of a hand-set formula against AI labels, not learned feature
importances.

### Unknown values

| Strategy (all 25) | role | practical | qualified |
|---|---|---|---|
| production (neutral 0.5, typical skills) | 0.705 | 0.636 | 0.617 |
| unknown = 0 | −0.033 [−0.074, +0.007] | −0.039 [−0.096, +0.012] | −0.011 |
| unknown left out, weights renormalised | −0.001 [−0.022, +0.022] | −0.019 [−0.064, +0.021] | −0.005 |

Neither alternative beats the production treatment. Only `fit` (unknown = 0: −0.066
[−0.124, −0.013]) shows a difference whose interval excludes zero.

### Diversity and latency

| System | catalogue coverage | distinct share | companies in top 10 |
|---|---|---|---|
| vector | 15.8% | 0.768 | 8.48 |
| original formula | 14.6% | 0.708 | 9.00 |
| weighted | 15.5% | 0.752 | 9.00 |

Catalogue coverage is the share of all jobs that appear in some profile's top 10. The company
cap keeps the formula lists at 9 companies per 10 jobs.

Latency is the whole `rank_jobs` call, warm, with 75 calls per system:

| System | median | p95 |
|---|---|---|
| vector | 108 ms | 137 ms |
| weighted | 121 ms | 156 ms |
| personalised | 138 ms | 191 ms |

## 4. Missing metadata (controlled masking, exploratory)

Values that *were* known were hidden: at random (25%, 50% and 100% of the known values in each
profile's pool, 5 seeds; one draw at 100%) and concentrated (all of source jobicy, all German
postings), each against a random mask of the same size.

Production treatment, NDCG@10 practical, all 25 profiles (unmasked: 0.636):

| Field | 25% | 50% | 100% | overlap with unmasked top 10 at 100% |
|---|---|---|---|---|
| location | 0.562 | 0.512 | 0.440 | 0.628 |
| remote type | 0.612 | 0.615 | 0.562 | 0.820 |
| seniority | 0.619 | 0.603 | 0.601 | 0.838 |
| required skills | 0.637 | 0.628 | 0.626 | 0.932 |
| salary | 0.661 | 0.656 | 0.650 | 0.950 |
| preferred skills | 0.635 | 0.633 | 0.633 | 1.000 |

- **Location is the only field whose absence clearly costs practical relevance**, and the cost
  grows with the masking rate. Hiding salary *raises* practical NDCG slightly. With few stated
  salaries, the salary feature mostly reorders jobs that are fine either way.
- **Concentrated versus random.** Hiding location for every German posting (18 jobs per pool
  on average) gave 0.589 practical against 0.603 for random masks of the same size. For source
  jobicy (56 jobs) it gave 0.516 against 0.556. Missingness concentrated in one source costs a
  little more than scattered missingness. With 5 seeds and no interval on these means, this is
  a hint.
- **Comparing strategies under masking is confounded.** "unknown = 0" and "left out" also
  change how *naturally* missing values count, so they differ from production even with
  nothing masked: preferred-skills overlap is 0.776 at every rate. Compare rates within a
  strategy, not strategies against each other.

Nothing was adopted from these runs.

## 5. Extraction coverage: before and after the 200-posting backfill

The approved backfill continued with 35 postings today (`extraction_backfill_20261222_…`): 0
failures, 87,980 tokens, 35 requests. 65 requests are left today and 137 in the plan. No quota
was bought. Extracted postings rose from 68 to 103. Same corpus, profiles, labels, embeddings,
weights and eligibility. The "before" features were restored inside the run's transaction and
rolled back.

| System | lists changed (of 25) | role | practical | qualified |
|---|---|---|---|---|
| vector | 0 | +0.000 | +0.000 | +0.000 |
| original formula | 2 | +0.005 [+0.000, +0.013] | −0.000 | +0.004 |
| weighted | 5 | +0.001 [−0.008, +0.010] | −0.001 [−0.007, +0.003] | +0.003 [−0.005, +0.011] |

| Weighted, mean per profile | before | after |
|---|---|---|
| candidates | 204.9 | 207.9 |
| candidates found by the skill route | 8.4 | 13.1 |
| top-10 jobs with known skills | 9.6% | 11.2% |
| top-10 jobs explained by a matched skill | 7.6% | 8.8% |

35 more extracted postings out of 1,212 slightly widened candidate generation and explanations,
and left ranking quality unchanged within the noise. The backfill is about 52% done (103 of
200). Whether the rest is worth the quota should be judged on explanation and candidate
coverage, not on NDCG.

## 6. Personalisation (simulated histories, exploratory)

Saved and dismissed jobs were chosen from the judged pool by rule, with 3 seeds:

- **saved:** role 2 and practical;
- **dismissed:** role 0.

Those jobs were removed from both the personalised list and the control (the cold weighted
list) before scoring. A run needs at least 3 decisions. Positive feedback was possible for only
13 profiles (36 of 75 runs excluded): many profiles have fewer than 3 practical role-2 jobs.

| Condition | profiles | role | practical | qualified | overlap with cold (control) |
|---|---|---|---|---|---|
| positive | 13 | +0.034 [−0.007, +0.074] | **+0.057** [+0.011, +0.103] | −0.023 | 0.64 (0.74) |
| negative | 24 | **−0.018** [−0.029, −0.009] | +0.002 | −0.018 | 0.84 (0.86) |
| combined | 25 | **−0.052** [−0.101, −0.011] | **+0.064** [+0.009, +0.120] | **−0.081** [−0.133, −0.034] | 0.57 (0.67) |

- **Saves move lists towards practical jobs,** because the saved jobs were themselves chosen to
  be practical. The personalised lists sit slightly closer to the saved jobs' centroid (0.806
  against 0.790 for the control).
- **Dismissals of off-topic jobs slightly lower role relevance.** The affinity term pushes away
  from the dismissed region, which partly overlaps with relevant neighbours.
- **The combined condition repeats the role-versus-practical trade-off of section 3.** It isn't
  a clear improvement.
- **Personalisation changes the lists.** Overlap with cold is 0.57–0.84. It doesn't just
  re-show the earlier list.

These are simulated users acting exactly on the labels. Real users would be noisier.

## 7. Uncertainty and limitations

- **AI labels only.** The same assistant wrote the final queries and profiles and judged them.
  Shared blind spots between the writer and the judge would not show up. Inter-annotator
  agreement can't be computed yet.
- **Pooling bias.** Recall is relative to the pool. A future method's unique finds would be
  unjudged.
- **Excerpts.** Judges saw excerpts, not always the whole description.
- **Small splits.** 30 scored final queries and 15 final profiles. Subgroups of 2–12 units are
  descriptions, not results.
- **Development grade C is capped.** The 4B labels never recorded skills or pay, so grade C
  cannot reach 2 on development and P@10 for C is 0 there by construction.
- **Multiple comparisons.** 4 search and 6 recommendation comparisons are confirmatory. Others
  are exploratory, and a 95% interval excluding zero there is a hint.
- **Latency** is local, warm and single-user, and depends on machine load.
- **Synthetic profiles** don't represent real users' distribution.

### Changes to the written protocol

- **Human judging.** The protocol asked a person to judge a stated share. Nobody has yet. An
  audit sample is prepared (below), and kappa is not reported.
- **Before/after method.** The protocol planned two snapshots with `--allow-feature-changes`.
  Restoring frozen features inside one rolled-back run measures the same thing with fewer moving
  parts.

### Bugs found and fixed during the phase

- **Latency percentiles.** The benchmark code passed 0.5 and 0.95 to a function expecting
  percents, so "median" and "p95" were both the fastest call. Fixed with
  `metrics.latency_summary` and a test, and the runs were repeated. The affected results were
  deleted before anything used them.
- **German group.** The masking code compared the language detector's "German" with "de", so
  the German group was empty. Fixed with a test, and the run was repeated.
- **Report size.** Markdown reports now leave out per-unit `_rows` (JSON only). This took the
  recommendation report from 2.6 MB to 134 KB.

## 8. Human audit sample (optional)

Two blind pages, 40 items each, focus on the cases most likely to be wrong:

- **search:** pairs the AI graded 1;
- **candidates:** pairs graded role 1, or role 2 with a bad place or pay, an off level, or no
  matching skills.

```bash
uv run python -m jobmatch_ai.evals.annotate page search --focus 7b --limit 40
uv run python -m jobmatch_ai.evals.annotate page candidate --focus 7b --limit 40
# open the .html in evals/review/, export, then:
uv run python -m jobmatch_ai.evals.annotate import evals/review/annotate_<kind>_<id>.json <export.json>
```

The imported labels go to `evals/data/labels_human/` with `labels_by: "human"`. They are never
merged with the AI labels.

## 9. Evidence-based recommendations (nothing below has been changed)

1. **Keep hybrid as the default and reranking off.** Confirmed on unseen queries: +0.125
   NDCG@10 over vector. Reranking is −0.076 and 100× slower.
2. **Treat the location weight as a product decision.** It is the single lever between "right
   work" and "jobs I can take" (±0.2 NDCG). A user-visible "strict location" toggle, or
   learning it per user in Phase 9A, is better supported than retuning a global weight on AI
   labels.
3. **Don't spend effort on salary or preferred-skill features yet.** Masking and ablation show
   almost no effect, because they are rarely present.
4. **Prioritise location and remote extraction over skill extraction** if quota is limited.
   They are the fields whose absence costs the most.
5. **Run the human audit** before using these labels to train anything in Phase 9A.
6. **Collect real feedback before judging personalisation.** The simulated results reproduce
   the same trade-off, with no clear net gain.
7. **Consider an opt-in "stated salary only" filter.** Today a salary floor returns mostly
   postings with no salary.

## 10. Charts

`docs/experiments/charts/` contains each chart as SVG plus a CSV of the exact values drawn, all
read from the two benchmark results:

- `search_methods`, `search_differences`, `search_latency`;
- `recommendation_dimensions`, `recommendation_ablations_role`,
  `recommendation_ablations_practical`;
- `recommendation_diversity`, `recommendation_latency`;
- `masking_sensitivity`, `personalisation`, `extraction_coverage`.
