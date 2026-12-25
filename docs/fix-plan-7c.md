# Plan: fixes found by the Phase 7C evaluation

Approved 2026-12-25 and implemented the same day on branch `phase-7d-ci` (uncommitted, awaiting
review). Sources: [Phase 7C report §7, §8 and §11](experiments/phase-7c-report.md#7-failure-analysis)
and [deploy plan §11](deploy-plan-8b.md#11-keeping-reserved-evaluation-postings-out-of-extraction).
The plan as approved follows the outcome table; where the implementation differs, the table says
how and why.

## Outcome (2026-12-25)

| # | Item | Done | Differs from the plan |
|---|---|---|---|
| 1 | Salary currency | `grounding.stated_currency`, used by `tools.update_preferences`; 9 agent-loop tests and 11 unit cases | also: "$" or "dollars" with a non-dollar stored currency asks instead of reusing it |
| 2 | Expected-reply formatting | `fill` absorbs a "#" before `{job:…}`; regression fixtures R10/R11 check the reply start (version `2f29b8cfc635`) | no "fails on `#{job:`" check: both spellings now mean the same, and the frozen 7C file must keep its two. A golden test checks the fixed template against the saved F23/F24 replies |
| 3 | Unknown job numbers v2 | `agent_bench.unknown_job_numbers_v2`; `agent_bench report` prints v1 and v2 (7C: 3 and 0) | `score()` unchanged and no new saved field: v2 is computed from saved runs, so the official 7C block stays byte-identical. A blocked call's job id stays unknown |
| 4 | Versioned extraction scorer | `posting-skip-v1` / `field-skip-v2`, `scorer_of(protocol)`, `freeze` writes v2; `phase7c_final` uses v2 instead of `FieldSkips` | – (v2 reproduces the saved post-hoc view exactly, checked by `verify`) |
| 5 | Fail-closed reserved postings | `ingest/reserved.py` + `reserved_postings.json`; excluded in `extract_pending`; `extract` and `sync` (with LLM) stop with exit 2 if the list can't be read; `backfill.held_out` delegates | no "evaluation over" override flag; the `status` field is informational |
| 6 | No ingestion in demo mode | `ingest sync` and `ingest extract` stop with exit 2 | the worker doesn't exit (its container would restart in a loop): it logs the refusal each cycle and keeps waiting |
| 7 | Batch-size retrieval check | [experiments/embedding_batch_retrieval.py](../experiments/embedding_batch_retrieval.py), [result](../evals/results/embedding_batch_retrieval_20261224_212045_404142f-dirty.md): 1 of 560 top-10 lists changed, NDCG@10 −0.0001; mixing made no difference | the regression gate uses recorded embeddings, so mixing vectors there would test nothing; four vector versions on a database copy instead |
| 8 | Reproducibility | `tests/test_phase7c_golden.py` (no database), `phase7c_final verify` (read-only), integrity reported instead of raised; the two raw 7C checkpoints are closed (`results.CLOSED_CHECKPOINTS`), and new agent runs take `--checkpoint` | rescoring the extraction needs the 60 postings, which only the development database holds, so that part is the `verify` command, not a CI test. The closed checkpoints were not in the plan: found while checking it (row 8 below) |

### Reproduced before the fix

Each defect was reproduced on a scratch copy of commit 404142f (before the fixes), with the new
tests or a script, without a model. The same steps pass on the fixed code.

| # | On 404142f | Root cause |
|---|---|---|
| 1 | "at least 60000 EUR" with no stored currency: tool error, as in F15. "60000 GBP" with USD stored: saved as 60,000 USD; "$60000" with EUR stored: saved as EUR; "60000 EUR, or 65000 USD": saved as EUR. 6 of the 9 new agent-loop cases fail (one of them only on the wording of the question) | the tool read only the model's `salary_currency` and the stored currency, never the user's words |
| 2 | `fill("Saved #{job:lumen_remote}")` gives `Saved ##1218` | `fill` replaced `{job:…}` with "#123" and kept the "#" in front of it |
| 3 | the 3 final runs flagged are F22 #1–#3; every "unknown" number in them was typed by the user and passed to a tool call that ran | version 1 knew only numbers from tool results |
| 4 | 27 of 60 labels skip at least one field (39 fields); version 1 drops every field of those 27, so 33 postings are scored | a skip anywhere in a label removed the whole posting |
| 5 | `held_out()` run outside the repository returns 0 keys (60 at the root); the API image contains no `evals/` | a relative path, and a missing file meant "nothing reserved" |
| 6 | in demo mode `sync --no-llm`, `extract` and the worker's cycle reach ingestion code; `sync --source demo` stops only because "demo" isn't a sync source | the ingest commands never looked at `JOBMATCH_DEMO_MODE` |
| 7 | not a defect: batch 16 had been measured for memory only | – |
| 8 | a scripted agent run and an extraction run with nothing left to do rewrote both raw 7C files (SHA-256 `e40e22b5…` → `26385b91…`, `4f54470c…` → `df730b25…`) | every run appends a session record and saves the file |

The golden checks were tested by planting faults, one at a time, in a copy of the fixed code:
the official score counting version 2 unknown numbers, the old template, the 7C protocol
defaulting to `field-skip-v2`, one changed byte in the raw agent runs, and the official
extraction view rescored with v2. Each one fails the golden tests or `verify`.

**Found while verifying, outside the plan.** Two existing tests were not deterministic.
`test_ingest_cli.py::test_sync_command_exit_code_after_session_closes` fetched the three real
job boards: since c522773, `run_sync` takes its sources from `enabled_connectors`, which the test
didn't replace (the new reserved-list test had copied it). And
`test_api_reliability.py::test_old_windows_are_deleted` failed about once in 50 runs, because
`ratelimit.hit` deletes old windows itself 2 % of the time. Both tests now replace what they
depend on. A full run with every outbound request refused by a local proxy passes, and no test
tried to reach the network.

The 7C results are unchanged: `verify` reports both saved analyses identical, and no live run
was repeated.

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
