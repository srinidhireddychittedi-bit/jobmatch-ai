# What the AI and ML parts are, and what they are not

A guide for describing this project accurately, in an interview or on a résumé. The short
version: **the project uses pretrained models and builds retrieval, guardrails and evaluation
around them. It trains nothing.** The recommendation score is a hand-weighted formula, not
supervised learning, and every evaluation label was written by an AI assistant and has not
been reviewed by a person.

## Where models are used

| Model | Kind | Used for | Needed? |
|---|---|---|---|
| `BAAI/bge-small-en-v1.5` (384 dimensions, ONNX via FastEmbed) | pretrained text embedding | vector search over postings; recommendation candidates and similarity; recalling the assistant's memories; the walkthrough's "found by meaning" | yes, runs locally inside the API image |
| `Xenova/ms-marco-MiniLM-L-6-v2` | pretrained cross-encoder | optional reranking of search results | no, off by default (slower, not better: [§2](../design-comparisons.md#2-reranking-on-vs-off)) |
| `openai/gpt-oss-20b` on Groq, or a local model on Ollama | LLM through an API | extracting skills and conditions from postings and résumés; reading filters from a typed query; choosing the assistant's tools and writing its replies | no: with `JOBMATCH_LLM_PROVIDER=none` everything falls back to rules or templates |

## What is rule-based (and should be called that)

- **Recommendation score:** similarity 0.50, required skills 0.15, location 0.12, seniority 0.10,
  preferred skills 0.05, salary 0.05, freshness 0.03. Weights chosen by hand and compared with
  alternatives on AI labels; not learned.
- **Query rules:** regular expressions for remote, salary, seniority and places, used when there
  is no LLM or it fails.
- **Skill vocabulary:** 204 canonical skills with aliases, matched exactly (no fuzzy matching);
  unknown mentions are dropped and counted, so the vocabulary is grown deliberately.
- **Checks around the LLM:** the grounding check (an extracted value needs a supporting quote),
  the write guard (a save, dismissal, memory or preference change needs the user's own words in
  this turn), the answer check (claims must appear in tool results), filter checks (a filter
  needs a word in the query that can mean it), and résumé redaction. All plain code, so they
  hold whatever the model does.

## The AI/ML engineering contributions

1. **Hybrid retrieval.** Full-text and vector search fused with Reciprocal Rank Fusion, and an
   experiment showing why: +0.125 NDCG@10 over vector alone on 30 held-back queries, with the
   gain concentrated in three queries ([§1](../design-comparisons.md#1-keyword-vs-vector-vs-hybrid-search)).
2. **Model choice by measurement.** BGE-small against multilingual E5 on quality, memory and
   truncation, with the bias in both sets of grades stated
   ([§3](../design-comparisons.md#3-bge-small-vs-multilingual-e5)); embedding batch size chosen
   from measured memory and vector differences
   ([report](../../evals/results/embedding_batch_20261223_183128_c76b38f-dirty.md)).
3. **Explainable ranking.** Every recommendation carries its feature values, reasons and missing
   skills; the trade-off against plain similarity is reported as a trade-off
   ([§4](../design-comparisons.md#4-vector-only-vs-weighted-recommendations)).
4. **Reliable structured output.** JSON-schema output validated with Pydantic and one retry;
   evidence grounding removed every invented value in the pilot at the cost of 3 correct ones
   ([§5](../design-comparisons.md#5-evidence-grounding-before-vs-after)).
5. **A tool-using agent that can't be talked into writes.** The model proposes; code decides.
   Tested with a scripted model that obeys injected instructions in postings, résumés and
   memories ([§6](../design-comparisons.md#6-agent-reliability-safeguards)).
6. **Evaluation discipline.** Versioned datasets, development and final splits, paired
   bootstrap intervals, a blind annotation tool, a regression gate in CI with fault injection,
   and a protocol frozen by hashes before the held-out test was run
   ([evals.md](../evals.md), [phase-7c-report.md](../experiments/phase-7c-report.md)).
7. **Graceful degradation.** Every LLM feature has a non-LLM path; the walkthrough shows search,
   résumé reading and the assistant during a simulated provider outage.

## Words to use and words to avoid

| Accurate | Inaccurate |
|---|---|
| "pretrained embedding model", "semantic search with pgvector" | "I trained an embedding model" |
| "hand-weighted scoring formula, evaluated against similarity alone" | "machine-learning recommendation model", "supervised ranking" |
| "labels written by an AI assistant, not reviewed by a person" | "human-labelled", "ground truth", "verified" |
| "tested with a scripted model and 84 live runs on 28 synthetic scenarios" | "the agent is safe", "proven robust" |
| "the walkthrough's model replies are scripted" | "a live demo of the LLM" |
| "runs locally as production-style containers; not deployed" | "deployed to production", "used by real users" |
| "75 of 84 live runs passed (official); 81 of 84 in a separately labelled post-hoc view" | "81 of 84" or "96 %" without the post-hoc label; "89 % accurate agent" as a general claim |

## Simulated and live, in the demonstration

The public demonstration never calls an LLM. Its walkthrough marks each step: **real code, no
model** (search, recommendations, skill gaps); **scripted model, not live** (résumé extraction,
tool calling, memory, guarded writes: the code is real, the model's replies are written in
advance); **simulated outage** (fallback). A scripted step shows what the application does with a
model's decision, never how a real model would decide.

## My reflections

*To be written by the project owner, in their own words.* Suggested prompts: what was hardest to
understand; a decision you would make differently now; what the evaluation results changed in
your thinking; where the AI assistant helped and where you had to correct or question it.

-

-

-
