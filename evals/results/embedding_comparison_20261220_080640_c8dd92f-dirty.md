# Multilingual embedding experiment: 2026-12-20T08:06:40+00:00

Commit `c8dd92f-dirty`. 1212 searchable jobs (223 German), 44 queries. Nothing was written to the database. **All relevance labels were made by an AI assistant; none were reviewed by a human.**

## Cost

|  | bge-small-en-v1.5 | multilingual-e5-small |
|---|---|---|
| load_seconds | 0.31 | 0.71 |
| query_ms_median | 5.57 | 2.57 |
| query_ms_p95 | 8.04 | 3.82 |
| document_ms_mean | 126.0 | 73.4 |
| memory_mb_before_load | 78 | 78 |
| memory_mb_loaded | 345 | 733 |
| memory_mb_after_queries | 346 | 734 |
| memory_mb_peak | 374 | 750 |
| model_file_mb | 66.5 | 118.3 |
| tokenizer_mb | 0.7 | 17.1 |
| dimensions | 384 | 384 |
| mean_document_tokens | 425 | 448 |
| documents_at_token_limit | 333 | 32 |
| machine_load_average | 7.0 | 7.0 |

## Scores: original labels

| Queries | System | NDCG@10 | Recall@10 | MRR | NDCG@10, graded results only | Ungraded in top 10s | Relevant German jobs found | Other relevant jobs found |
|---|---|---|---|---|---|---|---|---|
| all (43) | vector, bge-small-en-v1.5 | 0.626 | 0.492 | 0.752 | 0.626 | 0 | 63/111 | 219/493 |
| all (43) | hybrid, bge-small-en-v1.5 | 0.681 | 0.552 | 0.799 | 0.681 | 0 | 62/111 | 248/493 |
| all (43) | vector, multilingual-e5-small | 0.507 | 0.352 | 0.657 | 0.673 | 176 | 39/111 | 168/493 |
| all (43) | hybrid, multilingual-e5-small | 0.605 | 0.447 | 0.719 | 0.674 | 93 | 46/111 | 217/493 |
| English queries (38) | vector, bge-small-en-v1.5 | 0.644 | 0.509 | 0.759 | 0.644 | 0 | 42/83 | 219/451 |
| English queries (38) | hybrid, bge-small-en-v1.5 | 0.699 | 0.567 | 0.799 | 0.699 | 0 | 37/83 | 248/451 |
| English queries (38) | vector, multilingual-e5-small | 0.501 | 0.351 | 0.656 | 0.681 | 155 | 20/83 | 166/451 |
| English queries (38) | hybrid, multilingual-e5-small | 0.607 | 0.454 | 0.708 | 0.680 | 75 | 25/83 | 215/451 |
| German queries (5) | vector, bge-small-en-v1.5 | 0.487 | 0.370 | 0.700 | 0.487 | 0 | 21/28 | 0/42 |
| German queries (5) | hybrid, bge-small-en-v1.5 | 0.544 | 0.437 | 0.800 | 0.544 | 0 | 25/28 | 0/42 |
| German queries (5) | vector, multilingual-e5-small | 0.556 | 0.357 | 0.667 | 0.614 | 21 | 19/28 | 2/42 |
| German queries (5) | hybrid, multilingual-e5-small | 0.585 | 0.397 | 0.800 | 0.631 | 18 | 21/28 | 2/42 |
| English half of the pairs (4) | vector, bge-small-en-v1.5 | 0.426 | 0.307 | 0.550 | 0.426 | 0 | 1/18 | 15/42 |
| English half of the pairs (4) | hybrid, bge-small-en-v1.5 | 0.425 | 0.428 | 0.342 | 0.425 | 0 | 1/18 | 21/42 |
| English half of the pairs (4) | vector, multilingual-e5-small | 0.403 | 0.279 | 0.500 | 0.440 | 12 | 1/18 | 14/42 |
| English half of the pairs (4) | hybrid, multilingual-e5-small | 0.411 | 0.368 | 0.327 | 0.432 | 5 | 1/18 | 18/42 |
| German half of the pairs (4) | vector, bge-small-en-v1.5 | 0.395 | 0.263 | 0.625 | 0.395 | 0 | 13/18 | 0/42 |
| German half of the pairs (4) | hybrid, bge-small-en-v1.5 | 0.477 | 0.346 | 0.750 | 0.477 | 0 | 17/18 | 0/42 |
| German half of the pairs (4) | vector, multilingual-e5-small | 0.518 | 0.296 | 0.583 | 0.550 | 18 | 13/18 | 2/42 |
| German half of the pairs (4) | hybrid, multilingual-e5-small | 0.559 | 0.346 | 0.750 | 0.574 | 15 | 15/18 | 2/42 |

NDCG@10, multilingual minus current (95% paired bootstrap):

| Comparison | Difference | 95% interval |
|---|---|---|
| vector, all | -0.118 | -0.186 to -0.053 |
| vector, English queries | -0.143 | -0.216 to -0.076 |
| vector, German queries | 0.069 | -0.041 to 0.168 |
| hybrid, all | -0.077 | -0.135 to -0.023 |
| hybrid, English queries | -0.092 | -0.158 to -0.033 |
| hybrid, German queries | 0.042 | -0.049 to 0.122 |

## Scores: original labels plus the newly graded results

| Queries | System | NDCG@10 | Recall@10 | MRR | NDCG@10, graded results only | Ungraded in top 10s | Relevant German jobs found | Other relevant jobs found |
|---|---|---|---|---|---|---|---|---|
| all (43) | vector, bge-small-en-v1.5 | 0.606 | 0.439 | 0.752 | 0.606 | 0 | 63/121 | 219/560 |
| all (43) | hybrid, bge-small-en-v1.5 | 0.661 | 0.493 | 0.799 | 0.661 | 0 | 62/121 | 248/560 |
| all (43) | vector, multilingual-e5-small | 0.576 | 0.408 | 0.668 | 0.576 | 0 | 44/121 | 226/560 |
| all (43) | hybrid, multilingual-e5-small | 0.629 | 0.456 | 0.725 | 0.629 | 0 | 52/121 | 245/560 |
| English queries (38) | vector, bge-small-en-v1.5 | 0.623 | 0.452 | 0.759 | 0.623 | 0 | 42/88 | 219/514 |
| English queries (38) | hybrid, bge-small-en-v1.5 | 0.677 | 0.506 | 0.799 | 0.677 | 0 | 37/88 | 248/514 |
| English queries (38) | vector, multilingual-e5-small | 0.574 | 0.412 | 0.668 | 0.574 | 0 | 20/88 | 223/514 |
| English queries (38) | hybrid, multilingual-e5-small | 0.630 | 0.462 | 0.715 | 0.630 | 0 | 26/88 | 242/514 |
| German queries (5) | vector, bge-small-en-v1.5 | 0.480 | 0.336 | 0.700 | 0.480 | 0 | 21/33 | 0/46 |
| German queries (5) | hybrid, bge-small-en-v1.5 | 0.537 | 0.396 | 0.800 | 0.537 | 0 | 25/33 | 0/46 |
| German queries (5) | vector, multilingual-e5-small | 0.591 | 0.381 | 0.667 | 0.591 | 0 | 24/33 | 3/46 |
| German queries (5) | hybrid, multilingual-e5-small | 0.621 | 0.417 | 0.800 | 0.621 | 0 | 26/33 | 3/46 |
| English half of the pairs (4) | vector, bge-small-en-v1.5 | 0.426 | 0.292 | 0.550 | 0.426 | 0 | 1/22 | 15/45 |
| English half of the pairs (4) | hybrid, bge-small-en-v1.5 | 0.425 | 0.407 | 0.342 | 0.425 | 0 | 1/22 | 21/45 |
| English half of the pairs (4) | vector, multilingual-e5-small | 0.431 | 0.301 | 0.500 | 0.431 | 0 | 1/22 | 17/45 |
| English half of the pairs (4) | hybrid, multilingual-e5-small | 0.411 | 0.349 | 0.327 | 0.411 | 0 | 1/22 | 18/45 |
| German half of the pairs (4) | vector, bge-small-en-v1.5 | 0.395 | 0.253 | 0.625 | 0.395 | 0 | 13/22 | 0/45 |
| German half of the pairs (4) | hybrid, bge-small-en-v1.5 | 0.477 | 0.328 | 0.750 | 0.477 | 0 | 17/22 | 0/45 |
| German half of the pairs (4) | vector, multilingual-e5-small | 0.546 | 0.310 | 0.583 | 0.546 | 0 | 17/22 | 2/45 |
| German half of the pairs (4) | hybrid, multilingual-e5-small | 0.588 | 0.355 | 0.750 | 0.588 | 0 | 19/22 | 2/45 |

NDCG@10, multilingual minus current (95% paired bootstrap):

| Comparison | Difference | 95% interval |
|---|---|---|
| vector, all | -0.030 | -0.094 to 0.031 |
| vector, English queries | -0.049 | -0.119 to 0.015 |
| vector, German queries | 0.112 | 0.014 to 0.236 |
| hybrid, all | -0.032 | -0.086 to 0.017 |
| hybrid, English queries | -0.047 | -0.106 to 0.005 |
| hybrid, German queries | 0.084 | 0.012 to 0.157 |

## Limits

- Every relevance label was made by an AI assistant, mostly from job titles. No human has reviewed any of them.
- The original labels were pooled from systems that use the current model, so they favour it. The second table adds grades for the new model's results. Those were not graded blind: only the new model found them.
- Grading one model's extra finds also adds relevant jobs that the other missed, so the second table is not neutral either.
- The multilingual model ran from an int8 file built for another processor type. Full precision could score differently and would use more disk and memory.
- Only 5 queries are German, and 4 of them share their needs with English queries.
- Full-text search uses English word stemming in both hybrid systems.
- Speed and memory were measured on one Apple M3 laptop, one text at a time, with other programs running. Compare the models with each other, not with other machines.
