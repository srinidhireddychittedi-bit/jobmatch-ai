# Phase 7C extraction, final (2026-12-24T19:51:07+00:00, 7ee8cd5-dirty)

Labels and expected outcomes were written by an AI assistant (Claude) before the runs and have not been reviewed by a human.

## Integrity

```json
{
 "protocol_frozen_at": "2026-12-22T11:00:42+00:00",
 "protocol_commit": "8839943-dirty",
 "pipeline_unchanged": true,
 "answers": 60,
 "answers_match_holdout_keys": true,
 "inputs_identical_to_what_the_model_saw": "60 of 60",
 "answers_valid_first_try": 60,
 "models": [
  "openai/gpt-oss-20b"
 ],
 "sessions": [
  {
   "started_at": "2026-12-22T12:55:21+00:00",
   "commit": "8211686",
   "working_tree_clean": true,
   "labels_sha": "225f1a5b017c44c2",
   "sent": 35,
   "remaining": 25
  },
  {
   "started_at": "2026-12-23T05:24:36+00:00",
   "commit": "7ee8cd5",
   "working_tree_clean": true,
   "labels_sha": "225f1a5b017c44c2",
   "sent": 25,
   "remaining": 0
  }
 ],
 "labels_sha_matches_sessions": true,
 "vocabulary_database_equals_frozen_file": true
}
```

## Official (frozen scorer)

Postings scored: 33 of 60.

### Acceptance

| criterion | value | rule | met |
|---|---|---|---|
| validity_rate | 1.000 | ≥ 0.95 | yes |
| skills_C_precision | 0.867 | ≥ 0.8 | yes |
| skills_C_recall | 0.788 | ≥ 0.6 | yes |
| seniority_accuracy | 0.939 | ≥ 0.75 | yes |
| remote_type_accuracy | 0.970 | ≥ 0.8 | yes |
| employment_type_accuracy | 0.970 | ≥ 0.8 | yes |
| invented_rate_after_grounding | 0.000 | ≤ 0.05 | yes |

### Skills (micro-averaged; 95 % bootstrap over postings)

| stage | skills | right | extra | missed | precision | recall | F1 |
|---|---|---|---|---|---|---|---|
| A: model answer | all | 219 | 319 | 147 | 0.407 [0.325, 0.499] | 0.598 [0.506, 0.673] | 0.485 [0.403, 0.565] |
| A: model answer | required | 172 | 275 | 123 | 0.385 [0.294, 0.487] | 0.583 [0.476, 0.669] | 0.464 [0.369, 0.555] |
| A: model answer | preferred | 31 | 74 | 40 | 0.295 [0.212, 0.400] | 0.437 [0.293, 0.588] | 0.352 [0.252, 0.460] |
| B: after grounding | all | 217 | 306 | 149 | 0.415 [0.330, 0.509] | 0.593 [0.500, 0.668] | 0.488 [0.405, 0.570] |
| B: after grounding | required | 171 | 263 | 124 | 0.394 [0.300, 0.499] | 0.580 [0.473, 0.665] | 0.469 [0.373, 0.560] |
| B: after grounding | preferred | 31 | 71 | 40 | 0.304 [0.217, 0.418] | 0.437 [0.293, 0.588] | 0.358 [0.254, 0.471] |
| C: after vocabulary | all | 78 | 12 | 21 | 0.867 [0.716, 0.962] | 0.788 [0.683, 0.884] | 0.825 [0.710, 0.903] |
| C: after vocabulary | required | 68 | 18 | 17 | 0.791 [0.620, 0.927] | 0.800 [0.694, 0.895] | 0.795 [0.671, 0.882] |
| C: after vocabulary | preferred | 3 | 1 | 11 | 0.750 [0.000, 1.000] | 0.214 [0.000, 0.600] | 0.333 [0.000, 0.714] |

### Fields (accuracy with 95 % Wilson interval)

| stage | field | judged | right | wrong | missed | invented | accuracy |
|---|---|---|---|---|---|---|---|
| A: model answer | seniority | 33 | 31 | 0 | 2 | 0 | 0.939 [0.804, 0.983] |
| A: model answer | remote_type | 33 | 28 | 0 | 0 | 5 | 0.848 [0.691, 0.933] |
| A: model answer | employment_type | 33 | 32 | 0 | 1 | 0 | 0.970 [0.847, 0.995] |
| A: model answer | salary_min | 33 | 33 | 0 | 0 | 0 | 1.000 [0.896, 1.000] |
| A: model answer | salary_max | 33 | 33 | 0 | 0 | 0 | 1.000 [0.896, 1.000] |
| A: model answer | salary_currency | 33 | 33 | 0 | 0 | 0 | 1.000 [0.896, 1.000] |
| A: model answer | salary_period | 33 | 29 | 0 | 0 | 4 | 0.879 [0.727, 0.952] |
| B: after grounding | seniority | 33 | 31 | 0 | 2 | 0 | 0.939 [0.804, 0.983] |
| B: after grounding | remote_type | 33 | 32 | 0 | 1 | 0 | 0.970 [0.847, 0.995] |
| B: after grounding | employment_type | 33 | 32 | 0 | 1 | 0 | 0.970 [0.847, 0.995] |
| B: after grounding | salary_min | 33 | 33 | 0 | 0 | 0 | 1.000 [0.896, 1.000] |
| B: after grounding | salary_max | 33 | 33 | 0 | 0 | 0 | 1.000 [0.896, 1.000] |
| B: after grounding | salary_currency | 33 | 33 | 0 | 0 | 0 | 1.000 [0.896, 1.000] |
| B: after grounding | salary_period | 33 | 33 | 0 | 0 | 0 | 1.000 [0.896, 1.000] |

Invented rate after grounding: 0.000, Wilson [0.000, 0.016] (treats fields as independent, so it is optimistic).
Grounding: {"skills_removed": 15, "skills_removed_correct": 2, "values_dropped": 26, "dropped_required_skills": 13, "dropped_remote_type": 6, "dropped_salary_period": 4, "dropped_nice_to_have_skills": 3}; field changes {"right->missed": 1, "invented->right": 9}.
Vocabulary: {"label_skills": 366, "label_outside_vocabulary": 266, "answer_mentions": 536, "answer_unmatched": 447, "employer_named": 1}.
Stage C errors by kind (heuristic): {"model miss": 12, "alias gap": 9, "label wording gap": 1, "model extra": 11}.

## POST-HOC: per-field skips, all 60 postings

Postings scored: 60 of 60.

The frozen scorer (extraction_final.score_answers) skips a whole posting when its label's skip list is non-empty. The frozen protocol defines field accuracy as 'right / judged (a field in the label's skip list is not judged)', the label file says '`skip` lists fields too ambiguous to score', and the pilot scorer (extraction_eval.score) skips only the named fields. 27 of 60 postings name at least one skipped field, so 27 postings - all their skills and their other fields - were left out. This view applies the per-field rule to all 60 postings with the same frozen scoring code. It was defined after the official numbers were seen; the thresholds are unchanged.

### Acceptance

| criterion | value | rule | met |
|---|---|---|---|
| validity_rate | 1.000 | ≥ 0.95 | yes |
| skills_C_precision | 0.890 | ≥ 0.8 | yes |
| skills_C_recall | 0.765 | ≥ 0.6 | yes |
| seniority_accuracy | 0.941 | ≥ 0.75 | yes |
| remote_type_accuracy | 0.957 | ≥ 0.8 | yes |
| employment_type_accuracy | 0.960 | ≥ 0.8 | yes |
| invented_rate_after_grounding | 0.003 | ≤ 0.05 | yes |

### Skills (micro-averaged; 95 % bootstrap over postings)

| stage | skills | right | extra | missed | precision | recall | F1 |
|---|---|---|---|---|---|---|---|
| A: model answer | all | 362 | 544 | 266 | 0.400 [0.342, 0.460] | 0.576 [0.514, 0.632] | 0.472 [0.415, 0.527] |
| A: model answer | required | 271 | 453 | 219 | 0.374 [0.308, 0.446] | 0.553 [0.478, 0.619] | 0.446 [0.380, 0.513] |
| A: model answer | preferred | 70 | 136 | 68 | 0.340 [0.252, 0.440] | 0.507 [0.381, 0.627] | 0.407 [0.306, 0.509] |
| B: after grounding | all | 359 | 505 | 269 | 0.416 [0.356, 0.479] | 0.572 [0.509, 0.627] | 0.481 [0.424, 0.537] |
| B: after grounding | required | 269 | 422 | 221 | 0.389 [0.320, 0.464] | 0.549 [0.475, 0.614] | 0.456 [0.388, 0.522] |
| B: after grounding | preferred | 70 | 126 | 68 | 0.357 [0.264, 0.462] | 0.507 [0.381, 0.627] | 0.419 [0.315, 0.523] |
| C: after vocabulary | all | 137 | 17 | 42 | 0.890 [0.800, 0.951] | 0.765 [0.693, 0.830] | 0.823 [0.753, 0.874] |
| C: after vocabulary | required | 114 | 24 | 34 | 0.826 [0.713, 0.915] | 0.770 [0.689, 0.840] | 0.797 [0.714, 0.857] |
| C: after vocabulary | preferred | 15 | 1 | 16 | 0.938 [0.714, 1.000] | 0.484 [0.182, 0.727] | 0.638 [0.296, 0.828] |

### Fields (accuracy with 95 % Wilson interval)

| stage | field | judged | right | wrong | missed | invented | accuracy |
|---|---|---|---|---|---|---|---|
| A: model answer | seniority | 51 | 44 | 1 | 2 | 4 | 0.863 [0.743, 0.932] |
| A: model answer | remote_type | 47 | 40 | 0 | 0 | 7 | 0.851 [0.723, 0.926] |
| A: model answer | employment_type | 50 | 48 | 0 | 2 | 0 | 0.960 [0.865, 0.989] |
| A: model answer | salary_min | 59 | 58 | 0 | 0 | 1 | 0.983 [0.910, 0.997] |
| A: model answer | salary_max | 56 | 56 | 0 | 0 | 0 | 1.000 [0.936, 1.000] |
| A: model answer | salary_currency | 59 | 59 | 0 | 0 | 0 | 1.000 [0.939, 1.000] |
| A: model answer | salary_period | 59 | 53 | 0 | 0 | 6 | 0.898 [0.795, 0.953] |
| B: after grounding | seniority | 51 | 48 | 0 | 3 | 0 | 0.941 [0.841, 0.980] |
| B: after grounding | remote_type | 47 | 45 | 0 | 2 | 0 | 0.957 [0.858, 0.988] |
| B: after grounding | employment_type | 50 | 48 | 0 | 2 | 0 | 0.960 [0.865, 0.989] |
| B: after grounding | salary_min | 59 | 57 | 0 | 1 | 1 | 0.966 [0.885, 0.991] |
| B: after grounding | salary_max | 56 | 56 | 0 | 0 | 0 | 1.000 [0.936, 1.000] |
| B: after grounding | salary_currency | 59 | 58 | 0 | 1 | 0 | 0.983 [0.910, 0.997] |
| B: after grounding | salary_period | 59 | 58 | 0 | 1 | 0 | 0.983 [0.910, 0.997] |

Invented rate after grounding: 0.003, Wilson [0.001, 0.015] (treats fields as independent, so it is optimistic).
Grounding: {"skills_removed": 42, "skills_removed_correct": 3, "values_dropped": 73, "dropped_required_skills": 33, "dropped_employment_type": 3, "dropped_seniority": 5, "dropped_remote_type": 14, "dropped_salary_period": 7, "dropped_nice_to_have_skills": 10, "dropped_salary": 1}; field changes {"invented->right": 17, "right->missed": 5, "wrong->missed": 1}.
Vocabulary: {"label_skills": 628, "label_outside_vocabulary": 447, "answer_mentions": 887, "answer_unmatched": 734, "employer_named": 1}.
Stage C errors by kind (heuristic): {"model miss": 26, "alias gap": 16, "label wording gap": 1, "model extra": 16}.

## Usage

```json
{
 "postings": 60,
 "requests": 60,
 "input_tokens": 126786,
 "output_tokens": 18392,
 "tokens_per_posting": 2419.633333333333,
 "estimated_cost_usd": 0.028175,
 "estimated_cost_per_valid_extraction": 0.000469579,
 "latency_s": {
  "median": 0.995,
  "p95": 1.406,
  "calls": 60
 },
 "estimated_cost_usd_at_listed_price": 0.015027
}
```
