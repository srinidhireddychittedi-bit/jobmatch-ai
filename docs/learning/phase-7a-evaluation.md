# Phase 7A: evaluation infrastructure

The rules and commands are in [evals.md](../evals.md). This guide explains the ideas from the
beginning, with this project's data as the example.

## What changed, in one picture

```text
registry.json ──▶ which datasets, what for, who labelled them, which version (hash)
snapshot      ──▶ which jobs and which features a run saw (corpus id + features id)
evals.run     ──▶ search | recommendations | extraction | coverage | datasets   (offline)
                  agent                                                        (--live only)
              ──▶ result-v1 JSON + report, never overwritten
annotate      ──▶ blind task page ──▶ person labels ──▶ strict import ──▶ labels_human/
```

## Ground truth

Ground truth is the answer you score a system against: "job #12 is clearly relevant to
'python backend'". In this project nobody has written ground truth by hand yet. Every label so
far was made by an AI assistant. So every score so far measures *agreement with that assistant*.
It is useful for comparing systems, but it isn't accuracy as people would judge it.

## Training, validation and test sets

| Set | Used for | Here |
|---|---|---|
| training | learning parameters | none: nothing is trained |
| validation / tuning | choosing settings (weights, rules, a default mode) | the extraction pilot, the backfill plan, the search queries that chose hybrid |
| test | one honest measurement at the end | the 60 reserved extraction postings |

Choosing anything after looking at a set turns it into a tuning set. The search queries chose
hybrid as the default, so they can no longer measure that choice without bias. That is why the
registry calls them "preliminary evaluation" and records the exposure.

## Data leakage

Leakage is when information from the test set reaches the system before the test. The model or
rules then look better on the test than they will on new data.

Examples here:

- Vocabulary proposals came from the pilot postings. If a reserved posting had been among them,
  the final test would reward rules written for it. The registry check fails if the reserved
  set ever shares a posting with a tuning set.
- Weaker exposure: 29 reserved postings had their *titles* graded for search. That doesn't leak
  extraction answers, but it means "unseen" must be stated precisely: unseen by extraction work,
  not by the whole project.

## Annotation bias and agreement

**Bias:** labels inherit the judge's view.

- The recommendation labels judge place and level, which are also weighted ranking features.
  Part of the weighted ranking's lead over the vector baseline may come from being graded on its
  own criteria.
- Both extraction label sets come from the same assistant, so they share its blind spots.

**Inter-annotator agreement** measures how far two judges agree beyond chance. Cohen's kappa:

```text
kappa = (observed agreement − chance agreement) / (1 − chance agreement)
```

Worked example. Two annotators label 4 items relevant (1) or not (0):

```text
A: 1 1 0 0
B: 1 0 0 0
observed agreement = 3/4 = 0.75
P(A says 1) = 2/4,  P(B says 1) = 1/4
chance = (1/2)(1/4) + (1/2)(3/4) = 0.125 + 0.375 = 0.5
kappa  = (0.75 − 0.5) / (1 − 0.5) = 0.5
```

Raw agreement of 75% looks good, but half of it was expected by chance. Kappa is 0.5: moderate.
The annotation tool makes this possible later: people label the *same* pairs as the AI, blind,
and kappa compares them.

## Precision, recall and F1

For a set of predictions against a set of right answers:

```text
precision = right predictions / all predictions     "how much of what I said is true?"
recall    = right predictions / all right answers   "how much of the truth did I find?"
F1        = 2 · P · R / (P + R)                     harmonic mean: low if either is low
```

Worked example: the extractor found {python, sql, go}; the label says {python, sql, docker}.

```text
right = 2   precision = 2/3   recall = 2/3   F1 = 2/3
```

Edge cases matter:

- With nothing predicted, precision is undefined (None), not 1.
- If the label expects nothing, recall is undefined.
- If both are empty there is nothing to score. Calling that "perfect" would inflate averages.

**Precision@k** for ranking counts relevant items in the top k and divides by k, not by the
list's length, so a system that returns 3 results isn't rewarded for saying little.

## NDCG

NDCG rewards putting the best items first. Each result's gain is 2^grade − 1, so grade 2 gives 3
and grade 1 gives 1. Gains are divided by log2(rank + 1), so lower ranks count less.

Worked example: grades {A: 2, B: 1, C: 0}, a system ranks C, A, B.

```text
DCG   = 0/log2(2) + 3/log2(3) + 1/log2(4) = 0 + 1.893 + 0.5 = 2.393
ideal = A, B, C:  3/1 + 1/1.585 + 0 = 3.631
NDCG  = 2.393 / 3.631 = 0.659
```

**The saved-jobs trap.** If the user already saved A, the system hides it. Removing A from the
ranking but leaving it in the ideal order punishes the system for something it was right to
do. `ndcg_at_k(..., exclude={A})` removes it from both, and a test shows the wrong way scores
lower.

## MRR

The reciprocal rank is 1 / (rank of the first relevant result): 1 if it is first, 0.5 if it is
second, 0 if none appears. MRR averages it over queries. It suits "find me one good job"; NDCG
suits "show me a good list".

Example over 3 queries with the first relevant result at ranks 1, 3 and none:
(1 + 1/3 + 0) / 3 = 0.444.

## Missing relevance judgements

Nobody can judge all 1,212 jobs for every query. The project uses **pooling**: judge the top 10
of every compared system and count everything else as not relevant. That is fair between the
pooled systems. A new system that finds good jobs nobody judged would look *worse* than it is.
This happened with the multilingual model in Phase 3.

Safeguards now:

- **`unjudged@10`** in every search result shows how much the "count as 0" rule was used.
- **`judged_only=True`** computes NDCG on the judged results only (a "condensed list"), as a
  sensitivity check.
- **The recommendation suite** refuses to report a score while any compared ranking shows an
  unjudged job. On 2026-12-22 it did exactly that.

## Confidence intervals

An average over 43 queries is one sample. Another 43 queries would give a different number. A
95% bootstrap interval estimates that spread:

1. Compute the per-query difference between two systems.
2. Draw 43 queries *with replacement* from those differences, 10,000 times, and take each mean.
3. The 2.5th and 97.5th percentiles of those means bound the interval.

Example from the saved search result: hybrid − vector NDCG@10 = +0.055, interval
[−0.003, +0.119]. The interval includes 0, so the data can't show that hybrid beats vector, even
though its average is higher.

**What gets resampled matters.** The 10 jobs judged for one query depend on each other: same
query, same judge, same day. Resampling single judgements would pretend there are 430
independent observations and make the interval far too narrow. So the code resamples queries
or candidates (units). Below 20 units the comparison is flagged as too small to read.

## Reproducibility

A result can be reproduced when the code, data, settings and randomness are all fixed and
recorded:

| What | How it is recorded |
|---|---|
| code | commit hash, and whether the working tree was clean |
| datasets | version = hash of the file; `--dataset name@version` refuses another file |
| corpus | snapshot: corpus id (jobs and text) and features id (extraction, embeddings, vocabulary, weights) |
| randomness | `--seed` for the bootstrap; shuffles seeded by name |
| models | embedding and rerank model names in the result |

The test of this phase: the runner reproduced Phase 3's search scores and intervals to the third
decimal. Latency differed, because time is measured, not computed.

**Corpus change versus model improvement.** Suppose recommendation NDCG rises next week. It
could be because:

- the ranking got better;
- the backfill gave more jobs skills (features changed);
- ingestion added easy jobs (corpus changed).

Only the first is an improvement of the method. Keeping the corpus id fixed and reporting the
features id separates them.

## Fair baseline comparisons

A comparison is fair when both systems get:

- the same queries or candidates and the same labels, judged blind;
- the same corpus;
- the same effort spent on tuning.

The vector-only recommendation baseline is kept for that reason. The weighted ranking must beat
something simple, on the same profiles, with paired intervals. The `role` grade, which ignores
place and level, is reported beside `fit`. There the weighted ranking is *worse* (−0.133 in 4B),
a sign the labels and the features overlap.

## Software tests versus ML evaluation

| | Software test | ML evaluation |
|---|---|---|
| question | does the code do what it says? | how good are the outputs? |
| answer | pass or fail, every time | a number with uncertainty |
| example | `ndcg_at_k` of an ideal order is exactly 1.0 | hybrid NDCG@10 is 0.681 on 43 AI-graded queries |
| fails when | the code is wrong | the system, the labels or the sample is weak |

This phase has both: 47 new tests prove the metric code computes the formulas correctly. They
say nothing about whether the labels are right or the systems are good.

## Try it

```bash
uv run python -m jobmatch_ai.evals.run --list
uv run python -m jobmatch_ai.evals.run --deterministic --dry-run
uv run python -m jobmatch_ai.evals.run --suite search          # needs the database
uv run python -m jobmatch_ai.evals.registry check
uv run python -m jobmatch_ai.evals.snapshot save
uv run python -m jobmatch_ai.evals.annotate page search --limit 10   # then open the page
```

## Interview questions

**1. What is ground truth, and what is yours?**
The labels a system is scored against. In this project they are AI-made and unreviewed, so the
scores measure agreement with one AI judge. The annotation tool exists so people can label the
same pairs blind and we can measure how far that judge agrees with them.

**2. Explain training, validation and test sets in a project that trains nothing.**
Choices still count as fitting. The search queries chose the hybrid default, so they act as
validation data. The 60 reserved extraction postings are the test set: used once, after rules,
prompt and vocabulary are frozen.

**3. What is data leakage? Give a concrete example.**
Test information reaching the system before the test. If vocabulary proposals had come from a
reserved posting, the final extraction test would reward rules written for it. A registry check
fails if the reserved set shares any posting with a tuning set.

**4. Your reserved postings: are they unseen?**
By extraction, prompt and vocabulary work, yes. By the project, no: whole-index counts included
them, and 29 had their titles graded for search. The audit found 4 more than had been
documented, and the overlap check now fails if that number grows.

**5. Compute NDCG@3 for grades A=2, B=1, C=0 ranked C, A, B.**
DCG = 0 + 3/log2(3) + 1/log2(4) = 1.893 + 0.5 = 2.393. Ideal DCG = 3 + 1/log2(3) = 3.631. So
NDCG = 0.659.

**6. Why do you remove saved jobs from both the ranking and the ideal order?**
The system hides jobs the user already saved, which is correct. If the ideal still contains them,
the best possible score drops for reasons unrelated to quality. The original project made this
mistake; a test shows the wrong method scores lower.

**7. Precision@10 divides by 10 even if only 3 results come back. Why?**
Otherwise a system could score perfectly by returning one sure result. Dividing by k measures
what a user sees in ten slots.

**8. When is recall undefined, and what do you do?**
When the query has no relevant item. The function returns None, the query is excluded from the
average, and the result counts it as excluded. Scoring it 0 or 1 would distort the mean.

**9. How do you handle results nobody judged?**
They count as not relevant (pooling), but `unjudged@10` reports how often that happened, and a
condensed NDCG drops them as a sensitivity check. The recommendation suite refuses to score at
all while a compared ranking shows unjudged jobs.

**10. What does a 95% bootstrap interval of [−0.003, +0.119] mean?**
With these 43 queries and labels, the difference between hybrid and vector is plausibly anywhere
in that range, including zero. We keep hybrid as the default for other reasons and say it isn't
shown to be better.

**11. Why resample queries and not individual judgements?**
Judgements for one query depend on each other. Treating them as independent multiplies the
apparent sample size and makes intervals falsely narrow.

**12. What is Cohen's kappa? Compute it for A=1100, B=1000.**
Agreement beyond chance. Observed is 0.75, chance is 0.5, so kappa = 0.5. Raw agreement
overstates how much the judges agree.

**13. How do you make an evaluation reproducible when the database keeps changing?**
A snapshot records every job's key with content and extraction hashes, plus models, vocabulary
and weights. A run can require a snapshot id. The corpus id must match, and the features id may
differ only for a deliberate before/after experiment.

**14. A score improved after the backfill. Is the ranking better?**
Not necessarily. The ranking is the same; the data changed. With the corpus fixed, a gain shows
better data helps this ranking. It isn't a method improvement. If the corpus changed too,
nothing can be concluded without a diff.

**15. How do you stop a deterministic evaluation from calling a paid API by accident?**
Live suites need `--live` plus an explicit suite name. Deterministic suites run in a guard that
makes creating any LLM client, or sending HTTP to the provider, raise an error. A test checks
both, and that the guard is undone afterwards.

**16. What's the difference between a software test and an ML evaluation?**
A test checks code against a known answer and passes or fails. An evaluation estimates quality
from a sample and reports a number with uncertainty. My metric tests prove NDCG is computed
correctly; they don't make the AI labels true.

**17. Your weighted recommender beats the vector baseline by +0.327 on fit. Convinced?**
No. The labels grade place and level, which are weighted features. On the role-only grade the
weighted ranking is worse. Ten invented profiles and AI labels can't settle it, and right now the
suite can't even be rerun until three new jobs are judged.

**18. Why blind annotation?**
Seeing the system's name, rank or a previous label pulls a judge toward it (anchoring). The page
shows only the evidence, shuffled; the link back to the query and job is restored only at
import.
