# recommendations: recommendations/default

2026-12-22T07:05:47+00:00, commit `dd1ef12-dirty` (uncommitted changes), corpus `ac6aa4ed1f2a-40644c39effb`, seed 0.

Datasets: `recommendation_profiles@cfc85ccb6dfd`, `recommendation_labels_ai@d0d8919ac974`

Counts: examples 10, scored 0, excluded 7, failed 3

## Results

```json
{
 "status": "incomplete: no metrics reported",
 "needs_judgement": {
  "backend": [
   "arbeitnow:senior-data-analyst-customer-value-germany-234710"
  ],
  "data_ml": [
   "arbeitnow:senior-data-analyst-customer-value-germany-234710"
  ],
  "student": [
   "arbeitnow:senior-data-analyst-customer-value-germany-234710"
  ]
 }
}
```

## Metric definitions

- **needs_judgement**: jobs a compared ranking now puts in its top 10 that have no label (listed per profile)

## Where the labels come from

- recommendation_profiles: no labels (inputs only). 8 with the original project's titles and skills; places, pay and 2 more profiles added on 2026-12-20
- recommendation_labels_ai: AI-generated labels. judged on role (0-2), place and level by an AI assistant (Claude) on 2026-12-20, shuffled, system hidden

## Limitations

- recommendation_profiles: invented, not real users
- recommendation_profiles: 10 profiles: intervals are wide
- recommendation_labels_ai: not reviewed by a human
- recommendation_labels_ai: only jobs some compared system put in its top 10 are judged
- recommendation_labels_ai: place and level are also weighted ranking features, which may favour the weighted ranking
- the rankings changed since the labels were made (more extracted skills), so the earlier figures can't be reproduced on the current features without new judgements
