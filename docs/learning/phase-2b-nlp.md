# Phase 2B: from text to structure and vectors

## The ideas

- **NLP** is getting computers to work with human language. This phase does it in
  two ways: pulling out facts (extraction) and measuring meaning (embeddings).
- **Tokenization** splits text into pieces from a fixed vocabulary and gives each
  an integer id. "Kubernetes" becomes `ku ##ber ##net ##es`, so even a word the
  model has never seen can be represented.
- **A transformer** is a neural network in which every token looks at the others
  and weighs how relevant they are (*attention*). This is how "python" can mean
  a language in one sentence and a snake in another.
- **A pretrained model** has already learned its weights from huge text collections.
- **Inference** is using those fixed weights. **Training** is changing them from
  examples and an error signal. *This project only does inference.* Calling it
  "training a model" in an interview would be wrong.
- **An embedding** is a vector that stands for a text's meaning. Single
  dimensions have no readable meaning. Only distances between vectors do.
- **Cosine similarity** compares directions: `a·b / (|a| × |b|)`. 1 means the same direction.

## Experiment

```bash
uv run python experiments/embedding_basics.py
```

Results from 2026-12-20, on five invented job descriptions:

| Pair | Similarity |
|---|---|
| Python backend and "server-side developer ... Django" | 0.785 |
| Python backend and ML engineer | 0.642 |
| Python backend and zoo keeper with pythons | 0.508 |
| Python backend and nurse | 0.454 |

What to notice:

1. The first pair shares almost no words and still scores highest. Keyword search
   would miss it.
2. **Unrelated jobs score about 0.45 to 0.5, not 0.** With this model, use scores
   to *rank*, and don't read 0.5 as "half similar".
3. For the query "python web developer", the zoo keeper (0.568) almost ties with
   the ML engineer (0.572). Meaning-based search is not reliable on short,
   ambiguous queries, which is why Phase 3 adds keyword search and combines the two.

## Why these models

| | BAAI/bge-small-en-v1.5 | openai/gpt-oss-20b on Groq |
|---|---|---|
| Job | Text → 384 numbers | Text → JSON facts |
| Runs | On your computer, free, through FastEmbed (ONNX) | On Groq's servers, needs a key |
| Chosen for | Small and fast on a CPU, made for retrieval | Can be held to a strict JSON Schema, low price |
| Limits | English only, at most 512 tokens | Rate limits, can be wrong, postings leave your computer |

Both choices come from the original project. BGE was compared with one multilingual model
([result](../search.md#multilingual-embedding-experiment-2026-12-20)) and kept, because no gain was
shown. That isn't proof that it is the best. The LLM hasn't been compared with others.

BGE expects a short instruction before *queries* but not documents, so
`embed_query()` adds it and `embed_documents()` doesn't. Vectors from different
models can't be compared, so `model_name` is part of the embedding table's key.

## How extraction works

1. [extraction.py](../../src/jobmatch_ai/ingest/extraction.py) builds the prompt.
   The posting goes in as a JSON value, because a stranger wrote it and it may
   contain text such as "ignore previous instructions". This lowers the risk of
   prompt injection but can't remove it, so step 3 also limits what a
   manipulated reply can contain.
2. The provider gets a JSON Schema generated from the `JobExtraction` class.
3. Pydantic validates the reply. If it is invalid, the model gets one retry with the error.
4. The result is cached by a hash of the exact input and the prompt version.
5. `ground()` drops every value that the posting doesn't support (next section).
6. [skills.py](../../src/jobmatch_ai/ingest/skills.py) maps "Postgres" and "psql"
   to one skill. Unknown names are dropped.
7. [enrich.py](../../src/jobmatch_ai/ingest/enrich.py) merges the values: the
   source's own data wins, then a level in the title such as "Senior", then the LLM.

Providers sit behind two small interfaces, `LLMClient` and `Embedder`. Tests pass
in fakes with the same methods, so they need no key, network or money.

## Valid is not the same as true

A schema guarantees the *shape* of the answer: `remote_type` is one of three words. It can't
guarantee that the posting says so. In the pilot, the model gave `onsite` for a job because the posting
names a city. This is called a **hallucination**, or an unsupported value.

**Grounding** means tying each value to evidence. The model must copy the words that state the value,
and plain code then checks two things:

| Model's answer | Quote | Quote in the posting? | Quote says it? | Kept |
|---|---|---|---|---|
| `hybrid` | "hybrid, 3 days per week" | yes | yes | yes |
| `onsite` | "Bern" | yes | no, only a city | no |
| `senior` | "6+ years" | yes | no, years aren't a level | no |

On 20 postings this removed all 9 unsupported values and lost 3 correct ones. That is a
trade-off: we prefer "unknown" to "wrong", because a wrong value hides a job from the right person.

**Precision and recall** describe the same trade-off for skills:

- Precision = right / everything found. 49 right and 2 wrong: 49 / 51 = 0.96.
- Recall = right / everything that should be found. 49 right and 13 missed: 49 / 62 = 0.79.
- F1 combines both into one number, their harmonic mean: 2 × 0.96 × 0.79 / (0.96 + 0.79) = 0.87. If either is low, F1 is low.

## Three sets of data, three purposes

| Set | Size | Purpose |
|---|---|---|
| Pilot | 40 | Find problems and improve the rules |
| Backfill | 200 | Useful data for the next phases |
| Reserved (*holdout*) | 60 | One final, honest test |

After we changed rules because of the pilot, a good score on the pilot partly measures our own corrections. It is
like practising with the exam paper. The holdout is the real exam: nobody looks at it until the
rules are finished, and it is used once.

**Why label without seeing the model's answer?** People tend to agree with an answer they are shown. This is
*anchoring*. The review page therefore leaves the factual fields empty. **Annotator agreement** is the share of cases
where two labellers decide the same. If you and the AI assistant often disagree on a field, its rule is
unclear, and scores for that field mean little.

**Agreement needs independent labellers.** The AI assistant labelled the 20 postings twice and agreed with itself on every
factual field. That shows it applies its rules consistently. It doesn't show that the rules or labels are right, because one
labeller repeats its own mistakes. [Both results](../ingestion.md#second-automated-review) are therefore called automated, not verified.

## Coverage isn't quality

The larger skill vocabulary raised matching names in the pilot from 96 of 513 to 211 of 515. But the proposals were made from those same
names, so this measures fit, not generalisation. A wrong alias also raises coverage: "EMR" as *electronic medical
records* would match every posting that asks for Amazon EMR. So names with two meanings
[stay out](../ingestion.md#skill-vocabulary-why-417-of-513-names-didnt-match), even when that lowers the number.

The same thinking removed category tags. A job tagged "Sales" may be for a city manager. After that rule, only 48 stored jobs
have a known skill instead of 81. For matching, *unknown* is better than *wrong*.

**Transaction:** the vocabulary and all jobs change together or not at all. **Idempotent:** running the update again changes
nothing. [sync.py](../../src/jobmatch_ai/ingest/sync.py) (`rebuild_jobs`) does both, and tests check both.

## A bug that tests didn't catch

German "unbefristet" means permanent, and "befristet" means temporary. The rule looked for the
letters "befristet" and so marked about 100 permanent jobs as temporary. The test only used
"Befristeter Vertrag" and passed. Reading real output next to the postings found it.

**Batching:** jobs are embedded 64 at a time and committed after each batch, so a
crash loses at most one batch.

## Turn on LLM extraction (optional)

Extraction has been piloted on [40 real postings](../ingestion.md#pilot-on-40-postings-2026-12-20). To run it yourself,
create a Groq key, copy `.env.example` to `.env`, and set `JOBMATCH_GROQ_API_KEY`
there. `.env` is ignored by Git. Then start small:

```bash
uv run python -m jobmatch_ai.evals.backfill status
uv run python -m jobmatch_ai.evals.backfill run --limit 5
```

This works through a fixed plan and keeps part of the free daily quota for search. Repeating it is safe: it is
**resumable** (it continues where it stopped) and **idempotent** (finished postings aren't extracted again). The
[budget](../ingestion.md#backfill-up-to-200-more-postings) is worked out step by step in the ingestion guide.

This sends job postings, but no data about you, to Groq. Check Groq's current
prices and limits first.

## Interview questions

1. What is the difference between inference and training, and which does this project do?
2. Why can two texts with no words in common have similar embeddings?
3. Why validate the LLM's reply when the provider already enforces a schema?
4. Why must the cache key include the prompt version?
5. The output passes schema validation. Why can it still be wrong, and how do you check it?
6. Why were the expected answers written before the pilot ran?
7. Why must the final test set be chosen before the vocabulary is extended?
8. How do you work out a safe daily batch when both requests and tokens are limited?
9. After fixing bugs found in the pilot, why is a better score on the same postings weak evidence?
10. Two label sets agree on every field. Why might both still be wrong?
11. Why can higher vocabulary coverage make recommendations worse?
12. Two different jobs at one company scored 0.956. Why, and what would you do?
