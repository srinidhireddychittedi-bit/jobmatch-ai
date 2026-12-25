# Interview guide

Preparation for talking about JobMatch AI. Every number here comes from a saved run; the linked
page names the result file, its date, commit, model and dataset version. Quote the official
Phase 7C results first. Give the post-hoc ones only with the words "post-hoc, after correcting
an evaluator defect".

## The project in two minutes

"JobMatch AI is a job search and recommendation system I rebuilt phase by phase from an earlier
project of mine, with substantial help from an AI coding assistant. It collects real postings
from three public job boards, removes duplicates, and searches them two ways: PostgreSQL
full-text search and vector search with pgvector, merged with Reciprocal Rank Fusion. On 30
held-back queries the hybrid beat vector-only search by 0.125 NDCG@10, with relevance graded by
an AI rather than a person.

On top of search there is a résumé reader, a recommender and a chat assistant. The recommender
is a hand-weighted formula, not a trained model, and every result shows its reasons and missing
skills. The assistant calls tools, but code decides whether a write may happen: only if the
user's own message asks for it. In 84 live runs on 28 synthetic scenarios, 75 passed and none
changed anything the user didn't ask for.

What I spent most care on is evaluation: versioned datasets, a protocol frozen by hashes before
the held-out test, bootstrap intervals, and a regression gate in CI. The limits matter as much:
the labels are AI-written, there are no real users, and it isn't deployed."

## Ten-minute walk-through

| Minutes | Topic | Show | Evidence |
|---|---|---|---|
| 0–1 | What it is and isn't | README status table | [README](../../README.md) |
| 1–2 | Architecture | component diagram | [architecture.md](architecture.md) |
| 2–4 | Hybrid search and why | demonstration search, then the comparison | [design-comparisons §1–2](../design-comparisons.md#1-keyword-vs-vector-vs-hybrid-search) |
| 4–5 | Recommendations as a trade-off | walkthrough steps 3–4 | [§4](../design-comparisons.md#4-vector-only-vs-weighted-recommendations) |
| 5–6 | Extraction and grounding | walkthrough step 5 | [phase-7c-report §4](../experiments/phase-7c-report.md#4-extraction-results) |
| 6–7 | The assistant's write guard | walkthrough step 8 | [phase-7c-report §5](../experiments/phase-7c-report.md#5-agent-results) |
| 7–8 | Evaluation discipline | frozen protocol, regression gate | [evals.md](../evals.md) |
| 8–9 | Production engineering | containers, worker, backups | [deploy.md](../deploy.md), [operations.md](../operations.md) |
| 9–10 | Limits and next steps | the lists below | this page |

## Numbers to quote, and what to say with them

| Claim | Number | Say also | Source |
|---|---|---|---|
| Hybrid search beats vector-only | +0.125 NDCG@10 [+0.049, +0.210], 0.746 vs 0.622, 30 final queries | AI-graded labels; three queries give 55 % of the gain | [§1](../design-comparisons.md#1-keyword-vs-vector-vs-hybrid-search) |
| Reranking stays off | 0.670 with it vs 0.746 without; median 10,369 ms vs 37 ms | the quality difference could be chance; latency decided it | [§2](../design-comparisons.md#2-reranking-on-vs-off) |
| Weighted recommendations | practical suitability +0.189 [+0.096, +0.286], kind of work −0.068 [−0.121, −0.003] vs similarity alone | a trade-off, not a win; 15 invented profiles | [§4](../design-comparisons.md#4-vector-only-vs-weighted-recommendations) |
| Held-out extraction (official) | all 7 thresholds met; skill precision 0.867, recall 0.788; invented values 9 → 0 after grounding | the frozen scorer judged 33 of 60 postings; AI-written answer keys | [phase-7c-report §4](../experiments/phase-7c-report.md#4-extraction-results) |
| Live assistant runs (official) | 75 of 84 passed, 0 unrequested changes, interval 0.75–1.00 over scenarios | synthetic scenarios; post-hoc 81 of 84 after fixing two wrong expected replies | [phase-7c-report §5](../experiments/phase-7c-report.md#5-agent-results) |
| Embedding batch 64 → 16 | peak memory 2,050 → 679 MB; 1 of 560 top-10 lists changed | one machine; NDCG@10 change −0.0001 | [project-summary](project-summary.md#measured-results) |
| Engineering checks | 1,023 backend tests; regression gate 11 of 11; 12 planted faults all caught | backend and gate counts confirmed by the first GitHub Actions run (2026-12-25); the faults were run locally | [project-summary](project-summary.md#engineering-checks-local-2026-12-25) |
| Data | 1,213 postings in the first sync; 103 of 1,212 visible postings LLM-extracted on 2026-12-25 | the free LLM quota limits extraction | [coverage](../../evals/results/coverage_20261225_104633_5b6159a.md) |

## Questions by topic

Each learning guide ends with interview questions about its phase. Work through them in this
order:

| Topic | Guide |
|---|---|
| Schema, indexes, transactions, migrations | [phase 1](../learning/phase-1-databases.md#interview-questions) |
| Collecting and deduplicating postings | [phase 2A](../learning/phase-2a-ingestion.md#interview-questions) |
| LLM extraction, skills, embeddings | [phase 2B](../learning/phase-2b-nlp.md#interview-questions) |
| Full-text, vector and hybrid search | [phase 3](../learning/phase-3-search.md#interview-questions) |
| Résumé parsing and grounding | [phase 4A](../learning/phase-4a-profiles.md#interview-questions) |
| Recommendations and their evaluation | [phase 4B](../learning/phase-4b-recommendations.md#interview-questions) |
| Tool-using agent and memory | [phase 5](../learning/phase-5-agent.md#interview-questions) |
| Authentication and the web app | [phase 6A](../learning/phase-6a-fullstack.md#interview-questions) |
| Rate limits, errors, feedback | [phase 6B](../learning/phase-6b-product-reliability.md#interview-questions) |
| Reliability audit and prompt injection | [phase 6C](../learning/phase-6c-reliability.md#interview-questions) |
| Evaluation infrastructure | [phase 7A](../learning/phase-7a-evaluation.md#interview-questions) |
| Experiments and confidence intervals | [phase 7B](../learning/phase-7b-experiments.md#interview-questions) |
| Evaluating LLM features | [phase 7C](../learning/phase-7c-llm-evaluation.md#interview-questions-and-answers) |
| CI and regression gates | [phase 7D](../learning/phase-7d-ci-and-regression.md#interview-questions) |
| Containers, workers, backups | [phase 8A](../learning/phase-8a-production.md#interview-questions) |

## Hard questions, honest answers

- **"Are your labels ground truth?"** No. An AI assistant (Claude) wrote them, blind to the
  systems' answers, and no person has reviewed them. The annotation tool and a 40 + 40 item audit
  sample are ready; reviewing them is the next step.
- **"Is 75 of 84 good?"** It is the official result on 28 synthetic scenarios with AI-written
  expectations. Of the three failing scenarios, one was a real model failure (F15: the salary
  currency left out). The other two had a wrong expected reply in the benchmark; correcting it
  gives 81 of 84, which is a post-hoc view, not the result. F15 is now fixed in code and covered
  by scripted tests, but no live run has measured the fix.
- **"Why did the official extraction score skip 27 postings?"** A scorer defect: a posting was
  dropped whole when its label left any field unspecified. The official number was kept as run.
  A versioned scorer judges all 60 and also meets all 7 thresholds (0.890 / 0.765), reported
  separately.
- **"Did you train a model?"** No. It uses pretrained embedding models and a hand-weighted
  scoring formula. Learning-to-rank is blocked: there are no human labels or real interactions,
  and training on AI labels would teach a model to copy the AI.
- **"Is it secure, and is it deployed?"** It is not deployed, has no users and had no
  professional security review. A self-review lists the open risks. One dependency advisory
  (Pillow, no fixed release yet) is reported, not suppressed, so the security workflow fails:
  it did on the first GitHub run, on that one finding only.
- **"Tell me about a bug you found."** The search page sent its empty filter fields with every
  search, and the API, which lets any filter it is sent replace the one read from the words,
  dropped "remote" and "over 70k". The API tests passed because none sent the page's request; it
  showed up while taking the screenshots. The page now sends only the filters a person sets or
  clears, and six browser tests type such queries
  ([search.spec.ts](../../web/e2e/search.spec.ts)).
- **"How much did the AI assistant do?"** Answer in your own words. The README states that the
  project was built with substantial help from Claude; be ready to explain any file you show.

## What I would do next

1. Review the 40 + 40 label audit sample by hand, then report how far the AI labels agree.
2. Run the agent benchmark again live, to a new checkpoint, to measure the F15 fix. This needs
   API quota.
3. Load-test the API and the résumé reader before any real users.
4. Deploy only after HTTPS, off-site backups and monitoring
   ([deploy-checklist.md](../deploy-checklist.md)).
5. Learning-to-rank only once real feedback exists.

## Résumé bullets

Three bullets that use only recorded measurements. Adjust the wording to your own, but keep each
qualifier; the [words to use](ai-ml-guide.md#words-to-use-and-words-to-avoid) table explains why.

- Built a hybrid job-search engine (PostgreSQL full-text search plus pgvector embeddings, fused
  with Reciprocal Rank Fusion) over 1,212 real postings; on 30 held-out queries it beat
  vector-only search by +0.125 NDCG@10 (95 % CI +0.049 to +0.210, AI-graded labels) at a 37 ms
  median latency.
  *Source: [design-comparisons §1](../design-comparisons.md#1-keyword-vs-vector-vs-hybrid-search),
  `search_benchmark_20261222_101643_7fc2a47-dirty`.*
- Designed a tool-calling LLM career assistant whose write actions are authorized by code, not
  by the model: across 84 live runs on 28 synthetic scenarios (gpt-oss-20b), 75 passed with zero
  unrequested changes, and the guard blocked every write the model attempted after instructions
  planted in its memory.
  *Source: [phase-7c-report §5](../experiments/phase-7c-report.md#5-agent-results),
  `phase7c_agent_final_20261224_195107_7ee8cd5-dirty`.*
- Built a reproducible evaluation and CI pipeline (versioned datasets with leakage checks, a
  hash-frozen held-out protocol, paired bootstrap intervals, an 11-threshold regression gate,
  1,023 backend tests); the held-out LLM extraction test met all 7 thresholds set before the run
  (skill precision 0.867, recall 0.788; AI-written answer keys).
  *Source: [phase-7c-report §4](../experiments/phase-7c-report.md#4-extraction-results),
  `phase7c_extraction_final_20261224_195107_7ee8cd5-dirty`; [evals.md](../evals.md).*

## In your own words

"What I learned" and the personal reflections are yours to write
([ai-ml-guide.md](ai-ml-guide.md#my-reflections)). Interviewers ask about them, and they only
work in your voice.
