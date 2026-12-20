# Extraction pilot: 2026-12-20T16:13:40+00:00

Commit `d4f8b70-dirty`, dataset `3d5e481a0432`, model `openai/gpt-oss-20b`, prompt `extract-v2`. Labels for 20 of 40 postings, from an automated review by the same AI assistant, with a quote for every value, and **not reviewed by a human**.

The sample was chosen to contain known problem cases, so these figures don't estimate the quality over all postings.

## The live runs

| Measure | `extraction_run_20261220_082840_d849825-dirty.json` | `extraction_run_20261220_084057_d849825-dirty.json` | `extraction_run_20261220_084346_d849825-dirty.json` |
|---|---|---|---|
| postings | 5 | 40 | 40 |
| extracted | 5 | 39 | 40 |
| from_cache | 1 | 5 | 39 |
| requests | 4 | 35 | 1 |
| rate_limited | 0 | 0 | 0 |
| validation_retries | 0 | 0 | 0 |
| input_tokens | 10505 | 78229 | 1957 |
| output_tokens | 868 | 10707 | 296 |
| cost_usd | 0.002098 | 0.017153 | 0.000439 |
| median_seconds | 0.9219999999999999 | 0.964 | 0.959 |
| max_seconds | 1.06 | 1.546 | 0.959 |

## Checks on every posting

| Measure | Value |
|---|---|
| postings | 40 |
| skill_mentions | 515 |
| mentions_in_vocabulary | 211 |
| possible_company_names | 1 |
| values_dropped | 53 |
| saved | 40 |
| labelled | 20 |

## Compared with the labels: model answer

| Field | right | wrong | missed | invented |
|---|---|---|---|---|
| seniority | 15 | 0 | 0 | 2 |
| remote_type | 13 | 1 | 1 | 4 |
| employment_type | 18 | 0 | 0 | 0 |
| salary_min | 20 | 0 | 0 | 0 |
| salary_max | 20 | 0 | 0 | 0 |
| salary_currency | 20 | 0 | 0 | 0 |
| salary_period | 17 | 0 | 0 | 3 |

Vocabulary skills: precision 0.954, recall 0.874, F1 0.912 (104 right, 5 extra, 15 missed). As *required* skills: precision 0.849, recall 0.849, F1 0.849.

## Compared with the labels: after grounding

| Field | right | wrong | missed | invented |
|---|---|---|---|---|
| seniority | 17 | 0 | 0 | 0 |
| remote_type | 15 | 0 | 4 | 0 |
| employment_type | 17 | 0 | 1 | 0 |
| salary_min | 20 | 0 | 0 | 0 |
| salary_max | 20 | 0 | 0 | 0 |
| salary_currency | 20 | 0 | 0 | 0 |
| salary_period | 19 | 0 | 1 | 0 |

Vocabulary skills: precision 0.963, recall 0.874, F1 0.916 (104 right, 4 extra, 15 missed). As *required* skills: precision 0.859, recall 0.849, F1 0.854.

## The first AI labels and the automated review labels, same postings and same extraction

| Extraction is right | By the first AI labels | By the automated review labels | The labels agree |
|---|---|---|---|
| seniority | 17 of 17 | 17 of 17 | 17 of 17 |
| remote_type | 15 of 18 | 15 of 19 | 18 of 18 |
| employment_type | 17 of 19 | 17 of 18 | 18 of 18 |
| salary_min | 20 of 20 | 20 of 20 | 20 of 20 |
| salary_max | 20 of 20 | 20 of 20 | 20 of 20 |
| salary_currency | 20 of 20 | 20 of 20 | 20 of 20 |
| salary_period | 19 of 20 | 19 of 20 | 20 of 20 |
| skills: precision | 0.889 | 0.963 |  |
| skills: recall | 0.881 | 0.874 |  |
| skills: f1 | 0.885 | 0.916 |  |
| skills: required_precision | 0.772 | 0.859 |  |
| skills: required_recall | 0.845 | 0.849 |  |
| skills: required_f1 | 0.807 | 0.854 |  |

Every difference between the two sets of labels. For skills: only in that set.

| Posting | What | First AI labels | Automated review labels |
|---|---|---|---|
| arbeitnow:ai-infrastructure-engineer-cambridge-431201 | nice_to_have_skills | - | data engineering |
| arbeitnow:product-manager-payments-amsterdam-364923 | required_skills | product management | go-to-market |
| arbeitnow:security-compliance-architect-berlin-161489 | required_skills | - | platform engineering, root cause analysis |
| arbeitnow:senior-back-end-engineer-paris-208983 | required_skills | - | llm, postgresql |
| arbeitnow:senior-data-scientist-ml-engineer-284166 | nice_to_have_skills | data quality | - |
| arbeitnow:senior-data-scientist-ml-engineer-284166 | required_skills | system design | ai coding tools, data engineering, data quality, forecasting |
| arbeitnow:social-media-manager-remote-quereinsteiger-berlin-296067 | required_skills | - | content strategy |
| arbeitnow:staff-ai-engineer-grafana-ai-ml-germany-remote-363219 | nice_to_have_skills | - | devops |
| arbeitnow:stage-software-engineer-paris-9th-arrondissement-of-paris-75009-paris-116926 | required_skills | - | devops |
| arbeitnow:valuations-data-analyst-amsterdam-332563 | required_skills | data analysis | - |
| jobicy:163135 | required_skills | - | trauma-informed care |

## Differences after grounding

| Posting | Fields | Extra skills | Missed skills |
|---|---|---|---|
| arbeitnow:social-media-manager-remote-quereinsteiger-berlin-296067 | remote_type missed: None (label remote) |  |  |
| arbeitnow:staff-ai-engineer-grafana-ai-ml-germany-remote-363219 |  |  | aws, azure, devops, gcp |
| arbeitnow:product-manager-payments-amsterdam-364923 |  |  | go-to-market |
| jobicy:155732 | remote_type missed: None (label remote) |  |  |
| arbeitnow:senior-business-development-manager-munich-8684 |  |  | looker |
| arbeitnow:senior-data-scientist-ml-engineer-284166 |  | c#, code review | forecasting |
| arbeitnow:junior-implementation-associate-phone-assistant-berlin-29925 | employment_type missed: None (label full_time) |  |  |
| arbeitnow:stage-operations-events-amsterdam-light-festival-amsterdam-mbo-hbo-wo-11929 | remote_type missed: None (label onsite) |  |  |
| arbeitnow:stage-software-engineer-paris-9th-arrondissement-of-paris-75009-paris-116926 |  | containers | ci/cd, dbt, devops, terraform |
| arbeitnow:senior-back-end-engineer-paris-208983 |  |  | llm |
| arbeitnow:valuations-data-analyst-amsterdam-332563 | remote_type missed: None (label hybrid) |  | data quality |
| arbeitnow:ai-infrastructure-engineer-cambridge-431201 |  |  | distributed systems |
| remotive:2086540 | salary_period missed: None (label year) |  | sales |
| jobicy:163135 |  | electronic medical records |  |
