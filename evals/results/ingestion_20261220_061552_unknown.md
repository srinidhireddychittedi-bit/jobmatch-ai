# Ingestion run: 2026-12-20T06:15:52+00:00

Commit `unknown`. Runs started at or after 2026-12-20T06:10:00+00:00. Command: `sync_all with no LLM, via a recording script`.

| Source | Status | Fetched | New | Extracted | Embedded | Dupes | Failed | Tokens in/out | Cost (USD) | Duration (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| remotive | succeeded | 13 | 13 | 0 | 13 | 0 | 0 | 0/0 | 0.0000 | 2.4 |
| arbeitnow | succeeded | 900 | 900 | 0 | 900 | 0 | 0 | 0/0 | 0.0000 | 168.3 |
| jobicy | succeeded | 300 | 300 | 0 | 300 | 3 | 0 | 0/0 | 0.0000 | 53.8 |
| remotive | succeeded | 13 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0.0000 | 0.1 |
| arbeitnow | succeeded | 900 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0.0000 | 4.4 |
| jobicy | succeeded | 300 | 0 | 0 | 0 | 0 | 0 | 0/0 | 0.0000 | 3.5 |

## Index after the run

| Metric | Value |
|---|---|
| active_jobs | 1213 |
| active_unique_jobs | 1212 |
| duplicates_marked | 1 |
| companies | 603 |
| jobs_extracted | 0 |
| jobs_with_embedding | 1213 |
| jobs_with_any_skill | 46 |
| jobs_with_salary | 166 |
| jobs_with_seniority | 728 |
| jobs_with_remote_type | 369 |

## Notes

First real sync of jobmatch-ai. The first three runs are live; the last three replay the recorded responses to test idempotency without calling the sources again. No LLM key was configured, so nothing was extracted. The jobicy run marked 3 duplicates; 2 were false matches, so the rule was tightened and deduplication rerun, which is why the index below shows 1.
