# Phase 9B documentation outline

Prepared 2026-12-23 (worktree commit `c52d79b`). An outline for the final portfolio
documentation. **It may only use results that exist as saved runs**, each cited with its file.
Anything not yet measured is listed as pending and must not be written up as a result. Phase 9A
(learning-to-rank) stays blocked: there are no human labels and no real interactions.

## Rules for the final documents

- Every number: the saved result file, its date, commit, model configuration and dataset version.
- Labels: say "AI-generated labels (Claude), not reviewed by a person" wherever they are used.
- Scoring: recommendations are a rule-based weighted score over pretrained embeddings, not
  supervised machine learning. Nothing was trained.
- Users: there are none. No engagement, click-through or satisfaction figure may be reported.
- CI: "passes locally" until a hosted GitHub Actions run has actually passed.
- Phase 7C: no confirmatory number until the runs are complete and reported; development and
  scripted runs must stay labelled as such.

## Planned documents

### 1. README (portfolio front page)
- One-paragraph summary: what it does, for whom, what it is not (not deployed, no real users).
- Architecture diagram (from [deploy.md](deploy.md)) and the request path.
- Three-minute demo: public search, a recorded walk-through of the signed-in features with
  fictional data.
- Honest status table per phase (from [PROJECT_ROADMAP.md](../PROJECT_ROADMAP.md)).
- Origin and AI-assistance statement (keep the existing one).

### 2. Design decisions with evidence (from [design-comparisons.md](design-comparisons.md))

| Decision | Verified result | Source | Limits to state |
|---|---|---|---|
| Hybrid search | NDCG@10 0.746 vs vector 0.622 vs full text 0.522; median latency 37 / 31 / 9 ms | [phase-7b-report.md](experiments/phase-7b-report.md), `evals/results/search_benchmark_20261222_101643_7fc2a47-dirty.json` | 30 final queries, AI labels; gain concentrated in 3 queries |
| Reranking off by default | NDCG@10 0.670 with rerank vs 0.746 without; 10,369 ms vs 37 ms median | same | loss not significant; latency decisive |
| BGE-small kept over multilingual E5 | 0.681 vs 0.605 NDCG on 43 queries; E5 better on 5 German queries; peak memory 374 vs 750 MB | `evals/results/embedding_comparison_20261220_080640_c8dd92f-dirty.md` | small German subset; grades biased both ways |
| Weighted recommendations | +0.189 practical relevance [+0.096, +0.286], −0.068 role relevance vs vector-only | `evals/results/recommendation_benchmark_20261222_102207_7fc2a47-dirty.json` | 15 invented profiles; a trade-off, not a win |
| Evidence grounding | values the posting doesn't state: 9 → 0; stated values missed 2 → 6 | [design-comparisons.md §5](design-comparisons.md) | 20 postings; rules partly fitted to them |
| Agent permission guard | 8 of 8 scripted unrequested writes blocked | [phase-7c-report.md](experiments/phase-7c-report.md) (scripted scenarios) | scripted model only |

### 3. Evaluation methodology
- Datasets and registry versions, leakage checks, blind annotation tool, paired bootstrap
  intervals ([evals.md](evals.md), [phase-7b-report.md](experiments/phase-7b-report.md)).
- Why AI labels limit the conclusions (learning guide 7D, section 10).
- 7C protocol: frozen extraction rules, reserved postings, scenario design. **Results: pending.**

### 4. Reliability and testing
- Test counts at the 8A commit: 941 backend tests, 14 web unit tests, 24 browser tests, all passing
  locally on 2026-12-23; regression gate 11/11 metrics.
- Fault injection: 12 deliberate faults, each caught by at least one test (7D).
- Graceful degradation tests (8A): LLM down, source down, database down.

### 5. Production engineering (8A, all local)
- Containers, secrets, database roles, proxy and trusted addresses ([deploy.md](deploy.md)).
- Worker reliability: lock, checkpoints, dead letters, backoff ([operations.md](operations.md)).
- Measured 2026-12-23: smoke test 15/15; start to healthy 56 s; graceful stop about 1 s; restore
  rehearsal 399 rows / 52 indexes verified, backup 0.09 s and 128,089 bytes on synthetic data
  ([backup-restore.md](backup-restore.md)).
- Resource profile: API 814 MB with both models, embedding peak 1.2 GB at batch 64
  ([deploy-plan-8b.md](deploy-plan-8b.md)).
- Privacy: export, deletion, retention ([privacy.md](privacy.md)).
- Security self-review and open risks ([security.md](security.md#phase-8a-security-review)).

### 6. Limitations (must appear prominently)
- AI labels only; small benchmarks; invented profiles; no real users; not deployed (or, after
  8B, a demo without user accounts); single machine; no professional security audit.

### 7. Interview preparation
- Collect the Q&A sections of the learning guides (phases 1 to 8A) into one index by topic.
- A two-minute and a ten-minute project walk-through.
- "What I would do next" with reasons: human labels, learning-to-rank once feedback exists,
  load tests, managed failover.

## Pending before 9B can be finished

| Item | Blocked on |
|---|---|
| 7C extraction and agent confirmatory results | runs finishing; then the report |
| Human review of any labels | your time; the annotation tool exists |
| First hosted CI run | pushing the branch (your decision) |
| Public demo screenshots and URL | 8B approval and deployment |
| 9A learning-to-rank | human labels or real interactions |
