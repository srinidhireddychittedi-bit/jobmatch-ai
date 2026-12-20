# Shortening descriptions: 2026-12-20T08:30:23+00:00

Commit `d849825-dirty`, dataset `3d5e481a0432`, 1213 postings.

"Relevant paragraphs" selects with the same patterns that this table counts, so its row is flattered.

| What the model sees | All salary mentions kept | Skills kept | Cut | Mean length |
|---|---|---|---|---|
| first 6,000 (before) | 255 of 321 | 0.967 | 348 | 4557 |
| first 8,000 | 309 of 321 | 0.992 | 122 | 4915 |
| first 10,000 (chosen) | 318 of 321 | 0.997 | 44 | 5037 |
| first 12,000 | 321 of 321 | 0.999 | 11 | 5076 |
| first 4,500 + last 1,500 | 253 of 321 | 0.926 | 348 | 4557 |
| first 3,000 + last 3,000 | 290 of 321 | 0.896 | 348 | 4557 |
| first 8,000 + last 2,000 | 316 of 321 | 0.999 | 44 | 5037 |
| relevant paragraphs, 6,000 | 295 of 321 | 1.000 | 348 | 4544 |
