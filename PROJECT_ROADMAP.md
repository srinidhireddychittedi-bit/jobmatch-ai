# Project roadmap

Status on 2026-12-20. Phases 0 to 7 rebuild the earlier
[jobmatch](https://github.com/srinidhireddychittedi-bit/jobmatch) project; phases 8 and 9 extend it.

| Phase | Scope | Status |
|---|---|---|
| 0 | Project setup, configuration, logging, health checks | Done |
| 1 | PostgreSQL schema, migrations, SQL queries | Done |
| 2A | Job collection, cleaning, deduplication | Done |
| 2B | LLM extraction, skills, embeddings | Done. Checked live on 5 postings; 1,208 not extracted yet |
| 3 | Full-text, vector and hybrid search, query parsing | Done. Query parsing and its fallback checked live |
| 4A | Résumé parsing and profiles | Next, not started |
| 4B | Recommendations | Planned |
| 5 | Tool-using agent | Planned |
| 6 | Authentication and web interface | Planned |
| 7 | Evaluation | Planned. The search evaluation already exists |
| 8 | CI/CD, deployment, monitoring | Planned |
| 9 | Learning-to-rank, only with enough human-reviewed labels | Planned |

## Baseline configuration

Changes are compared with this and need a decision before they are adopted.

- Embeddings: `BAAI/bge-small-en-v1.5`, 384 dimensions, first 2,000 characters of a posting
- Search: hybrid, reciprocal rank fusion with k = 60, 100 candidates per method, no reranking
- Score: NDCG@10 0.681 on 43 queries ([report](evals/results/search_20261220_064313_c8dd92f-dirty.md))
- LLM: `openai/gpt-oss-20b` on Groq

## Experiments

| Experiment | Result | Decision |
|---|---|---|
| Reranking with a cross-encoder | No measurable gain, about 4 s slower | Off by default |
| Multilingual embeddings (`multilingual-e5-small`, int8) | See [search.md](docs/search.md#multilingual-embedding-experiment-2026-12-20) | Not adopted; awaiting review |

## Open decisions

1. **Before a large extraction run:** raise the 6,000-character limit to 10,000? Stop the title
   rule from reading "manager" as `lead`? Add missing skill aliases? Details are in
   [ingestion.md](docs/ingestion.md#first-live-check-2026-12-20).
2. **Extraction volume.** The free Groq plan allows 100 requests a day, shared with search, and the
   sources publish 300 to 400 postings a day. Extract a fixed set, or use a paid plan?
3. **Embedding model.** Keep the current one, or test further?

## Evaluation labels

| File in `evals/data/` | Labels | Made by | Reviewed by a human |
|---|---|---|---|
| `search_labels.json` | 1,026 query and job pairs | AI assistant | 0 |
| `search_labels_multilingual_extra.json` | 229 pairs, not graded blind | AI assistant | 0 |
| `extraction_labels.json` | 5 postings | AI assistant | 0 |
| `query_understanding_cases.json` | 8 queries | AI assistant | 0 |

Until a human reviews a sample, scores compare methods with each other and aren't
evidence of real-world quality. Labels reviewed by a human should go in a separate file or
carry a `human_reviewed` mark.
