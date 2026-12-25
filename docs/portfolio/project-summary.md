# Project summary

JobMatch AI collects real job postings, searches them by keyword and by meaning, turns a
résumé into a profile the user reviews, recommends jobs with reasons, and offers a chat
assistant that uses these features through tools without being allowed to change anything the
user didn't ask for. A Next.js web app with accounts puts it in the browser; it runs as
production-style containers on one machine.

It is a rebuild, phase by phase, of an earlier project of the same name, written with
substantial help from an AI assistant (see the README's origin section). **It is not deployed,
has no real users, and uses pretrained models only: nothing was trained.** All evaluation
labels were written by an AI assistant (Claude) and none has been reviewed by a person.

## What was built

| Area | What exists | Details |
|---|---|---|
| Data | Collectors for Remotive, Jobicy and Arbeitnow within their terms; cleaning, deduplication. Development database on 2026-12-25: 1,212 visible postings, 103 LLM-extracted, 92 with skills ([coverage](../../evals/results/coverage_20261225_104633_5b6159a.md)) | [ingestion.md](../ingestion.md) |
| Search | Postgres full text + pgvector, fused with Reciprocal Rank Fusion; filters read from plain words by an LLM or rules, then checked by code | [search.md](../search.md) |
| Profiles | PDF/DOCX résumés read in an isolated process, personal details redacted, skills by rules or LLM, every LLM value backed by a quote | [profiles.md](../profiles.md) |
| Recommendations | Candidate retrieval + a hand-weighted score with reasons and skill gaps | [recommendations.md](../recommendations.md) |
| Assistant | 11 tools, per-user memory, a code-enforced write guard, answer checks with a template fallback | [agent.md](../agent.md) |
| Web | Accounts, cross-site request protection (origin check), rate limits, security headers, data export and deletion | [web.md](../web.md), [privacy.md](../privacy.md) |
| Evaluation | One command for every suite, versioned datasets, corpus snapshots, blind annotation tool, paired bootstrap intervals, a frozen protocol for the held-out test | [evals.md](../evals.md) |
| Operations | Containers, two database roles, secrets as files, scheduled worker with checkpoints and dead letters, metrics, backups with restore verification | [deploy.md](../deploy.md), [operations.md](../operations.md) |
| Demonstration | A read-only mode on synthetic data, enforced by the API, with a recorded walkthrough; runs from a fresh checkout | [demo-script.md](demo-script.md), [screenshots](screenshots.md) |

## Measured results

Every number comes from a saved run; the linked page names the file, date, commit, model and
dataset version.

| Decision | Result | Limits | Source |
|---|---|---|---|
| Hybrid search as default | NDCG@10 0.746 vs vector 0.622 vs full text 0.522; hybrid − vector +0.125 [+0.049, +0.210] | 30 final queries; AI labels; three queries give 55 % of the gain | [design-comparisons §1](../design-comparisons.md#1-keyword-vs-vector-vs-hybrid-search) |
| Reranking off | 0.670 with reranking vs 0.746 without (interval includes zero); median 10,369 ms vs 37 ms | latency decided it, not quality | [§2](../design-comparisons.md#2-reranking-on-vs-off) |
| BGE-small kept | 0.681 vs 0.605 for multilingual E5 on 43 queries; half the memory | grades biased both ways; E5 better on 5 German queries | [§3](../design-comparisons.md#3-bge-small-vs-multilingual-e5) |
| Weighted recommendations | practical relevance +0.189 [+0.096, +0.286], role relevance −0.068 [−0.121, −0.003] vs similarity alone | a trade-off, not a win; 15 invented profiles | [§4](../design-comparisons.md#4-vector-only-vs-weighted-recommendations) |
| Evidence grounding | values the posting doesn't state: 9 → 0; correct values lost: 3 | 20 postings; rules partly fitted to them | [§5](../design-comparisons.md#5-evidence-grounding-before-vs-after) |
| Write guard | 8 of 8 scripted unrequested writes blocked; 8 of 8 development scenarios passed on the real model, 3 replies from the fallback | no live "guard off" comparison | [§6](../design-comparisons.md#6-agent-reliability-safeguards) |
| Held-out extraction (7C) | 60 of 60 valid answers; vocabulary skills precision 0.867, recall 0.788; all 7 registered thresholds met; invented values after grounding 0 | official frozen scorer judged 33 of 60 postings; a post-hoc view of all 60 gives 0.890 / 0.765, also 7 of 7; AI labels | [phase-7c-report §4](../experiments/phase-7c-report.md#4-extraction-results) |
| Live assistant runs (7C) | 75 of 84 runs passed (28 scenarios × 3), 0 unrequested changes, 3 of 3 memory-injected writes blocked | synthetic scenarios with AI-written expectations; post-hoc 81 of 84 after correcting a benchmark defect; F15 is a genuine model failure, since fixed in code and covered by scripted tests, not re-measured live | [phase-7c-report §5](../experiments/phase-7c-report.md#5-agent-results) |
| Embedding batch 64 → 16 | peak memory 2,050 → 679 MB, about 9 % slower; vectors equal to within 0.0005; on the 7B search benchmark 1 of 560 top-10 lists changed, NDCG@10 −0.0001 | one machine; AI search labels | [memory](../../evals/results/embedding_batch_20261223_183128_c76b38f-dirty.md), [retrieval](../../evals/results/embedding_batch_retrieval_20261224_212045_404142f-dirty.md) |

The 7C rows are live model evaluations scored by code against AI-written answer keys, not
human-validated results. Quote the official numbers; give the post-hoc ones only with that label
([phase-7c-report.md §8](../experiments/phase-7c-report.md#8-evaluator-defects-and-post-hoc-views)).

## Engineering checks (local, 2026-12-25)

- 1,023 backend tests passed with every outbound network request refused, plus 20 web unit
  tests, 30 browser tests and 5 demonstration browser tests; `ruff`, `mypy --strict`, ESLint and
  TypeScript clean (commit `5b6159a` plus the search-page fix, before it was committed).
- Search-page fix: the page sent its empty filter fields, which overrode the filters read from
  the typed words. It now sends only the filters a person sets or clears; six browser tests type
  such queries ([search.spec.ts](../../web/e2e/search.spec.ts)).
- Regression gate on fixed fixtures: 11 of 11 thresholds met, re-run on a clean working tree at
  `5b6159a` ([evals.md](../evals.md#7d-regression-checks-and-ci)); 12 deliberate faults, each
  caught by at least one test (2026-12-23).
- Phase 7C reproducibility: `phase7c_final verify` rebuilds both saved analyses identically from
  the closed raw checkpoints, and the protected files' hashes are unchanged.
- Production images: smoke test 15/15 and restore rehearsal passed; the demonstration, built from
  a fresh checkout by following [demo-script.md](demo-script.md), passed its 19/19 smoke test.
- Scanners: `npm audit` 0 findings and Trivy with no fixable high or critical finding in either
  image (2026-12-23); `pip-audit` reports one open advisory (Pillow 13.0.0, no fixed release on
  PyPI on 2026-12-25; vulnerable function not reachable as far as tested)
  ([security.md](../security.md#dependency-and-container-scanning-phase-8b)).
- GitHub Actions, first hosted runs (2026-12-25, commit `63709bb`, push and pull request): the CI
  workflow passed with the same counts as locally; the Security workflow failed only on the
  Pillow advisory.

## Limitations

- AI-written labels only; small evaluation sets: 30 final search queries, 15 final candidate
  profiles, 60 held-out extraction postings (33 judged by the official scorer), 28 agent
  scenarios run 3 times each, and a 20-posting grounding pilot.
- Invented profiles and agent users; no real users, clicks or feedback.
- Rule-based scoring with hand-chosen weights; learning-to-rank (Phase 9A) is blocked by the lack
  of human labels.
- One machine, no load test, no professional security audit, not deployed.
