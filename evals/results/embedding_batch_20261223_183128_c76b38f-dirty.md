# Embedding batch size (2026-12-23T18:31:28+00:00, c76b38f-dirty)

64 synthetic texts of 2,000 characters, 3 repeats, one fresh process per size; {'platform': 'Linux-6.8.0-117-generic-aarch64-with-glibc2.41', 'python': '3.12.16', 'cpus': 4}.

| batch | peak MB | after model load MB | added by embedding MB | median s | max |diff| vs 64 | min cosine vs 64 | same top-5 neighbours as 64 |
|---|---|---|---|---|---|---|---|
| 64 | 2050.2 | 214.5 | 1835.7 | 4.321 | 0.00e+00 | 1.000000 | 64/64 |
| 32 | 1135.3 | 214.7 | 920.6 | 4.558 | 0.00e+00 | 1.000000 | 64/64 |
| 16 | 678.8 | 217.5 | 461.3 | 4.69 | 4.69e-04 | 0.999996 | 62/64 |
| 8 | 448.2 | 214.8 | 233.4 | 4.483 | 6.43e-04 | 0.999995 | 54/64 |

