# Recommendation eval: 2026-12-20T17:08:58+00:00

Commit `8866ee5-dirty`, dataset `3d5e481a0432`, vocabulary `516a4788c756`, model `BAAI/bge-small-en-v1.5`. 10 invented candidates, 244 judged pairs, 1213 active jobs, 48 of them with skills.

**Preliminary.** The labels are by an AI assistant and not checked by a person. The place and level labels describe things the weighted ranking also uses, so `fit` favours it.

## Without decisions

| System | NDCG@10 fit | NDCG@10 role | P@10 fit | R@10 fit | Unjudged | Coverage | Companies in 10 | Similarity within a list |
|---|---|---|---|---|---|---|---|---|
| vector | 0.378 | 0.791 | 0.150 | 0.620 | 0.0 | 0.890 | 8.4 | 0.747 |
| vector, company cap | 0.379 | 0.780 | 0.150 | 0.620 | 0.0 | 0.880 | 8.8 | 0.744 |
| original formula | 0.545 | 0.649 | 0.170 | 0.693 | 0.0 | 0.790 | 9.1 | 0.720 |
| original formula, no cap | 0.553 | 0.673 | 0.180 | 0.708 | 0.0 | 0.790 | 8.5 | 0.727 |
| weighted | 0.690 | 0.660 | 0.180 | 0.833 | 0.0 | 0.830 | 9.1 | 0.724 |
| weighted, no cap | 0.671 | 0.681 | 0.180 | 0.833 | 0.0 | 0.840 | 8.8 | 0.727 |
| weighted, no skills | 0.679 | 0.672 | 0.200 | 0.870 | 0.0 | 0.820 | 9.0 | 0.725 |
| weighted, no seniority | 0.601 | 0.658 | 0.170 | 0.812 | 0.0 | 0.800 | 9.1 | 0.725 |
| weighted, no location | 0.418 | 0.797 | 0.150 | 0.646 | 0.0 | 0.870 | 9.0 | 0.741 |
| weighted, no salary | 0.689 | 0.667 | 0.180 | 0.833 | 0.0 | 0.830 | 9.1 | 0.725 |
| weighted, no freshness | 0.700 | 0.667 | 0.190 | 0.849 | 0.0 | 0.830 | 9.1 | 0.724 |

## After 3 saved and 3 dismissed jobs

Those six jobs are removed from the lists and from the ideal order.

| System | NDCG@10 fit | NDCG@10 role | P@10 fit | R@10 fit | Unjudged | Coverage | Companies in 10 | Similarity within a list |
|---|---|---|---|---|---|---|---|---|
| vector | 0.226 | 0.802 | 0.060 | 0.533 | 0.0 | 0.850 | 8.7 | 0.733 |
| weighted | 0.508 | 0.645 | 0.060 | 0.533 | 0.0 | 0.820 | 9.0 | 0.717 |
| personalised | 0.493 | 0.595 | 0.090 | 0.933 | 0.0 | 0.810 | 9.0 | 0.724 |

## Differences in NDCG@10 (95% bootstrap interval over candidates)

| When | Comparison | fit | role |
|---|---|---|---|
| cold | vector, company cap − vector | +0.002 [-0.006, +0.010] | -0.012 [-0.035, +0.008] |
| cold | original formula − vector | +0.167 [+0.057, +0.293] | -0.143 [-0.218, -0.065] |
| cold | original formula, no cap − vector | +0.176 [+0.067, +0.300] | -0.119 [-0.193, -0.043] |
| cold | weighted − vector | +0.312 [+0.156, +0.463] | -0.131 [-0.171, -0.086] |
| cold | weighted, no cap − vector | +0.294 [+0.143, +0.433] | -0.110 [-0.147, -0.070] |
| cold | weighted, no skills − vector | +0.302 [+0.177, +0.421] | -0.120 [-0.169, -0.062] |
| cold | weighted, no seniority − vector | +0.224 [+0.085, +0.357] | -0.133 [-0.173, -0.091] |
| cold | weighted, no location − vector | +0.041 [-0.012, +0.095] | +0.006 [-0.048, +0.072] |
| cold | weighted, no salary − vector | +0.311 [+0.156, +0.459] | -0.125 [-0.164, -0.081] |
| cold | weighted, no freshness − vector | +0.322 [+0.174, +0.466] | -0.124 [-0.163, -0.082] |
| cold | weighted, no cap − weighted | -0.019 [-0.049, +0.000] | +0.021 [+0.000, +0.043] |
| cold | weighted, no skills − weighted | -0.011 [-0.073, +0.037] | +0.012 [-0.013, +0.039] |
| cold | weighted, no seniority − weighted | -0.089 [-0.193, -0.015] | -0.002 [-0.044, +0.038] |
| cold | weighted, no location − weighted | -0.272 [-0.393, -0.140] | +0.137 [+0.089, +0.187] |
| cold | weighted, no salary − weighted | -0.001 [-0.004, +0.000] | +0.007 [+0.000, +0.020] |
| cold | weighted, no freshness − weighted | +0.010 [+0.000, +0.025] | +0.007 [-0.000, +0.020] |
| after | personalised − weighted | -0.015 [-0.154, +0.127] | -0.050 [-0.156, +0.033] |
| after | personalised − vector | +0.267 [+0.128, +0.416] | -0.207 [-0.345, -0.077] |
| after | weighted − vector | +0.282 [+0.170, +0.393] | -0.157 [-0.222, -0.091] |

## Per candidate (NDCG@10 fit)

| Candidate | Good jobs | vector | original formula | weighted | after: weighted | after: personalised |
|---|---|---|---|---|---|---|
| backend | 4 | 0.065 | 0.163 | 0.438 | 0.379 | 0.684 |
| data_ml | 8 | 0.702 | 0.736 | 0.639 | 0.644 | 0.700 |
| devops | 1 | 0.219 | 0.721 | 0.800 | 0.349 | 0.486 |
| frontend | 2 | 0.772 | 0.796 | 0.796 | 0.301 | 0.000 |
| product | 0 | 0.277 | 0.704 | 0.901 | 0.913 | 0.765 |
| customer_success | 3 | 0.318 | 0.612 | 0.807 | 0.486 | 0.182 |
| designer | 1 | 0.000 | 0.000 | 0.356 | n/a | n/a |
| security | 6 | 0.662 | 0.671 | 0.727 | 0.700 | 0.821 |
| accountant | 1 | 0.383 | 0.502 | 0.746 | 0.290 | 0.307 |
| student | 0 | n/a | n/a | n/a | n/a | n/a |

## Time (ms, without loading the model)

| System | Median | p95 |
|---|---|---|
| vector | 33 | 36 |
| weighted | 37 | 41 |
| personalised | 46 | 57 |

## Similarities at the top of their scale (share of the 30 best candidates)

| Compared with | Original band | Band now |
|---|---|---|
| the profile | 0.030 | 0.000 |
| saved jobs | 0.846 | 0.008 |

## What knowing a job's skills changes

122 pairs with known required skills, each ranked again as if they were unknown. Knowing them moved 9 up, 104 down and left 9.
