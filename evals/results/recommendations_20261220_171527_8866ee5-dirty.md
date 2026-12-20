# Recommendation eval: 2026-12-20T17:15:27+00:00

Commit `8866ee5-dirty`, dataset `3d5e481a0432`, vocabulary `516a4788c756`, model `BAAI/bge-small-en-v1.5`. 10 invented candidates, 270 judged pairs, 1213 active jobs, 48 of them with skills.

**Preliminary.** The labels are by an AI assistant and not checked by a person. The place and level labels describe things the weighted ranking also uses, so `fit` favours it.

## Without decisions

| System | NDCG@10 fit | NDCG@10 role | P@10 fit | R@10 fit | Unjudged | Coverage | Companies in 10 | Similarity within a list |
|---|---|---|---|---|---|---|---|---|
| vector | 0.332 | 0.781 | 0.150 | 0.620 | 0.0 | 0.890 | 8.4 | 0.747 |
| vector, company cap | 0.334 | 0.770 | 0.150 | 0.620 | 0.0 | 0.880 | 8.8 | 0.744 |
| original formula | 0.483 | 0.641 | 0.170 | 0.693 | 0.0 | 0.790 | 9.1 | 0.720 |
| original formula, no cap | 0.490 | 0.664 | 0.180 | 0.708 | 0.0 | 0.790 | 8.5 | 0.727 |
| weighted | 0.659 | 0.648 | 0.190 | 0.849 | 0.0 | 0.840 | 9.1 | 0.724 |
| weighted, no cap | 0.643 | 0.669 | 0.190 | 0.849 | 0.0 | 0.850 | 8.8 | 0.728 |
| weighted, no skills | 0.615 | 0.655 | 0.200 | 0.870 | 0.0 | 0.820 | 9.0 | 0.726 |
| weighted, no seniority | 0.549 | 0.657 | 0.180 | 0.828 | 0.0 | 0.820 | 9.0 | 0.726 |
| weighted, no location | 0.380 | 0.795 | 0.150 | 0.646 | 0.0 | 0.860 | 8.8 | 0.742 |
| weighted, no salary | 0.658 | 0.655 | 0.190 | 0.849 | 0.0 | 0.840 | 9.1 | 0.726 |
| weighted, no freshness | 0.666 | 0.649 | 0.190 | 0.849 | 0.0 | 0.840 | 9.1 | 0.724 |

## After 3 saved and 3 dismissed jobs

Those six jobs are removed from the lists and from the ideal order.

| System | NDCG@10 fit | NDCG@10 role | P@10 fit | R@10 fit | Unjudged | Coverage | Companies in 10 | Similarity within a list |
|---|---|---|---|---|---|---|---|---|
| vector | 0.190 | 0.763 | 0.060 | 0.533 | 0.0 | 0.850 | 8.9 | 0.730 |
| weighted | 0.471 | 0.592 | 0.050 | 0.467 | 0.0 | 0.850 | 9.0 | 0.716 |
| personalised | 0.478 | 0.552 | 0.060 | 0.633 | 0.0 | 0.850 | 9.0 | 0.723 |

## Candidates without any stated preference

The original project's test: no place, no remote wish, no pay, judged on the kind of work only.

| System | NDCG@10 role |
|---|---|
| vector | 0.781 |
| original formula | 0.791 |
| original, no cap | 0.797 |
| original, wider band | 0.777 |
| original, no freshness | 0.776 |
| original, no seniority | 0.764 |
| original, no skills | 0.790 |
| weighted | 0.795 |

The same two, measured like the original did: up to three good and three bad jobs are taken from the list of the original formula, then removed from both lists but not from the ideal order.

| System | NDCG@10 role |
|---|---|
| vector | 0.612 |
| original formula | 0.571 |

## Differences in NDCG@10 (95% bootstrap interval over candidates)

| When | Comparison | fit | role |
|---|---|---|---|
| cold | vector, company cap − vector | +0.001 [-0.006, +0.008] | -0.011 [-0.033, +0.008] |
| cold | original formula − vector | +0.151 [+0.048, +0.269] | -0.140 [-0.214, -0.063] |
| cold | original formula, no cap − vector | +0.158 [+0.055, +0.275] | -0.117 [-0.191, -0.042] |
| cold | weighted − vector | +0.327 [+0.186, +0.459] | -0.133 [-0.169, -0.091] |
| cold | weighted, no cap − vector | +0.310 [+0.176, +0.435] | -0.113 [-0.147, -0.074] |
| cold | weighted, no skills − vector | +0.283 [+0.154, +0.411] | -0.126 [-0.175, -0.066] |
| cold | weighted, no seniority − vector | +0.217 [+0.085, +0.349] | -0.124 [-0.161, -0.087] |
| cold | weighted, no location − vector | +0.048 [-0.017, +0.127] | +0.014 [-0.035, +0.075] |
| cold | weighted, no salary − vector | +0.326 [+0.185, +0.457] | -0.126 [-0.162, -0.086] |
| cold | weighted, no freshness − vector | +0.334 [+0.197, +0.464] | -0.132 [-0.168, -0.091] |
| cold | weighted, no cap − weighted | -0.017 [-0.044, +0.000] | +0.021 [+0.000, +0.042] |
| cold | weighted, no skills − weighted | -0.044 [-0.122, +0.020] | +0.007 [-0.018, +0.041] |
| cold | weighted, no seniority − weighted | -0.110 [-0.208, -0.033] | +0.009 [-0.034, +0.046] |
| cold | weighted, no location − weighted | -0.279 [-0.380, -0.171] | +0.147 [+0.103, +0.192] |
| cold | weighted, no salary − weighted | -0.001 [-0.004, +0.000] | +0.007 [+0.000, +0.020] |
| cold | weighted, no freshness − weighted | +0.007 [+0.000, +0.018] | +0.001 [-0.001, +0.003] |
| after | personalised − weighted | +0.006 [-0.083, +0.094] | -0.040 [-0.128, +0.034] |
| after | personalised − vector | +0.288 [+0.192, +0.385] | -0.211 [-0.341, -0.097] |
| after | weighted − vector | +0.282 [+0.170, +0.385] | -0.171 [-0.231, -0.110] |
| biased | original formula − vector | -0.018 [-0.049, +0.008] | -0.042 [-0.092, +0.008] |
| open | original formula − vector | +0.058 [-0.016, +0.143] | +0.009 [-0.045, +0.074] |
| open | original, no cap − vector | +0.057 [-0.014, +0.140] | +0.016 [-0.043, +0.081] |
| open | original, wider band − vector | +0.038 [-0.035, +0.130] | -0.005 [-0.069, +0.067] |
| open | original, no freshness − vector | +0.050 [-0.016, +0.130] | -0.005 [-0.064, +0.064] |
| open | original, no seniority − vector | +0.028 [-0.035, +0.106] | -0.018 [-0.047, +0.013] |
| open | original, no skills − vector | +0.022 [-0.032, +0.082] | +0.009 [-0.049, +0.078] |
| open | weighted − vector | +0.036 [-0.020, +0.113] | +0.014 [-0.035, +0.075] |
| open | original, no cap − original formula | -0.001 [-0.007, +0.006] | +0.007 [-0.011, +0.026] |
| open | original, wider band − original formula | -0.020 [-0.045, +0.003] | -0.014 [-0.032, -0.001] |
| open | original, no freshness − original formula | -0.008 [-0.034, +0.009] | -0.014 [-0.031, +0.000] |
| open | original, no seniority − original formula | -0.030 [-0.075, +0.008] | -0.027 [-0.080, +0.016] |
| open | original, no skills − original formula | -0.036 [-0.137, +0.025] | -0.001 [-0.031, +0.024] |

## Per candidate (NDCG@10 fit)

| Candidate | Good jobs | vector | original formula | weighted | after: weighted | after: personalised |
|---|---|---|---|---|---|---|
| backend | 4 | 0.065 | 0.163 | 0.476 | 0.364 | 0.578 |
| data_ml | 8 | 0.702 | 0.736 | 0.740 | 0.537 | 0.584 |
| devops | 1 | 0.219 | 0.721 | 0.800 | 0.324 | 0.472 |
| frontend | 2 | 0.714 | 0.737 | 0.737 | 0.362 | 0.193 |
| product | 0 | 0.277 | 0.704 | 0.901 | 0.913 | 0.765 |
| customer_success | 3 | 0.318 | 0.612 | 0.887 | 0.486 | 0.317 |
| designer | 1 | 0.000 | 0.000 | 0.356 | n/a | n/a |
| security | 6 | 0.645 | 0.654 | 0.650 | 0.651 | 0.784 |
| accountant | 1 | 0.383 | 0.502 | 0.746 | 0.290 | 0.307 |
| student | 0 | 0.000 | 0.000 | 0.301 | 0.315 | 0.301 |

## Time (ms, without loading the model)

| System | Median | p95 |
|---|---|---|
| vector | 24 | 26 |
| weighted | 27 | 30 |
| personalised | 34 | 37 |

## Similarities at the top of their scale (share of the 30 best candidates)

| Compared with | Original band | Band now |
|---|---|---|
| the profile | 0.030 | 0.000 |
| saved jobs | 0.842 | 0.013 |

## What knowing a job's skills changes

122 pairs with known required skills, each ranked again as if they were unknown. Knowing them moved 28 up, 68 down and left 26.
