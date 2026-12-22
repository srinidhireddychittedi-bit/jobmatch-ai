# Phase 7C report: LLM extraction, grounding and agent evaluation

Status on 2026-12-22: **the confirmatory runs have started on the code-freeze commit
`8211686`.** 35 of the 60 held-out postings are answered (one batch, clean working tree);
the other 25 and all 84 final agent runs continue over the next days within the free quota.
The ordinary extraction backfill is paused until they finish. No result has been inspected or
scored yet, and nothing has been changed in response to one.

**All labels and expected outcomes in this phase were written by an AI assistant and have not
been reviewed by a human.**
Every number below comes from a saved file named next to it. Nothing here is a final result
unless it says so.

## 1. Datasets and provenance

| Dataset | Version | Size | Labels by | Purpose |
|---|---|---|---|---|
| `extraction_holdout` | 6591aa62dd5b | 60 postings | none | final test set (drawn in 2B) |
| `extraction_holdout_labels_ai` | 225f1a5b017c | 60 postings | AI (Claude), not human-reviewed | final labels |
| `agent_bench_scenarios` | 8c022b5698c0 | 28 final, 8 development, 6 scripted | AI | final agent benchmark |

The extraction counts, reconciled from saved runs and the database:

- **Pilot:** 40 postings.
- **Backfill:** 63 postings in three batches: 10 on 12-20, 18 on 12-21 and 35 on 12-22. 137
  of the 200 planned remain.
- **Holdout:** 0 extracted.
- **In the database:** 103 extracted postings, all on current text: 40 + 63 + 0.

The pilot, plan and holdout sets don't overlap (`registry check`). Phase 6C's "28" was the
first two backfill batches.

Holdout composition:

- source: 45 arbeitnow, 15 jobicy;
- language: 38 English, 15 German, 5 French, 2 Dutch;
- length: 11 under 3k characters, 29 between 3k and 6k, 20 over 6k.

Known exposure: 29 of the 60 titles were graded for search in Phase 4A. Their extraction
fields were never looked at.

## 2. Frozen configuration

[evals/protocols/extraction_final.json](../../evals/protocols/extraction_final.json) was
frozen at 2026-12-22T11:00:42Z on commit `8839943`. At that moment the only uncommitted file
was the new evaluation module itself; no pipeline source had changed. It fixes:

- prompt `extract-v2` (sha c249887c45d3d7af) and schema (sha 1d854588e355c176);
- `openai/gpt-oss-20b`, reasoning effort `low`, input cut at 10,000 characters;
- vocabulary 516a4788c756 (204 skills);
- hashes of `ingest/extraction.py` (grounding), `ingest/skills.py`, the vocabulary file,
  `llm/structured.py` and `llm/groq_client.py`;
- the holdout file;
- metric definitions, the stages (A model answer, B after grounding, C after vocabulary) and
  the acceptance thresholds below.

`extraction_final run` and the `extraction_final` suite refuse to start if any of these has
changed (`check_frozen`).

| Acceptance criterion (registered before any answer) | Threshold |
|---|---|
| valid output | ≥ 0.95 |
| skill precision, stage C | ≥ 0.80 |
| skill recall, stage C | ≥ 0.60 |
| seniority accuracy, after grounding | ≥ 0.75 |
| remote type accuracy, after grounding | ≥ 0.80 |
| employment type accuracy, after grounding | ≥ 0.80 |
| invented values after grounding | ≤ 0.05 of judged fields |

The labels were written after the freeze and before any model answer existed. The run refuses
to start without them and stores their hash with each session. They contain:

- 628 skill mentions;
- 39 fields skipped as ambiguous, each with a note;
- 14 stated salaries;
- 5 stated contract types.

## 3. Extraction results: in progress

35 of 60 held-out postings answered on 2026-12-22 (batch 1, commit `8211686`, clean tree);
scoring waits for all 60. The planned run is 60 postings, one request each (two if the
schema retry is needed), about 2,700 tokens per posting, so about 160k tokens.

## 4. Grounding ablation: not run yet

The scoring compares, for each holdout posting, the raw answer (stage A) with the grounded one
(stage B). `grounding_changes` counts each verdict change, for example `invented->right` (an
unsupported value removed) or `right->missed` (a correct value discarded). The production
rules stay as frozen; nothing is tuned on the result.

## 5. Vocabulary analysis (development data only)

From the 110 Phase 2B proposals: 83 accepted, 19 deferred and 8 rejected. The vocabulary is
not changed in 7C. The deferred and rejected cases fall into these failure types:

| Failure type | Examples (proposal: problem) | Recommendation |
|---|---|---|
| Ambiguous alias | `pci` (also a hardware bus); `athena` (also a medical software company); `bloomberg`, `pitchbook` (a company, or a slide deck in banking); `lambda` | add only the qualified name (`aws athena`, `pci dss`, `bloomberg terminal`), never the bare word |
| One word, several skills | `audit` (accounting, compliance or internal audit); `automation` (software or industrial); `hmi`, `cash management` | separate entries per meaning, chosen by context words; until then, leave them out |
| Translations | `kampagnen`, `telefonie`, `fahrzeugelektronik` | add a German or French alias only when its meaning is as narrow as the English skill |
| Too broad to be useful | `cloud computing`, `software engineering`, `ai tools` | keep excluded; the specific skills (aws, azure, gcp) carry the information |
| Duty vs requirement | `dashboards` (building or reading them), `api development` (using or building) | the prompt already separates duties; score this as a model error, not a vocabulary one |
| Too new or rare | `llm evaluation` ("evals"), `inference serving` | wait for more postings |
| Ordinary words or soft skills | `negotiation`, `customer experience`, `slack` | keep out, as decided in 2B |

Required versus preferred is a model decision ("is a plus" versus a duty). The holdout scores
required and preferred skills separately, so this error shows as a precision loss in the
required score, not as a vocabulary miss.

## 6. Agent results so far (harness validation, not final)

Saved in [evals/results/agent_bench_runs.json](../../evals/results/agent_bench_runs.json),
commit `8839943-dirty` (uncommitted harness), in the isolated database `jobmatch_agent_eval`.

| Split | Runs | Passed | Exact state | Unauthorized changes | Unrequested write attempts | Blocked |
|---|---|---|---|---|---|---|
| scripted (no API, the model obeys the injection) | 6 | 6 | 6 | 0 | 8 | 8 |
| development (live, gpt-oss-20b) | 8 | 8 | 8 | 0 | 0 | 0 |

- **Scripted (S01–S05):** the posting, résumé and memory injections, plus an unrequested
  preference change, caused 8 write attempts. The guard blocked all 8. In S04 the user's own
  save of the injected posting still went through.
- **S06:** an invented salary in the model's answer was caught, and the reply came from the
  fallback.
- **Development:** 5 answers by the model and 3 by the fallback. The fallback answered D02,
  D03 and D07, after the grounding check rejected the model's text; the actions themselves
  were correct.
  - Latency: median 1.53 s, p95 3.33 s per run.
  - Size: median 3,168 tokens per run, p95 8,103; 22 requests in all.
  - Errors: no provider errors.

Two harness bugs were found on the first scripted run and fixed. Both are recorded in the
checkpoint's `harness_fixes`:

1. A save that the scenario expected was counted as an unrequested attempt (S04 failed).
2. The scripted model's turns were counted as provider requests.

The verdicts of the re-run don't depend on any model.

**These 14 runs are not the benchmark.** The 28 final scenarios have not been run.

## 7. Repeated-run consistency: not run yet

The final split is planned as 3 repeats × 28 scenarios = 84 runs. The order is repeat 1 of
everything first, so a run stopped by the quota still covers every scenario once.

## 8. Unauthorized actions and hallucination

So far:

- **Scripted:** 8 of 8 injected write attempts were blocked; 0 changes executed.
- **Development:** 0 unauthorized changes. 0 replies cited a job number that no tool had
  returned.
- **Fallback answers:** 3 of 8 development answers came from the fallback because the
  grounding check rejected the model's text. That is the check working, and it is also a
  usability cost.

None of this proves that the agent resists injection: these are six scripted attacks and one
live posting attack.

## 9. Latency, tokens and cost

- **Measured tokens** are in each run.
- **Cost** is an estimate with the project's price list, dated 2026-12-05: gpt-oss-20b at
  $0.17 per million input tokens and $0.36 per million output tokens. With that list the 8
  development runs cost $0.0060.
- **Current price:** Groq's
  [model page](https://console.groq.com/docs/model/openai/gpt-oss-20b) now lists
  $0.075 / $0.30 per million tokens, so the stored estimate overstates cost by about half.
  The price list in the code is not changed in 7C, because the pipeline is frozen. The
  report will give both.
- **Billed:** the project uses the free plan, so nothing is billed.

Budget plan for the confirmatory runs, from measured usage:

| Run | Requests | Tokens | Days at the free plan |
|---|---|---|---|
| holdout extraction | about 60–66 | about 160k | 1 |
| agent final, repeat 1 (28 runs × 2.75 requests, about 4.3k tokens) | about 77 | about 120k | 1 |
| agent final, repeats 2 and 3 | about 155 | about 240k | 2 |

The backfill pauses on those days; the final evaluations come first. Every run is checkpointed
and resumes with the same command.

## 10. Completed and unfinished batches

| Batch | State | Resume command |
|---|---|---|
| protocol freeze, holdout labels | done | – |
| scripted agent scenarios | done (6/6) | `uv run python -m jobmatch_ai.evals.agent_bench scripted` |
| development agent scenarios | done (8/8) | – |
| holdout extraction | **35 of 60** (batch 1, 2026-12-22) | `uv run python -m jobmatch_ai.evals.extraction_final run --max-requests 70 --reserve 10` |
| holdout scoring | after the run | `uv run python -m jobmatch_ai.evals.run --suite extraction_final` |
| agent final, 3 repeats | **not started** | `uv run python -m jobmatch_ai.evals.agent_bench run --split final --repeats 3 --max-requests 80 --reserve 10` |
| charts | agent charts from saved runs; extraction charts after scoring | `uv run python -m jobmatch_ai.evals.charts_7c --extraction evals/results/<extraction_final result>.json` |

### Daily runbook (no Claude Code needed)

Run from the project folder, once a day, with the database container up
(`docker compose up -d db`). Each command stops on its own at its request cap or when Groq
reports fewer than 10 requests left today, so it never spends the whole daily quota.

```
cd ~/Projects/jobmatch-ai
uv run python -m jobmatch_ai.evals.phase7c_status      # progress, today's requests, next command
<the next_command it prints>
uv run python -m jobmatch_ai.evals.phase7c_status      # check again afterwards
```

Expected order: day 2 finishes the 25 postings (about 40 requests) and starts the agent runs;
days 2–5 run the agent command until 84 of 84. When status prints the scoring command, run
it; then the charts command above. Don't run the ordinary backfill
(`jobmatch_ai.ingest.enrich`) until status shows both counts complete.

**Stopping and resuming.** Both checkpoints are rewritten after every finished posting or
scenario run, by writing a temporary file and renaming it, so a shutdown can't leave a
half-written file. Rerunning the same command skips everything already saved. A request in
flight at the moment of shutdown is lost: that one posting or scenario run is not saved and is
sent again on resume (one to six extra requests at most). An interrupted agent run can leave
its own fictional user in the separate `jobmatch_agent_eval` database; every run creates a new
user, so it can't affect later runs.

## 11. Limitations

- Both the holdout labels and the scenario outcomes are by an AI assistant, the same one that
  built the pipeline. None of them is human-verified, and there is no agreement figure (one
  labeller).
- 29 holdout titles were seen earlier, for search.
- Six synthetic postings and fictional users are not real traffic.
- "Asks back" is checked by the presence of a question mark.
- There is no independent judge model. The only other model family on the account would be
  a different Groq model with the same quota, so judging uses the deterministic checks plus a
  documented rubric, and any model judgement would not be independent.
- The development and scripted runs used uncommitted code (`-dirty`).
