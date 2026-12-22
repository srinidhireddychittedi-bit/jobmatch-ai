# Phase 7B: retrieval and recommendation experiments

Commands, numbers and file names are in the
[technical report](../experiments/phase-7b-report.md). This guide explains the ideas from the
beginning, with this project's experiments as the examples.

## What Phase 7B asked

Phase 7A built the measuring tools: dataset registry, snapshots, result format and blind
annotation. Phase 7B uses them to answer four questions honestly:

1. Which search method finds the right postings: full text, vector, hybrid or hybrid with a
   reranker?
2. Does the 7-feature weighted recommender beat plain vector similarity, and for what idea of
   "good"?
3. Which features matter, and what happens when metadata is missing?
4. Did the 200-posting extraction backfill and feedback personalisation change anything?

"Honestly" means three rules. Settings are chosen on one set of queries or profiles and
measured on another. Every number comes from a saved run. Uncertainty is reported along with
the average.

## Development and final splits

| Split | Search | Recommendations | Used for |
|---|---|---|---|
| development | q01–q44 (the Phase 3 queries) | the 10 Phase 4B profiles | looking around, choosing a variant |
| final | q45–q80 (new in 7B) | 15 new synthetic profiles | one measurement of choices made earlier |

The Phase 3 queries had already been used to choose hybrid as the default, so they are
development data now. The final queries and profiles were written before any result on them
was seen.

**Why it matters.** Suppose you try 7 search variants and keep the best on the same queries
you report. Some of its lead is luck: on those particular queries it happened to do well. On
new queries part of the lead disappears. This is called *selection bias* or the *winner's
curse*. Choosing on development and reporting on final removes it.

## Pooling: how 80 queries got labels without judging 1,200 postings each

Judging every posting for every query is impossible: 80 × 1,212 ≈ 97,000 pairs. Instead, each
method's top 10 is put into one *pool* per query, and only the pool is judged.

```text
query "kotlin"
  fulltext top 10 ─┐
  vector   top 10 ─┼─▶ union (often 15–25 postings) ─▶ judge each one 0 / 1 / 2
  hybrid   top 10 ─┤
  rerank   top 10 ─┘
```

Every method is scored only on judged postings, and each of them contributed to the pool, so
none is at a disadvantage. The cost is *pooling bias*: a relevant posting that **no** method
ranked in its top 10 is never judged, and counts as irrelevant. Recall is therefore "recall
among the postings some method found", not recall over the whole catalogue. A new method
tested later against these labels would be disadvantaged, because its unique finds would be
unjudged. That is why the result reports `unjudged@10` and a `judged_only` NDCG.

## Graded relevance and NDCG, worked by hand

Grades: 2 = clearly what was asked, 1 = partly, 0 = not.

A system returns five postings with grades `[2, 0, 1, 2, 0]`. *Discounted cumulative gain*
rewards relevant results more when they appear higher:

```text
DCG@5 = Σ (2^grade − 1) / log2(rank + 1)

rank 1: (2²−1)/log2 2 = 3/1     = 3.000
rank 2: (2⁰−1)/log2 3 = 0       = 0.000
rank 3: (2¹−1)/log2 4 = 1/2     = 0.500
rank 4: (2²−1)/log2 5 = 3/2.322 = 1.292
rank 5: 0                       = 0.000
DCG@5 = 4.792
```

The ideal order of the judged postings is `[2, 2, 1, 0, 0]`:

```text
IDCG@5 = 3/1 + 3/1.585 + 1/2 = 3 + 1.893 + 0.5 = 5.393
NDCG@5 = 4.792 / 5.393 = 0.889
```

NDCG is 1.0 when the order is perfect and drops as relevant postings slide down.

**Precision@10** is the share of the top 10 with grade 2. **Recall@10** is the share of all
grade-2 postings in the pool that reached the top 10. **MRR** is 1 / rank of the first grade-2
posting (0.5 if it is second).

## Three ideas of a good recommendation

A recommendation can be good in different ways. Phase 7B labels each candidate with five facts
and turns them into separate grades:

| Fact | Values |
|---|---|
| role | 0 / 1 / 2: is this the kind of work the person wants? |
| place | ok / bad / unknown: location and remote fit |
| pay | ok / bad / unknown: salary against the floor, same currency only |
| level | ok / off / unknown: seniority, two or more steps away is off |
| skills | ok / partial / no / unknown: the posting's requirements against the person's skills |

| Grade | Rule | Question it answers |
|---|---|---|
| A role | role | is it the right work? |
| B practical | role, but 0 if place or pay is bad | could they actually take it? |
| C qualified | role if level ok and skills ok/partial; one less if unknown; 0 if level off or skills no | would they get it? |
| fit | Phase 4B's grade | kept for comparison with 4B |

Keeping them separate is the point. A ranking can be best on A and worst on B. That is exactly
what happens here: see the report.

The 4B labels never recorded pay or skills. When they are reused, those facts are "unknown",
so on the development profiles grade C can never reach 2. Precision for C is therefore 0 there
by construction, not because the systems are bad.

## Paired bootstrap confidence intervals, worked

Two systems are scored on the same 15 profiles. For each profile, take the difference
`d = NDCG(weighted) − NDCG(vector)`. The mean difference is the effect. But with 15 profiles,
how sure is it?

The bootstrap asks: "if I had drawn a different 15 profiles from the same kind of population,
how much would the mean move?" It simulates this by resampling the 15 differences *with
replacement* 10,000 times:

```text
differences: [+0.30, +0.10, −0.05, +0.22, ...]          (15 values)
resample 1:  pick 15 at random, repeats allowed → mean +0.17
resample 2:                                     → mean +0.21
...
resample 10,000                                 → mean +0.15
sort the 10,000 means; the 2.5th and 97.5th percentiles are the 95% interval
```

*Paired* means each profile's two scores stay together. Profiles differ a lot in how easy they
are, and pairing cancels that out. The interval is much narrower than comparing two separate
averages would give.

How to read the result:

- An interval of `[+0.10, +0.29]` excludes zero: the improvement is unlikely to be luck *for
  profiles like these*.
- An interval of `[−0.05, +0.11]` contains zero: the data cannot tell. It does **not** prove
  the systems are equal.
- Fewer than 20 units gets `too_few_units: true`. The bootstrap is unreliable with tiny
  samples, so treat such intervals as rough.

## Multiple comparisons

Each 95% interval has a 5% chance of excluding zero by luck. Test 20 comparisons and you expect
about one false "win". Phase 7B handles this in two ways:

- **Exploratory and confirmatory analyses are kept apart.** A few comparisons were named before
  the final split was scored: each production method against hybrid for search, and weighted
  against vector and against the original formula for recommendations. Only those are
  confirmatory. The ablations, masking runs and subgroups are exploratory: they suggest
  questions and prove nothing.
- **Read many exploratory intervals together.** Under a Bonferroni correction, 20 comparisons
  at an overall 5% would each need about 99.75% intervals. Treat a 95% interval that barely
  excludes zero among many as a hint, not a finding.

## Ablation: what a feature contributes to a hand-set formula

The production score is a weighted sum:

```text
score = 0.50·semantic + 0.15·required + 0.12·location + 0.10·seniority
      + 0.05·preferred + 0.05·salary + 0.03·freshness
```

"Without location" removes location and rescales the other weights to sum to 1 again:

```text
remaining weight = 1 − 0.12 = 0.88
semantic → 0.50 / 0.88 = 0.568, required → 0.15 / 0.88 = 0.170, ...
```

Rescaling keeps scores on the same scale. Only the *relative* importance of what is left
changes.

**This is not feature importance in the machine-learning sense.** A trained model (Phase 9A)
learns weights from data, and its importance scores describe what the data rewards. Here the
weights were set by hand. An ablation only says how *this* hand-set formula behaves without one
term, against *these* AI labels.

## Missing data: masking experiments

Natural missingness is what really happens: 74% of postings don't state a salary. You can't
learn much from it alone, because missing postings may differ from the rest in other ways
(source, language, seniority).

*Controlled masking* hides values that **are** known, on purpose, and watches the ranking
change:

```text
for each field (location, remote, seniority, salary, required, preferred):
  for rate in 25%, 50%, 100%:
    for seed in 0..4:              # 5 random draws, so the result isn't one lucky draw
      hide that share of the known values
      rank with each strategy:
        production   unknown = neutral 0.5 (skills: typical value)
        pessimistic  unknown = 0
        renormalise  drop the feature for that job, rescale the rest
      record overlap with the unmasked list, and NDCG
```

*Concentrated* masking hides a field for one source (jobicy) or one language (German), then
compares with a random mask of the same size. This tests whether missingness that clusters in
one group hurts more than scattered missingness.

Masking is artificial. It shows sensitivity. It doesn't show what would happen if extraction
improved, and no strategy was adopted because of it.

## Personalisation with simulated histories

A real evaluation needs real users. With none, Phase 7B simulates them carefully:

- For each profile, saved or dismissed jobs are chosen from the labelled pool by rule (role 2
  and practical for "saved", role 0 for "dismissed"), using 3 seeds.
- The jobs used as feedback are **removed** from both the personalised list and the control
  before scoring. Otherwise the system would get credit for re-showing what the user already
  told it.
- The control is the cold weighted ranking with the same jobs removed.
- Conditions: positive only, negative only, combined. `personalise` needs at least 3
  decisions, so profiles with too few qualifying jobs are skipped and counted.

It also measures whether personalisation just reinforces the earlier list: overlap with the
cold top 10, and closeness to the saved jobs' centroid.

Simulated users behave according to the labels. Real users don't. The results show what the
mechanism *can* do, not what users would experience.

## Before and after the backfill: holding everything else still

To measure the effect of extracting 35 more postings, everything else must stay fixed: the
same jobs, profiles, labels, embeddings, weights and eligibility. Phase 7B does this with frozen
feature states:

```text
features_…40644c39effb.json   extracted columns + skills before the backfill (68 extracted)
features_…f30d444a41df.json   after the backfill (103 extracted)

run: rank with the live (after) features
     restore the before features inside the same transaction
     rank again
     roll back                     → the database is untouched
```

`snapshot.unchanged` also refuses to save a result if any feature changed during the run.

## Latency: median and p95

The median is the middle timing. p95 is the timing that 95% of calls beat, which shows the
slow tail users notice. The nearest-rank method returns a value that was actually measured.
Timings are local, warm-cache, single-user and in-process. They don't predict production
latency under load.

A bug found during Phase 7B: the first runs passed 0.5 and 0.95 to a function that expects
percents (50, 95), so "median" and "p95" were both the fastest call. It was noticed because the
two were identical. The fix is a single `metrics.latency_summary` helper with a test, and the
runs were repeated.

## Interview questions

1. **Why split queries into development and final?** Choosing the best of several variants on
   the same data you report inflates the score (winner's curse). The final split is measured
   once, after choices were fixed.
2. **What is pooling and what bias does it introduce?** Only the union of each method's top k
   is judged. Relevant postings no method found stay unjudged and count as irrelevant, so recall
   is relative to the pool, and methods outside the pool are disadvantaged.
3. **Why report NDCG and not only precision?** NDCG uses graded relevance and rewards putting
   the best results first. Precision@10 ignores order within the 10 and treats a 1 like a 0.
4. **Compute NDCG@3 for grades [0, 2, 1] with ideal [2, 1, 0].** DCG = 0 + 3/1.585 + 1/2 =
   2.393. IDCG = 3 + 1/1.585 = 3.631. NDCG = 0.659.
5. **What does a paired bootstrap interval tell you?** How much the mean per-unit difference
   would vary across samples of similar units. Pairing cancels differences in difficulty
   between units.
6. **The interval contains zero. Are the systems equivalent?** No. The data can't distinguish
   them. Showing equivalence needs a pre-set margin and an interval inside it.
7. **How do you handle many comparisons?** Name the confirmatory comparisons in advance, label
   everything else exploratory, and remember that about 1 in 20 95% intervals excludes zero by
   chance (Bonferroni gives a strict correction).
8. **The weighted recommender scores lower than vector on role relevance but higher on practical
   suitability. Which is better?** Neither universally. Vector ranks by topical similarity.
   Weighted trades some topical precision for location, seniority and pay fit. The right choice
   depends on what users value, which only real feedback can show.
9. **What is an ablation, and why isn't it feature importance?** Remove one term and rescale the
   rest to see how the hand-set formula changes. Importance in ML describes learned weights. Here
   nothing was learned, so it describes this formula against these labels.
10. **Why mask data deliberately when it is already missing?** Natural missingness is confounded
    with source, language and level. Masking known values isolates the effect of missingness
    itself.
11. **How did you stop personalisation from scoring itself?** The feedback jobs are removed from
    both the personalised list and the control before scoring, and the control uses the same
    removal.
12. **Why are AI labels a limitation, and what would you do about it?** They measure agreement
    with one model's judgement, and that model also wrote the queries. A human audit sample,
    focused on cases where systems disagree, would estimate how often the labels are wrong.
13. **How did you keep the backfill comparison fair?** The same corpus, profiles, labels,
    embeddings and weights. Only the extracted features differ, restored from frozen snapshots
    inside a rolled-back transaction.
14. **Why is the reranker off by default?** Earlier phases found it slower with no reliable
    gain. 7B checks it again on unseen queries and reports the result either way.
15. **What is the difference between p95 and the mean latency?** The mean hides the tail. p95
    shows how slow the slowest 5% of calls are, which is what users notice.
16. **What would you change first given these results?** See the report's evidence-based
    recommendations. Each is tied to a measured result and is labelled exploratory or
    confirmatory.
17. **Why not train a model now?** Phase 7B is evaluation. Training belongs to Phase 9A. Tuning on
    these AI labels would also turn the final split into training data.
