# Phase 9B documentation outline

Prepared 2026-12-23 (worktree commit `c52d79b`); checklist updated 2026-12-25 after the 9B
documentation work. Drafts now exist in [portfolio/](portfolio/). An outline for the final portfolio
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
- Phase 7C: quote the official frozen results first (agent 75 of 84 runs; extraction 7 of 7
  thresholds on the 33 postings the frozen scorer judged). The post-hoc numbers (81 of 84; 60
  postings) only with the words "post-hoc, after correcting an evaluator defect". Development
  and scripted runs stay labelled as such.

## Planned documents

### 1. README (portfolio front page)
- One-paragraph summary: what it does, for whom, what it is not (not deployed, no real users).
- Architecture diagram ([portfolio/architecture.md](portfolio/architecture.md)) and the request paths.
- Demonstration: [portfolio/demo-script.md](portfolio/demo-script.md) (search on synthetic data
  and the recorded walkthrough, [demo-mode.md](demo-mode.md)).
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
- 7C protocol: frozen extraction rules, reserved postings, scenario design. Results: [phase-7c-report.md](experiments/phase-7c-report.md) (official and post-hoc, labelled).

### 4. Reliability and testing
- Test counts after the post-7C fixes and the search-page fix: 1,023 backend tests, 20 web unit
  tests, 30 browser tests and 5 demonstration browser tests, all passing locally on 2026-12-25;
  regression gate 11/11 metrics.
- Fault injection: 12 deliberate faults, each caught by at least one test (7D).
- Graceful degradation tests (8A): LLM down, source down, database down.

### 5. Production engineering (8A, all local)
- Containers, secrets, database roles, proxy and trusted addresses ([deploy.md](deploy.md)).
- Worker reliability: lock, checkpoints, dead letters, backoff ([operations.md](operations.md)).
- Measured 2026-12-23: smoke test 15/15; start to healthy 56 s; graceful stop about 1 s; restore
  rehearsal 399 rows / 52 indexes verified, backup 0.09 s and 128,089 bytes on synthetic data
  ([backup-restore.md](backup-restore.md)).
- Resource profile: API 814 MB with both models; embedding peak 2,050 MB at batch 64 and 679 MB
  at the new default of 16 on 2,000-character texts
  ([report](../evals/results/embedding_batch_20261223_183128_c76b38f-dirty.md)).
- Scanning: pip-audit, npm audit, Trivy, Dependabot; the open Pillow advisory
  ([security.md](security.md#dependency-and-container-scanning-phase-8b)).
- Demonstration mode enforced by the API ([demo-mode.md](demo-mode.md)); deployment checklist
  ([deploy-checklist.md](deploy-checklist.md)).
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

## Completion checklist

Done (2026-12-25, to be reviewed by you):

- [x] Architecture diagram: [portfolio/architecture.md](portfolio/architecture.md), re-drawn and
      checked by rendering it in light and dark themes.
- [x] Evidence-backed summary: [portfolio/project-summary.md](portfolio/project-summary.md).
- [x] AI/ML contributions guide with accurate wording: [portfolio/ai-ml-guide.md](portfolio/ai-ml-guide.md).
- [x] Demonstration script, checked from a fresh checkout: [portfolio/demo-script.md](portfolio/demo-script.md).
- [x] Screenshots of the local demonstration: [portfolio/screenshots.md](portfolio/screenshots.md).
- [x] Interview guide with résumé bullets: [portfolio/interview-guide.md](portfolio/interview-guide.md).
- [x] Recorded walkthrough on synthetic data: [demo/walkthrough.md](demo/walkthrough.md).
- [x] Design decisions with evidence: [design-comparisons.md](design-comparisons.md).
- [x] README and roadmap corrected; current database counts from a saved coverage run.
- [x] Pull-request description: [pr-phase-7d-9b.md](pr-phase-7d-9b.md).

Yours to do:

- [ ] Write the personal reflections (placeholder in the AI/ML guide) and "What I learned".
- [ ] Put the résumé bullets in your own words, keeping their qualifiers.
- [x] Commit, create the `jobmatch-ai` repository (published as public), push, and read the first
  hosted CI run (2026-12-25: CI passed; Security fails only on the Pillow advisory).
- [x] Turn on Dependabot alerts and security updates in the repository settings (2026-12-25).
- [ ] Review and merge pull request #1 (a merge commit, as the description says).

Blocked or open:

| Item | Blocked on |
|---|---|
| Human review of any labels | your time; the annotation tool exists |
| Pillow advisory | a Pillow release with the fix (13.1.0, named by the Pillow project, not released on 2026-12-25) |
| Public demonstration URL | no paid hosting or cloud deployment, by decision (2026-12-25) |
| 9A learning-to-rank | human labels or real interactions |
