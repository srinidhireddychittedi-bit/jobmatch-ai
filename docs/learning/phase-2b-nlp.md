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

Both choices come from the original project. They have not been compared with
alternatives on this project's data.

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
5. [skills.py](../../src/jobmatch_ai/ingest/skills.py) maps "Postgres" and "psql"
   to one skill. Unknown names are dropped.
6. [enrich.py](../../src/jobmatch_ai/ingest/enrich.py) merges the values: the
   source's own data wins, then the LLM, then rules such as "Senior" in the title.

Providers sit behind two small interfaces, `LLMClient` and `Embedder`. Tests pass
in fakes with the same methods, so they need no key, network or money.

**Batching:** jobs are embedded 64 at a time and committed after each batch, so a
crash loses at most one batch.

## Turn on LLM extraction (optional)

Extraction has been checked on five real postings so far. To run it yourself,
create a Groq key, copy `.env.example` to `.env`, and set `JOBMATCH_GROQ_API_KEY`
there. `.env` is ignored by Git. Then start small:

```bash
uv run python -m jobmatch_ai.ingest extract --source arbeitnow --max-per-source 5
```

The free Groq plan allowed 100 requests a day when this was tested. For a larger run, set
`--max-per-source` below that, and a limit: `--token-budget 100000` stops once that many tokens
are used. The remaining jobs stay queued, so you can repeat the command the next day.

This sends job postings, but no data about you, to Groq. Check Groq's current
prices and limits first.

## Interview questions

1. What is the difference between inference and training, and which does this project do?
2. Why can two texts with no words in common have similar embeddings?
3. Why validate the LLM's reply when the provider already enforces a schema?
4. Why must the cache key include the prompt version?
5. Two different jobs at one company scored 0.956. Why, and what would you do?
