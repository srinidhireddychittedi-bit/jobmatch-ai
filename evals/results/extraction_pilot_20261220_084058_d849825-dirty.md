# Extraction pilot: 2026-12-20T08:40:58+00:00

Commit `d849825-dirty`, dataset `3d5e481a0432`, model `openai/gpt-oss-20b`, prompt `extract-v2`. Labels for 19 of 39 postings, written by an AI assistant before the run and **not reviewed by a human**.

The sample was chosen to contain known problem cases, so these figures don't estimate the quality over all postings.

## The live runs

| Measure | `extraction_run_20261220_082840_d849825-dirty.json` | `extraction_run_20261220_084057_d849825-dirty.json` |
|---|---|---|
| postings | 5 | 40 |
| extracted | 5 | 39 |
| from_cache | 1 | 5 |
| requests | 4 | 35 |
| rate_limited | 0 | 0 |
| validation_retries | 0 | 0 |
| input_tokens | 10505 | 78229 |
| output_tokens | 868 | 10707 |
| cost_usd | 0.002098 | 0.017153 |
| median_seconds | 0.9219999999999999 | 0.964 |
| max_seconds | 1.06 | 1.546 |

## Checks on every posting

| Measure | Value |
|---|---|
| postings | 39 |
| skill_mentions | 505 |
| mentions_in_vocabulary | 94 |
| company_names_as_skills | 1 |
| values_dropped | 54 |
| saved | 39 |
| labelled | 19 |

## Compared with the labels: model answer

| Field | right | wrong | missed | invented |
|---|---|---|---|---|
| seniority | 14 | 0 | 0 | 2 |
| remote_type | 11 | 1 | 1 | 4 |
| employment_type | 17 | 0 | 1 | 0 |
| salary_min | 19 | 0 | 0 | 0 |
| salary_max | 19 | 0 | 0 | 0 |
| salary_currency | 19 | 0 | 0 | 0 |
| salary_period | 16 | 0 | 0 | 3 |

Vocabulary skills: precision 0.938, recall 0.738 (45 right, 3 extra, 16 missed). As *required* skills: precision 0.775, recall 0.674.

## Compared with the labels: after grounding

| Field | right | wrong | missed | invented |
|---|---|---|---|---|
| seniority | 15 | 0 | 0 | 1 |
| remote_type | 15 | 0 | 2 | 0 |
| employment_type | 16 | 0 | 2 | 0 |
| salary_min | 19 | 0 | 0 | 0 |
| salary_max | 19 | 0 | 0 | 0 |
| salary_currency | 19 | 0 | 0 | 0 |
| salary_period | 18 | 0 | 1 | 0 |

Vocabulary skills: precision 0.957, recall 0.738 (45 right, 2 extra, 16 missed). As *required* skills: precision 0.795, recall 0.674.

## Differences after grounding

| Posting | Fields | Extra skills | Missed skills |
|---|---|---|---|
| arbeitnow:social-media-manager-remote-quereinsteiger-berlin-296067 | remote_type missed: None (label remote) |  |  |
| arbeitnow:staff-ai-engineer-grafana-ai-ml-germany-remote-363219 |  |  | aws, azure, gcp, observability |
| arbeitnow:product-manager-payments-amsterdam-364923 |  |  | product management |
| jobicy:155732 | remote_type missed: None (label remote); employment_type missed: None (label full_time) |  |  |
| arbeitnow:senior-business-development-manager-munich-8684 |  |  | looker |
| arbeitnow:senior-data-scientist-ml-engineer-284166 |  | c# | jenkins, mlops, system design |
| arbeitnow:field-sales-engineer-automotive-oem-tier1-munich-364857 | seniority invented: mid (label None) |  |  |
| arbeitnow:junior-implementation-associate-phone-assistant-berlin-29925 | employment_type missed: None (label full_time) |  |  |
| arbeitnow:stage-software-engineer-paris-9th-arrondissement-of-paris-75009-paris-116926 |  |  | ci/cd, dbt, node.js, sql, terraform |
| arbeitnow:senior-back-end-engineer-paris-208983 |  | postgresql |  |
| arbeitnow:ai-infrastructure-engineer-cambridge-431201 |  |  | distributed systems, observability |
| remotive:2086540 | salary_period missed: None (label year) |  |  |
