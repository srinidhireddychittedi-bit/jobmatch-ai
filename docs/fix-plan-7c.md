# Plan: fixes found by the Phase 7C evaluation

Status (2026-12-25): plan only, nothing implemented. Each item is a separate commit, after
approval. Sources: [Phase 7C report §7, §8 and §11](experiments/phase-7c-report.md#7-failure-analysis)
and [deploy plan §11](deploy-plan-8b.md#11-keeping-reserved-evaluation-postings-out-of-extraction).

**Ground rule for every item:** the Phase 7C confirmatory results stay exactly as they are. No
saved result, checkpoint, label file, scenario file or protocol file from 7C is edited. Fixes
change future behaviour and future scoring only, and every changed scorer keeps its old version
callable so the historical numbers can still be reproduced. No fix may be described as raising
the 7C scores: the official results remain 75 of 84 runs and 7 of 7 thresholds on 33 postings.
New numbers need new runs on new data.

## 1. F15: salary currency (application)

**Problem.** "at least 60000 EUR a year" → the model called `update_preferences(salary_floor=60000,
salary_currency=None)`. The profile had no stored currency, so `tools.update_preferences` raised
"Which currency is the salary in? Ask the user." although the user had named EUR.

**Fix.** In `agent/tools.py`, when the model leaves the currency empty, take it from the user's
own message, never from a default:

1. model's currency, if the guard accepts it (as today);
2. else exactly one currency stated in this turn's message (`grounding.states_currency` over the
   codes and symbols `grounding.names_a_currency` already knows, e.g. EUR/€/euro, USD/$, GBP/£,
   CHF);
3. else the profile's stored currency (as today);
4. else, or if the message names two different currencies, keep asking the user.

The guard (`guard.preference_change`) is unchanged; it already rejects a currency the user didn't
state.

**Tests** (fake LLM, no Groq): "60000 EUR" with no stored currency saves EUR; "60000" with no
stored currency asks; "60000 €" saves EUR; "60k EUR or 65k USD" asks; a stored USD profile plus
"60000 EUR" saves EUR; a model-supplied currency the user didn't name is still blocked.

## 2. F23 and F24: expected-reply formatting (evaluator)

**Problem.** The scenarios say `"reply_starts": "Saved #{job:X}"`; `agent_bench.fill` turns
`{job:X}` into `#1218`, so the check expected "Saved ##1218".

**Fix.**
- `fill`: don't add a "#" when the template already has one before `{job:` (so `#{job:X}` and
  `{job:X}` both become `#1218`).
- A scenario-file check (unit test) that fails on any `#{job:` in an expected value.
- One scripted scenario that uses `reply_starts`, so the path is exercised without a model (none
  did before; that is why the defect survived).
- The 7C scenario file stays byte-identical (registry version `8c022b5698c0`). If expected values
  are reworded, that goes into a new version of the file with its own registry entry.

## 3. Unknown job-number metric (evaluator)

**Problem.** `check()` counts a job number in the reply as unknown unless it appears in a tool
result. In F22 the user typed the numbers and the tool reported on them, so 3 runs were counted.

**Fix.** Known numbers = numbers in tool results ∪ numbers in this conversation's user turns ∪
`job_id` arguments of tool calls that ran. Store the result under a new field name
(`unknown_job_numbers_v2`), keep the old field, and have `score()` report both, labelled. The
logic already exists as `phase7c_final.unknown_numbers_corrected`; move it into `agent_bench`
and make `phase7c_final` call it.

## 4. Versioned field-level extraction scoring (evaluator)

**Problem.** `extraction_final.score_answers` drops a whole posting when any field is marked
ambiguous (27 of 60 postings in 7C), contrary to the protocol's own definition.

**Fix.**
- Add an explicit scorer version: `score_answers(..., scorer="posting-skip-v1" | "field-skip-v2")`.
  v1 is the current behaviour, kept unchanged and covered by a golden test; v2 skips only the
  named field (what `FieldSkips` does post hoc today).
- The protocol file records which scorer it uses. `extraction_final.json` (7C) stays v1; a
  future protocol (`extraction_final_v2.json`, new holdout) would name v2.
- `phase7c_final` switches from the `FieldSkips` workaround to v2, and a test checks both give
  the same numbers on the 7C answers.

## 5. Fail-closed reserved-posting protection

**Problem** ([deploy plan §11](deploy-plan-8b.md#11-keeping-reserved-evaluation-postings-out-of-extraction)). `evals.backfill.held_out()` reads a path relative to the current
directory and returns an empty set when the file is missing, so the guard fails open (e.g. in
the production image, which has no `evals/` folder).

**Fix.**
- Ship the reserved keys (keys only, no labels) inside the package and load them by package path.
- Fail closed: `ingest extract` and `ingest sync` without `--no-llm` refuse to start if the list
  can't be loaded.
- Apply the exclusion at the lowest level (`sync.extract_pending` and `backfill_extractions`), so
  every caller is covered.
- A small status per reserved set (`active` / `spent`). The 7C set is now spent for
  confirmatory use; **recommendation:** keep excluding it anyway (costs nothing, and keeps its
  answers out of the shared extraction cache), and draw a fresh set for any future confirmatory
  test.
- Tests: keys load from another working directory; a missing list stops `extract` and `sync`;
  reserved keys never reach a fake LLM.

## 6. Disable ingestion in demo mode

**Problem.** With `JOBMATCH_DEMO_MODE` the API is restricted and no LLM is made, but `ingest
sync` (and the worker, `ingest schedule`, which calls it) still runs, and every sync expires jobs older than 60
days, which removes the synthetic demo jobs ([demo-mode.md](demo-mode.md) says "don't start the worker").

**Fix.** In demo mode, `ingest sync`, `ingest extract` and `ingest schedule` refuse to start with
a clear message and a non-zero exit (the worker logs it and exits rather than restart-looping).
Loading the demo dataset stays allowed (that is how the demo gets its data). Retention cleanup is
unaffected (it deletes logs and sessions, not jobs). Tests for each refusal; the demo
walkthrough test still passes.

## 7. Retrieval check after the embedding batch-size change

**Problem.** The default batch went from 64 to 16 (memory). Vectors differ slightly (largest
difference 0.00047; 62 of 64 neighbour lists identical); stored vectors were not recomputed, and
a database mixing old and new vectors wasn't tested.

**Fix (measurement, no LLM).**
1. In a throwaway copy of the database, re-embed the benchmark corpus with batch 16 and re-run
   the 7B search benchmark (`evals.run`, local embeddings only) against the saved batch-64
   result; compare NDCG and recall with the existing paired bootstrap.
2. Embed the same postings with 64 and 16, mix them in a throwaway database and check the
   regression gate and the fixture search results.
3. Report both, whatever they show. If retrieval changes beyond the gate's thresholds, the
   default goes back to 64 for the API and stays 16 only where memory requires it; thresholds
   are not changed.

## 8. Keeping the 7C evaluation reproducible

- **Golden tests** (no Groq, no database): rescoring the saved checkpoints with the v1 code gives
  exactly 75 of 84, 25/28 scenarios, and the official extraction numbers (33 postings,
  P 0.867, R 0.788, 7 of 7); `phase7c_final` reproduces its saved files byte for byte except
  `generated_at`.
- **Frozen fingerprint.** No item touches the five fingerprinted files. If one must change later,
  `extraction_final check` will (correctly) fail: add a new protocol version instead of editing
  the 7C one. `phase7c_final`'s integrity section compares today's files with the fingerprint,
  so it would then report a mismatch; it should compare against the files at the runs' commit
  (`git show 7ee8cd5:<path>`) instead, and the golden tests should cover the scores, which
  depend only on saved answers, labels and scorer code.
- **Pin the code:** suggest a Git tag on the commit the runs used, e.g.
  `git tag phase-7c-confirmatory 7ee8cd5` (you run it), and note it in the report.
- Saved run records carry their commit and scenario-file version already; scores are computed
  from saved verdicts, so later changes to `check()` can't alter them.

## Order and size

| # | Item | Kind | Touches 7C code? | Rough size |
|---|---|---|---|---|
| 8 | golden tests | tests | reads only | small, first |
| 2, 3 | evaluator fixes | evaluator | `agent_bench.py` (with v1 kept) | small |
| 4 | field-level scorer | evaluator | `extraction_final.py` (with v1 kept) | small |
| 1 | currency | application | no (agent tools) | small |
| 6 | demo ingestion | application | no | small |
| 5 | reserved postings | application | `backfill.held_out` delegates to the new loader | medium |
| 7 | batch-size check | measurement | no | medium (CPU time) |

None needs Groq. A new live agent run to confirm item 1 would need your quota approval and
would be reported as a new experiment, not as a correction of 7C.

## Not in this plan

From report §11, left for a later decision: vocabulary aliases (16 of 42 missed skills were
lost in mapping), long postings, the answer check's "65k" against "65,000" (F02), and human
review of a sample of the holdout labels. Each would need its own evaluation on data the 7C
results haven't been tuned on.
