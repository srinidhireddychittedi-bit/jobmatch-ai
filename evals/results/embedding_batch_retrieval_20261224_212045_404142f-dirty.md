# Embedding batch 16 vs 64: search results (2026-12-24T21:20:45+00:00, 404142f-dirty)

Do search results change when postings are embedded in batches of 16 instead of 64, or when both kinds of vector are mixed in one database?

## Vectors

| | largest difference | lowest cosine | identical |
|---|---|---|---|
| b16 vs b64 | 0.000427 | 1.0 | 1189 of 1213 |
| stored vs b64 | 0.000211 | 1.0 | 1206 of 1213 |

## Search, against all vectors re-embedded with batch 64

| versus b64 | method | identical top 10 | NDCG@10 difference [95 % CI] |
|---|---|---|---|
| b16 | fulltext | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| b16 | vector | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| b16 | hybrid | 79 of 80 | -0.0001 [-0.0002, +0.0000] |
| b16 | hybrid_k10 | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| b16 | hybrid_k30 | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| b16 | hybrid_k100 | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| b16 | hybrid_lexical_gate | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| mixed | fulltext | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| mixed | vector | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| mixed | hybrid | 79 of 80 | -0.0001 [-0.0002, +0.0000] |
| mixed | hybrid_k10 | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| mixed | hybrid_k30 | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| mixed | hybrid_k100 | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| mixed | hybrid_lexical_gate | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| stored | fulltext | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| stored | vector | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| stored | hybrid | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| stored | hybrid_k10 | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| stored | hybrid_k30 | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| stored | hybrid_k100 | 80 of 80 | +0.0000 [+0.0000, +0.0000] |
| stored | hybrid_lexical_gate | 80 of 80 | +0.0000 [+0.0000, +0.0000] |

## Limits

- AI-written search labels, not reviewed by a person; queries without a relevant judged job are left out of the means
- one machine (Apple silicon, ONNX via FastEmbed); other CPUs may round differently
- the copy is the development database on the day of the run, not the 7B snapshot
