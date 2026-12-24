# extraction_final: extraction_final/default

2026-12-24T19:40:25+00:00, commit `7ee8cd5` (clean), corpus `ac6aa4ed1f2a-f30d444a41df`, seed 0.

Datasets: `extraction_holdout@6591aa62dd5b`, `extraction_holdout_labels_ai@225f1a5b017c`

Counts: examples 60, scored 33, excluded 0, failed 0

## Results

```json
{
 "validity": {
  "sent": 60,
  "valid": 60,
  "rate": 1.0,
  "first_try": 60,
  "after_retry": 0
 },
 "skills": {
  "A: model answer": {
   "all": {
    "precision": 0.4070631970260223,
    "recall": 0.5983606557377049,
    "f1": 0.4845132743362832,
    "right": 219,
    "extra": 319,
    "missed": 147
   },
   "required": {
    "precision": 0.38478747203579416,
    "recall": 0.5830508474576271,
    "f1": 0.46361185983827496,
    "right": 172,
    "extra": 275,
    "missed": 123
   },
   "preferred": {
    "precision": 0.29523809523809524,
    "recall": 0.43661971830985913,
    "f1": 0.35227272727272735,
    "right": 31,
    "extra": 74,
    "missed": 40
   }
  },
  "B: after grounding": {
   "all": {
    "precision": 0.4149139579349904,
    "recall": 0.592896174863388,
    "f1": 0.4881889763779528,
    "right": 217,
    "extra": 306,
    "missed": 149
   },
   "required": {
    "precision": 0.39400921658986177,
    "recall": 0.5796610169491525,
    "f1": 0.4691358024691358,
    "right": 171,
    "extra": 263,
    "missed": 124
   },
   "preferred": {
    "precision": 0.30392156862745096,
    "recall": 0.43661971830985913,
    "f1": 0.3583815028901734,
    "right": 31,
    "extra": 71,
    "missed": 40
   }
  },
  "C: after vocabulary": {
   "all": {
    "precision": 0.8666666666666667,
    "recall": 0.7878787878787878,
    "f1": 0.8253968253968254,
    "right": 78,
    "extra": 12,
    "missed": 21
   },
   "required": {
    "precision": 0.7906976744186046,
    "recall": 0.8,
    "f1": 0.7953216374269007,
    "right": 68,
    "extra": 18,
    "missed": 17
   },
   "preferred": {
    "precision": 0.75,
    "recall": 0.21428571428571427,
    "f1": 0.3333333333333333,
    "right": 3,
    "extra": 1,
    "missed": 11
   }
  }
 },
 "fields": {
  "A: model answer": {
   "seniority": {
    "accuracy": 0.9393939393939394,
    "missing_rate": 0.06060606060606061,
    "unsupported_rate": 0.0,
    "right": 31,
    "missed": 2
   },
   "remote_type": {
    "accuracy": 0.8484848484848485,
    "missing_rate": 0.0,
    "unsupported_rate": 0.15151515151515152,
    "right": 28,
    "invented": 5
   },
   "employment_type": {
    "accuracy": 0.9696969696969697,
    "missing_rate": 0.030303030303030304,
    "unsupported_rate": 0.0,
    "right": 32,
    "missed": 1
   },
   "salary_min": {
    "accuracy": 1.0,
    "missing_rate": 0.0,
    "unsupported_rate": 0.0,
    "right": 33
   },
   "salary_max": {
    "accuracy": 1.0,
    "missing_rate": 0.0,
    "unsupported_rate": 0.0,
    "right": 33
   },
   "salary_currency": {
    "accuracy": 1.0,
    "missing_rate": 0.0,
    "unsupported_rate": 0.0,
    "right": 33
   },
   "salary_period": {
    "accuracy": 0.8787878787878788,
    "missing_rate": 0.0,
    "unsupported_rate": 0.12121212121212122,
    "right": 29,
    "invented": 4
   }
  },
  "B: after grounding": {
   "seniority": {
    "accuracy": 0.9393939393939394,
    "missing_rate": 0.06060606060606061,
    "unsupported_rate": 0.0,
    "right": 31,
    "missed": 2
   },
   "remote_type": {
    "accuracy": 0.9696969696969697,
    "missing_rate": 0.030303030303030304,
    "unsupported_rate": 0.0,
    "right": 32,
    "missed": 1
   },
   "employment_type": {
    "accuracy": 0.9696969696969697,
    "missing_rate": 0.030303030303030304,
    "unsupported_rate": 0.0,
    "right": 32,
    "missed": 1
   },
   "salary_min": {
    "accuracy": 1.0,
    "missing_rate": 0.0,
    "unsupported_rate": 0.0,
    "right": 33
   },
   "salary_max": {
    "accuracy": 1.0,
    "missing_rate": 0.0,
    "unsupported_rate": 0.0,
    "right": 33
   },
   "salary_currency": {
    "accuracy": 1.0,
    "missing_rate": 0.0,
    "unsupported_rate": 0.0,
    "right": 33
   },
   "salary_period": {
    "accuracy": 1.0,
    "missing_rate": 0.0,
    "unsupported_rate": 0.0,
    "right": 33
   }
  }
 },
 "unknown_handling": {
  "remote_type_kept_null": 19,
  "employment_type_kept_null": 29,
  "salary_min_kept_null": 27,
  "salary_max_kept_null": 27,
  "salary_currency_kept_null": 27,
  "salary_period_kept_null": 31,
  "seniority_kept_null": 18
 },
 "grounding_changes": {
  "right->missed": 1,
  "invented->right": 9
 },
 "vocabulary": {
  "label_skills": 366,
  "label_outside_vocabulary": 266,
  "answer_mentions": 536,
  "answer_unmatched": 447,
  "employer_named": 1
 },
 "subgroups": {
  "language=Dutch": {
   "postings": 1,
   "skills_C": {
    "precision": null,
    "recall": null,
    "f1": null,
    "right": 0,
    "extra": 0,
    "missed": 0
   },
   "field_accuracy": 1.0
  },
  "language=English": {
   "postings": 22,
   "skills_C": {
    "precision": 0.85,
    "recall": 0.7640449438202247,
    "f1": 0.8047337278106509,
    "right": 68,
    "extra": 12,
    "missed": 21
   },
   "field_accuracy": 0.9805194805194806
  },
  "language=French": {
   "postings": 2,
   "skills_C": {
    "precision": 1.0,
    "recall": 1.0,
    "f1": 1.0,
    "right": 5,
    "extra": 0,
    "missed": 0
   },
   "field_accuracy": 1.0
  },
  "language=German": {
   "postings": 8,
   "skills_C": {
    "precision": 1.0,
    "recall": 1.0,
    "f1": 1.0,
    "right": 5,
    "extra": 0,
    "missed": 0
   },
   "field_accuracy": 0.9821428571428571
  },
  "length=long (>6k)": {
   "postings": 9,
   "skills_C": {
    "precision": 0.5454545454545454,
    "recall": 0.631578947368421,
    "f1": 0.5853658536585366,
    "right": 12,
    "extra": 10,
    "missed": 7
   },
   "field_accuracy": 0.9682539682539683
  },
  "length=medium (3-6k)": {
   "postings": 17,
   "skills_C": {
    "precision": 0.96,
    "recall": 0.7741935483870968,
    "f1": 0.8571428571428571,
    "right": 48,
    "extra": 2,
    "missed": 14
   },
   "field_accuracy": 1.0
  },
  "length=short (<3k)": {
   "postings": 7,
   "skills_C": {
    "precision": 1.0,
    "recall": 1.0,
    "f1": 1.0,
    "right": 18,
    "extra": 0,
    "missed": 0
   },
   "field_accuracy": 0.9591836734693877
  },
  "source=arbeitnow": {
   "postings": 24,
   "skills_C": {
    "precision": 0.8771929824561403,
    "recall": 0.8064516129032258,
    "f1": 0.8403361344537815,
    "right": 50,
    "extra": 7,
    "missed": 12
   },
   "field_accuracy": 0.9761904761904762
  },
  "source=jobicy": {
   "postings": 9,
   "skills_C": {
    "precision": 0.8484848484848485,
    "recall": 0.7567567567567568,
    "f1": 0.8000000000000002,
    "right": 28,
    "extra": 5,
    "missed": 9
   },
   "field_accuracy": 1.0
  }
 },
 "errors": {
  "scored": 33,
  "unlabelled_or_skipped": 27
 },
 "acceptance": {
  "validity_rate": {
   "value": 1.0,
   "min": 0.95,
   "passed": true
  },
  "skills_C_precision": {
   "value": 0.8666666666666667,
   "min": 0.8,
   "passed": true
  },
  "skills_C_recall": {
   "value": 0.7878787878787878,
   "min": 0.6,
   "passed": true
  },
  "seniority_accuracy": {
   "value": 0.9393939393939394,
   "min": 0.75,
   "passed": true
  },
  "remote_type_accuracy": {
   "value": 0.9696969696969697,
   "min": 0.8,
   "passed": true
  },
  "employment_type_accuracy": {
   "value": 0.9696969696969697,
   "min": 0.8,
   "passed": true
  },
  "invented_rate_after_grounding": {
   "value": 0.0,
   "max": 0.05,
   "passed": true
  }
 }
}
```

Per-unit rows (keys ending in `_rows`) are only in the JSON file.

## Metric definitions

- **validity**: answers that parsed against the schema (first try or after the one retry) over postings sent; provider errors are counted apart
- **skills A/B**: exact match of skill names after lower-casing and punctuation removal, answer versus label, with no vocabulary
- **skills C**: vocabulary skills linked from the answer versus vocabulary skills linked from the label (what production stores); label skills outside the vocabulary are reported as vocabulary misses, not model misses
- **precision / recall / f1**: micro-averaged over all postings; None when the denominator is 0; required and preferred skills are also scored alone
- **field accuracy**: right / judged (a field in the label's skip list is not judged)
- **invented**: a value given although the label says the posting doesn't state one (unsupported attribute)
- **wrong**: a value given where the posting states a different one (incorrect attribute)
- **missed**: no value although the posting states one
- **unknown handling**: postings whose label is null for a field and the answer is also null

## Where the labels come from

- extraction_holdout_labels_ai: AI-generated labels. written by an AI assistant (Claude) from the posting text after the Phase 7C protocol freeze and before any model answer existed

## Limitations

- extraction_holdout: not unseen by the whole project
- extraction_holdout: use once, after rules, prompt and vocabulary are frozen; a changed system needs a new set
- extraction_holdout_labels_ai: not reviewed by a human
- extraction_holdout_labels_ai: one labeller, so no agreement figure
- extraction_holdout_labels_ai: the same assistant designed the pipeline being scored
- all postings answered
- labels by one AI assistant, not human-verified; 29 titles seen earlier for search
- one model answer per posting; no repeat runs

Usage: {'postings': 60, 'requests': 60, 'input_tokens': 126786, 'output_tokens': 18392, 'tokens_per_posting': 2419.633333333333, 'estimated_cost_usd': 0.028175, 'estimated_cost_per_valid_extraction': 0.000469579, 'latency_s': {'median': 0.995, 'p95': 1.406, 'calls': 60}}
