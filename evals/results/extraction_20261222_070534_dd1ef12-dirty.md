# extraction: extraction/default

2026-12-22T07:05:34+00:00, commit `dd1ef12-dirty` (uncommitted changes), corpus `ac6aa4ed1f2a-40644c39effb`, seed 0.

Datasets: `extraction_pilot_sample@768e4af2da85`, `extraction_pilot_labels_ai@451f5c49611d`

Counts: examples 40, scored 20, excluded 20, failed 0

## Results

```json
{
 "model answer": {
  "skills": {
   "precision": 0.8807339449541285,
   "recall": 0.8807339449541285,
   "f1": 0.8807339449541285,
   "required_precision": 0.7634408602150538,
   "required_recall": 0.8452380952380952,
   "required_f1": 0.8022598870056498
  },
  "fields": {
   "seniority": {
    "accuracy": 0.8823529411764706,
    "missing_rate": 0.0,
    "unsupported_rate": 0.11764705882352941
   },
   "remote_type": {
    "accuracy": 0.6666666666666666,
    "missing_rate": 0.05555555555555555,
    "unsupported_rate": 0.2222222222222222
   },
   "employment_type": {
    "accuracy": 0.9473684210526315,
    "missing_rate": 0.05263157894736842,
    "unsupported_rate": 0.0
   },
   "salary_min": {
    "accuracy": 1.0,
    "missing_rate": 0.0,
    "unsupported_rate": 0.0
   },
   "salary_max": {
    "accuracy": 1.0,
    "missing_rate": 0.0,
    "unsupported_rate": 0.0
   },
   "salary_currency": {
    "accuracy": 1.0,
    "missing_rate": 0.0,
    "unsupported_rate": 0.0
   },
   "salary_period": {
    "accuracy": 0.85,
    "missing_rate": 0.0,
    "unsupported_rate": 0.15
   }
  }
 },
 "after grounding": {
  "skills": {
   "precision": 0.8888888888888888,
   "recall": 0.8807339449541285,
   "f1": 0.8847926267281107,
   "required_precision": 0.7717391304347826,
   "required_recall": 0.8452380952380952,
   "required_f1": 0.8068181818181818
  },
  "fields": {
   "seniority": {
    "accuracy": 1.0,
    "missing_rate": 0.0,
    "unsupported_rate": 0.0
   },
   "remote_type": {
    "accuracy": 0.8333333333333334,
    "missing_rate": 0.16666666666666666,
    "unsupported_rate": 0.0
   },
   "employment_type": {
    "accuracy": 0.8947368421052632,
    "missing_rate": 0.10526315789473684,
    "unsupported_rate": 0.0
   },
   "salary_min": {
    "accuracy": 1.0,
    "missing_rate": 0.0,
    "unsupported_rate": 0.0
   },
   "salary_max": {
    "accuracy": 1.0,
    "missing_rate": 0.0,
    "unsupported_rate": 0.0
   },
   "salary_currency": {
    "accuracy": 1.0,
    "missing_rate": 0.0,
    "unsupported_rate": 0.0
   },
   "salary_period": {
    "accuracy": 0.95,
    "missing_rate": 0.05,
    "unsupported_rate": 0.0
   }
  }
 }
}
```

## Metric definitions

- **skills precision / recall / f1**: over vocabulary skills linked from the answer versus the label; None if nothing was predicted (precision) or expected (recall)
- **fields accuracy**: right / judged fields (fields the label skips aren't counted)
- **missing_rate**: stated in the posting but not extracted, over judged fields
- **unsupported_rate**: extracted although the label says it isn't stated

## Where the labels come from

- extraction_pilot_labels_ai: AI-generated labels. written by an AI assistant (Claude)

## Limitations

- extraction_pilot_sample: scores on it are optimistic
- extraction_pilot_labels_ai: not reviewed by a human
- extraction_pilot_labels_ai: same assistant as the automated review
- scores cached model answers for the pilot postings; no new LLM call
- the pilot postings were inspected while rules and vocabulary changed
