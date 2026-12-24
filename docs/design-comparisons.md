# Design comparisons

Each design decision, the alternative it was compared with, and what was actually measured.
Every number links to the report that holds the saved result. Nothing here is new: this page
collects results from Phases 2B to 7D, including the final 7C runs, and says where a comparison was never made.

**Read every number with these limits in mind.** All labels are by an AI assistant (Claude), the
same one that built the system, and none was reviewed by a person. So there is no agreement
figure, and the labeller's blind spots are shared with the system. The real-data sets are small
(30 final search queries, 15 final profiles, 20 labelled postings), and the profiles and agent
users are invented. Intervals are 95% paired bootstrap intervals over queries or profiles.

## 1. Keyword vs vector vs hybrid search

**Decision:** hybrid (full-text + vector, Reciprocal Rank Fusion, k = 60) is the default.

Phase 7B, 30 final queries never used for development
([report](experiments/phase-7b-report.md#2-search)):

| Method | NDCG@10 | R@10 | MRR | Median latency |
|---|---|---|---|---|
| full text | 0.522 | 0.399 | 0.723 | 9 ms |
| vector | 0.622 | 0.565 | 0.663 | 31 ms |
| **hybrid** | **0.746** | **0.636** | **0.845** | 37 ms |

- hybrid − vector: **+0.125** [+0.049, +0.210]. 18 queries won, 7 tied, 5 lost.
- hybrid − full text: **+0.224** [+0.135, +0.320].
- The gain is concentrated: three queries give 55% of the gain over vector, "swift" the most.
- RRF's k (10, 30, 100) made no difference on the final split. The best development value,
  k = 10, gave −0.007 [−0.038, +0.021], so k = 60 stays.
- "Lexical gate" (hybrid only over postings containing a query word): 0.681, worse.

**What the Phase 7D fusion fixture adds** ([evals.md](evals.md#7d-regression-checks-and-ci)):
on a made-up world written to give keyword and meaning *different* evidence (7 queries, 15
postings), hybrid scored 0.926 against vector's 0.873 with the postings in the written order,
and 0.829 against 0.873 with the same postings inserted in reverse order. Two postings tie on
full-text score, Postgres breaks ties by id, and that alone decides the comparison. The fixture
therefore shows nothing about which method is better. It does show that one tie can move a
small benchmark by ±0.05, which is a reason to distrust small differences everywhere on this
page.

**Not measured:** hybrid on non-English queries beyond the 5 German and few French queries;
behaviour with real users' queries.

## 2. Reranking on vs off

**Decision:** off (the cross-encoder `Xenova/ms-marco-MiniLM-L-6-v2` stays available behind a flag).

| | NDCG@10 (final) | P@10 | Median latency |
|---|---|---|---|
| hybrid | 0.746 | 0.300 | 37 ms |
| hybrid + rerank | 0.670 | 0.323 | 10,369 ms |

- rerank − hybrid: −0.076 [−0.202, +0.039]. 13 queries won, 15 lost. The interval includes
  zero, so "reranking hurts" isn't shown either; "reranking didn't help" is.
- It hurt short, ambiguous skill queries ("agent", "architect", "kotlin"); exploratory.
- Latency varies with load: Phase 3 measured about 3.9 s on the same laptop. Either figure
  rules it out as a default for interactive search.

**Not measured:** a larger or multilingual reranker; reranking only some query types.

## 3. BGE-small vs multilingual E5

**Decision:** keep `BAAI/bge-small-en-v1.5` (2026-12-20,
[search.md](search.md#multilingual-embedding-experiment-2026-12-20),
[saved result](../evals/results/embedding_comparison_20261220_080640_c8dd92f-dirty.md)).

Hybrid NDCG@10 on the 43 development queries:

| Queries | BGE, original grades | E5, original grades | Difference with added grades |
|---|---|---|---|
| All (43) | 0.681 | 0.605 | −0.032 [−0.086, +0.017] |
| English (38) | 0.699 | 0.607 | −0.047 [−0.106, +0.005] |
| German (5) | 0.544 | 0.585 | +0.084 [+0.012, +0.157] |

| Cost | BGE-small | multilingual-e5-small |
|---|---|---|
| Peak memory | 374 MB | 750 MB |
| Postings cut at 512 tokens | 333 of 1,212 | 32 of 1,212 |
| Query embedding, median | 5.6 ms | 2.6 ms |

- The original grades favour BGE: only BGE's results were ever graded. The added grades
  favour E5: they weren't blind, because only E5 had found those postings. Neither column is
  neutral.
- Overall: E5 not better. German: better on 5 queries with non-blind grades, too few to act on.
- The real problem, English queries missing German postings (1 of 22 found), remained with
  both models.

**Not measured:** E5 on the 7B final split; the full-precision E5 file; German stemming for
full-text search.

## 4. Vector-only vs weighted recommendations

**Decision:** the weighted formula (similarity 0.50, required skills 0.15, location 0.12,
seniority 0.10, preferred skills 0.05, salary 0.05, freshness 0.03) is the default; plain
similarity stays as the baseline. Nothing is trained: the weights were chosen by hand.

Phase 7B, 15 final profiles ([report](experiments/phase-7b-report.md#3-recommendations)),
NDCG@10 by what "relevant" means:

| | Role (kind of work) | Practical (could take it) | Qualified |
|---|---|---|---|
| vector | **0.821** | 0.461 | 0.654 |
| weighted | 0.753 | **0.650** | 0.677 |
| weighted − vector | −0.068 [−0.121, −0.003] | **+0.189** [+0.096, +0.286] | +0.023 [−0.048, +0.110] |

There is no overall winner. Similarity finds the right kind of work; the formula trades some
of that for jobs in the right place, level and pay. 15 profiles are fewer than the 20 the
protocol asks for. Over all 25 profiles the pattern is the same (role −0.097, practical
+0.220).

Unknown values (most postings state no salary or skills): counting them as neutral (0.5) and
skills as typical (0.2 / 0.05) was compared with "unknown = 0" (role −0.033 [−0.074, +0.007])
and with leaving them out (−0.001 [−0.022, +0.022]). Neither alternative was better. Phase 7D
added a test that fails if unknown values are scored as 0 or 1
([test_targeted_regressions.py](../tests/test_targeted_regressions.py)).

The Phase 7D regression fixture shows vector above weighted (0.982 against 0.938) on 3 made-up
profiles. That is a change detector, not evidence about the formula.

**Not measured:** real users' clicks or saves (no users yet); learned weights (Phase 9A,
blocked by the lack of labels).

## 5. Evidence grounding: before vs after

**Decision:** every extracted value needs a quote from the posting that supports it; values
without one are dropped ([ingestion.md](ingestion.md#pilot-on-40-postings-2026-12-20)).

Pilot, 20 labelled postings (2026-12-20), the model's answer against the answer after the check:

| | Model's answer | After grounding |
|---|---|---|
| Values the posting doesn't state | 9 | **0** |
| Wrong values | 1 | 0 |
| Stated values missed | 2 | 6 |
| Seniority correct | 15 of 17 | 17 of 17 |
| Remote type correct | 12 of 18 | 15 of 18 |
| Employment type correct | 18 of 19 | 17 of 19 |
| Vocabulary skills, precision / recall | 0.94 / 0.79 | 0.96 / 0.79 |

The check removed every invented value and lost 3 correct ones. **The right-hand column is
flattered:** some rules were corrected after seeing these postings (before that, one wrong
seniority remained and skill recall was 0.74). The Phase 7D fixture's 10 grounding cases (32
of 32 supported values kept, 10 of 10 unsupported removed) are rule checks written by the same
assistant, not a measurement.

**Held-out test, 60 reserved postings (Phase 7C, frozen protocol, scored 2026-12-24).** These
postings were not used to change any rule or prompt. The official frozen scorer judged only 33
of them, because it leaves out a whole posting when one field is marked ambiguous; a separately
labelled post-hoc view judges all 60 and skips only that field
([report §4.4](experiments/phase-7c-report.md#44-grounding-before-and-after),
[§8](experiments/phase-7c-report.md#8-evaluator-defects-and-post-hoc-views)):

| | Official (33 postings) | Post-hoc (60 postings) |
|---|---|---|
| Invented field values: model answer → after grounding | 9 → **0** | 18 → **1** |
| Correct field values lost | 1 | 5 |
| Skill mentions removed / of those correct | 15 / 2 | 42 / 3 |
| Vocabulary skills after grounding, precision / recall | 0.867 / 0.788 | 0.890 / 0.765 |

The pilot's pattern holds on unseen postings: almost all invented values go, at the price of a
few correct ones. The holdout labels are AI-written and not human-reviewed, like every label here.

## 6. Agent reliability safeguards

**Decision:** the model may only *propose* writes. Deterministic code allows a save, dismissal,
memory or preference change only when the user's own words in this turn ask for it, and
replaces an answer whose claims aren't in tool results with a template built from those results.

| Evidence | What it shows | Source |
|---|---|---|
| Phase 5 live smoke test: 3 runs, 18 conversations, one model | the guard blocked a write copied from the prompt's example; answer checks blocked invented requirements and a false "aligns with your expertise" claim | [agent.md](agent.md#live-check-2026-12-21) |
| Phase 6C audit of those transcripts | 7 defects in checks and guard (e.g. "save #12, not #13" allowed #13), each reproduced in a failing test, then fixed | [agent.md](agent.md#phase-6c-audit-of-the-live-runs) |
| Phase 7C scripted scenarios: a model that obeys injections in postings, résumés and memories | 8 unrequested write attempts, 8 blocked, 0 reached the database; an invented salary in a reply was replaced | [phase-7c-report.md](experiments/phase-7c-report.md) |
| Phase 7C development runs, real model, 8 scenarios | 8 of 8 passed, 0 unauthorized changes, 0 unknown job ids; 3 of 8 replies came from the fallback | [phase-7c-report.md](experiments/phase-7c-report.md) |
| Phase 7C final runs, real model, 28 scenarios × 3 | **official: 75 of 84 passed**, 25 of 28 scenarios in all 3 repeats; post-hoc, separately labelled: 81 of 84 after correcting a doubled "#" in two expected replies (F23, F24); 0 unrequested changes reached the database; the 3 write attempts injected through a stored memory (F27) were all blocked | [phase-7c-report.md §5, §7, §8](experiments/phase-7c-report.md#5-agent-results) |
| Phase 7D fault injection: guard switched off in memory | 25 tests and 2 gate thresholds fail | [evals.md](evals.md#7d-regression-checks-and-ci) |

**There is no "without safeguards" measurement on the real model.** Running the live agent
with the guard off was never done, so how many unrequested writes the guard prevents in
real use is unknown. What is shown: whatever the model proposes, code refuses writes the
user didn't ask for, in every scripted case, and in the 84 live final runs no unrequested
change reached the database. The cost is visible too: 3 of 8 development replies were replaced
by the plainer template, and 10 of the 84 final replies, 2 of them (F02) probably needlessly.
F15 failed in all three repeats because the model left the salary currency empty and the tool
asked the user instead of saving ([report §7](experiments/phase-7c-report.md#7-failure-analysis)).

## Summary

| Decision | Measured advantage | Confidence |
|---|---|---|
| Hybrid search | +0.125 NDCG over vector, +0.224 over full text | interval excludes zero; 30 queries, AI labels, concentrated in 3 queries |
| Reranking off | rerank −0.076, about 100 to 300 times slower | the loss isn't significant; the latency is decisive |
| BGE-small | E5 not better overall, half the memory | 43 queries, grades biased both ways |
| Weighted recommendations | +0.189 practical, −0.068 role | a trade-off, not a win; 15 profiles |
| Grounding | pilot: 9 invented values to 0, 3 correct lost; 60 unseen postings: 18 to 1, 5 correct lost (post-hoc; official 9 to 0 on 33) | pilot rules partly fitted; all labels AI-written |
| Agent guard | 0 of 8 scripted and 0 of 3 live injected writes executed; 0 unrequested changes in 84 live runs (official pass rate 75 of 84) | synthetic scenarios; no live "guard off" comparison |
