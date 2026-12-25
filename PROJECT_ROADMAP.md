# Project roadmap

Status on 2026-12-25. Phases 0 to 7 rebuild and extend the earlier
[jobmatch](https://github.com/srinidhireddychittedi-bit/jobmatch) project; phases 8 and 9 are new.
Each phase starts only after it is approved.

| Phase | Scope | Status |
|---|---|---|
| 0 | Project setup, configuration, logging, health checks | Done |
| 1 | PostgreSQL schema, migrations, SQL queries | Done |
| 2A | Job collection, cleaning, deduplication | Done |
| 2B | LLM extraction, skills, embeddings | Done: piloted on 40 postings, vocabulary extended to 204 skills. Backfill: 63 of the 200 planned postings, none since 2026-12-22; 103 of 1,212 visible postings LLM-extracted, 92 with skills ([coverage, 2026-12-25](evals/results/coverage_20261225_104633_5b6159a.md)). Human review is still open |
| 3 | Full-text, vector and hybrid search, query parsing | Done |
| 4A | Résumé parsing and profiles | Done: checked on invented résumés only |
| 4B | Recommendations | Done: preliminary evaluation with invented candidates and AI labels |
| 5 | Tool-using agent | Done: tested with a scripted model; live smoke test of 9 conversations only |
| 6A | Authentication and web interface | Done: browser-tested with made-up jobs and a scripted assistant; open security items listed under 6A |
| 6B | Feedback, admin statistics, limits, friendly errors | Done: tested locally; password reset and email check wait for approval of an email service |
| 6C | Reliability audit, agent and extraction hardening | Done: guard, grounding, search-filter and eval-check defects fixed with regression tests; injection tests with an obeying model. Scripted tests only: repeated live runs are in 7C |
| 7A | One evaluation command, human labelling, versioned datasets | Done: runner, registry, snapshots, metrics, comparisons, blind annotation. No human labels yet |
| 7B | Larger search and recommendation benchmarks | Done: 80 queries, 25 candidates, AI labels |
| 7C | Larger extraction and agent evaluations | Closed. Held-out extraction meets 7 of 7 thresholds; agent 75 of 84 live runs, 0 unrequested changes. AI labels only, so the human-label criteria are not met |
| 7D | Regression tests, CI, design comparisons | Built and checked locally (2026-12-23): CI workflow, quality gate, targeted fault tests, [design comparisons](docs/design-comparisons.md). First run on GitHub (2026-12-25): passed |
| 8A | Production infrastructure, scheduled worker, monitoring, privacy | Built and checked locally (2026-12-23): images, production Compose, worker with lock/checkpoints/dead letters, metrics, export and deletion, retention, restore rehearsal. Not deployed; worker kill test simulated only |
| 8B | Cloud deployment, dashboard, real-user feedback | Not deployed: no paid hosting or cloud deployment, by decision (2026-12-25). Prepared and checked locally: demonstration mode, vulnerability scanning, deployment checklist, the post-7C fixes |
| 9A | Supervised learning-to-rank | Blocked by missing labels |
| 9B | Documentation, portfolio, interview material | Done locally (2026-12-25): screenshots, demonstration script, interview guide, pull-request description. The author's reflections are still to be written |

## Audit against the original project

Compared on 2026-12-20 with the original's README, `docs/`, saved evaluation results and code
(commit `7f0e735`).

| Area | Original | Here |
|---|---|---|
| Database schema | 17 tables | Done: the same tables, plus `profile_embeddings` and `recommendation_impressions`. The feedback table isn't used yet |
| Job collection, deduplication | Three sources | Done, plus reliability fixes (partial feeds, unsafe links, malformed postings, double-escaped HTML, a stricter duplicate rule) |
| Extraction | 74 of 1,206 jobs extracted. Often filled in facts that the posting doesn't state | Values need a quote from the posting. 40 of 1,213 jobs extracted |
| Search | Full-text, vector, hybrid, rerank | Done, plus checked filters and a total time limit for query parsing. `exclude_keywords` added in 5 |
| Résumé, profile, recommendations | Built. The recommender didn't beat plain similarity (NDCG@10 0.592 and 0.624 against 0.692) | Résumé and profile done, with evidence checks and less personal data sent out ([comparison](docs/learning/phase-4a-profiles.md#what-the-original-did-and-what-changed)). Recommendations done: ahead of plain similarity if place and level count (0.659 against 0.332), behind on the kind of work alone (0.648 against 0.781) ([why the original lost](docs/recommendations.md#why-did-the-original-lose-to-plain-similarity)) |
| Agent | Built. 10 of 11 test scenarios passed; "save on request" failed | Done: 11 tools, deterministic permission guard, answer checks, deterministic fallback, memory API ([docs/agent.md](docs/agent.md)). Live smoke test: 8 of 9 scenarios after fixes, the save-after-outage case included; 18 conversations in all, not an accuracy figure |
| API | 21 endpoints, sign-in | Sign-up, sign-in, sign-out, `/auth/me`; public `/search`, `/jobs/{id}`, `/health`, `/ready`; signed-in `/me/resume`, `/me/profile`, `/me/recommendations` (and `/{job_id}/summary`), `/me/interactions` (and history), `/me/saved`, `/me/skill-gaps`, `/me/preferences`, `/me/agent/sessions` (messages and a stream), `/me/memories`; 6B: `/me/feedback` (and options), admin-only `/admin/stats` |
| Web interface | Next.js app | Done in 6A: ten pages, streamed assistant. 6B: feedback, admin page, CSP; 23 browser tests ([docs/web.md](docs/web.md)) |
| Evaluation | Four separate commands, all labels made by an AI assistant | Search, extraction and recommendation suites, dataset versions, human review page for extraction |
| CI, deployment, dashboard | CI and Docker image. The README lists deployment as to do | CI workflow and production containers built and checked locally (7D, 8A) and passed on GitHub (2026-12-25); not deployed (8B) |

**Gaps that the original itself lists, and where they are handled:**

| Gap | Phase |
|---|---|
| Recommendation impressions aren't recorded, so click rates can't be computed | Recorded since 4B. Click rates need real users: 8B |
| No rate limit on sign-in, no sign-out on the server, no password reset or email check, token in `sessionStorage` | 6A: sign-out on the server, HttpOnly cookie. 6B: limits per address, email and device. Password reset and email check: need an email service (approval) |
| The `feedback` table is never written; no admin dashboard | 6B: feedback on jobs and answers, admin statistics page. Full dashboard: 8B |
| Résumé upload in a browser, mobile layout and accessibility never tested | 6A: browser tests for upload, a 390 px screen and keyboard-only sign-in. No screen-reader audit |
| The agent saves a job and then shows an error, because its last message is malformed JSON | Fixed in 5 (writes confirmed before the answer; tested for malformed output, outage, timeout, rate limit) |
| The prompt-injection scenarios never reached the safety check | Fixed in 5: a scripted model that obeys the injection is blocked for every write tool. Real-model attacks: 7C |
| Extraction fills in unstated facts, and scored skills on only 17 labelled skills | Addressed in 2B, measured further in 7C |
| 30 queries, 8 profiles, no human-checked labels | 7A to 7C |
| No deployment guide; "What I learned" section empty | 8B, 9B |

**Problems found by reading the original's code, to avoid when porting:**

- Its recommendation evaluation removes saved jobs from the results but not from the ideal
  ranking, which makes the score after feedback too low.
- Its web search needs an account. Remotive's terms don't allow sign-ups to show a listing.
  Search and job pages are public here (6A).
- Outside production it signs tokens with a known default secret. Here: a random one per
  process, and production refuses to start without its own (6A).
- The repository has no license file.
- It stores permanent German jobs ("unbefristet") as temporary. This had been copied here and is now fixed.

## Phases in detail

### 2B. Closed on 2026-12-20

- **Done:** evidence check for every extracted value, seniority and skill rules, longer input, checked
  search filters, pilot on 40 postings ([results](docs/ingestion.md#pilot-on-40-postings-2026-12-20)).
- **Also done:** automated second review of 20 postings
  ([results](docs/ingestion.md#second-automated-review)); an automated decision with a reason for each of the 110 skill
  proposals, approved by the owner as a whole and applied ([effect](docs/ingestion.md#skill-vocabulary-why-417-of-513-names-didnt-match)); backfill tool and plan; 60 postings reserved for phase 7C.
- **Still running, for the owner:** run one backfill batch a day, 190 postings left ([how](docs/ingestion.md#backfill-up-to-200-more-postings)).
- **Accepted when:** the pilot is scored with both sets of AI labels and the differences are explained (done). The
  human review has moved to phase 7A. The backfill may continue during phase 4A.

### 4A. Résumé parsing and profiles

- **Tasks:** read PDF and DOCX files with size, type and page limits; extract a structured
  profile with the quote check from 2B; map skills to the vocabulary; store a profile embedding;
  let the user correct the result.
- **Depends on:** 2B code. Sign-in arrives only in 6A, so until then profiles belong to a local
  development user, and nothing is reachable from outside.
- **Accepted when:** invented test résumés (no real personal data) parse in both formats;
  malformed, oversized, encrypted and image-only files fail with a clear message; instructions
  inside a résumé change nothing; no résumé text appears in logs; every stored skill is in the résumé.
- **Result:** met for the tested files, with two limits. Instructions are recognised by a list of
  phrases, so an unusual wording can still reach the draft. Every *drafted* skill is in the résumé;
  the user may add others while reviewing. Details: [docs/profiles.md](docs/profiles.md).

### 4B. Recommendations

- **Tasks:** candidate retrieval, readable scoring features, explanations, learning from saves
  and dismissals, recorded impressions, add location matching.
- **Depends on:** 4A. Skill features need extracted jobs, so their value is limited by the 2B backfill.
- **Accepted when:** plain vector similarity is the saved baseline; the rule-based scorer is
  compared with it, interval included, and is the default only if it isn't worse; saved jobs are
  treated the same in results and ideal ranking; unknown facts earn no bonus. The scorer is
  described as rule-based, not as machine learning.
- **Result:** met, with limits. Weighted − vector in NDCG@10: +0.327 [+0.186, +0.459] if place and level count, −0.133
  [−0.169, −0.091] on the kind of work alone. Nearly all of the gain is location matching. Personalisation
  showed no measurable gain (+0.006 [−0.083, +0.094]). An unknown fact counts as a typical value: less than a known fit,
  more than a known mismatch. Ten invented candidates, AI labels. Details: [docs/recommendations.md](docs/recommendations.md).

### 5. Tool-using agent

- **Tasks:** agent loop with limits on steps, time and cost; read-only tools and write tools;
  memory; sessions; streaming; the `exclude_keywords` filter.
- **Depends on:** 3, 4A, 4B.
- **Accepted when:** every write needs an explicit request by the user, enforced in code; tests
  use a scripted model; each figure in an answer comes from a tool result; every limit has a test.
- **Result:** met for what scripted tests can show: 100 tests, including an obeying model for
  each write tool, the original's save failure under five provider errors, and each limit.
  Figures are checked by pattern rules, which can't catch every wrong sentence.
  Live: three small runs with `gpt-oss-20b` (45 requests, 75,626 tokens, about $0.014 at list
  price). They found three checker bugs, prompt and tool-description problems, and two real
  hallucinations that the checks blocked. The last runs passed 8 of 9 and 3 of 3 scenarios.
  Details: [docs/agent.md](docs/agent.md).

### 6A. Authentication and web interface

- **Tasks:** sign-up, sign-in, sign-out on the server, per-user access checks, web pages for
  search, job details, profile, recommendations, saved jobs and chat.
- **Depends on:** 4A, 4B, 5.
- **Accepted when:** search and job pages work without an account; a user can't read another
  user's data (tested per endpoint); the app doesn't start without its own signing secret; the
  token isn't readable by page scripts; browser tests cover résumé upload, a phone-sized screen
  and keyboard use.
- **Result (2026-12-21):** met. 627 backend tests (25 for sign-in, including every `/me`
  endpoint without a session and two users trying to reach each other's data), 12 frontend unit
  tests, and 16 Playwright tests in Chrome against the real API with a fresh database of made-up
  jobs and a scripted assistant. They cover sign-up, wrong passwords, sign-out, keyboard-only
  sign-in, a 390 px screen, upload and review of a made-up résumé, save/undo/dismiss, excluded
  words, a step streamed before the answer, stop and reload, and a save that stays confirmed
  when the AI fails. No real AI was called in these tests. Details: [docs/auth.md](docs/auth.md),
  [docs/web.md](docs/web.md).
- **Open security and privacy items** (none blocks local use; all block a public deployment):
  - ~~no limit per IP address on sign-in; locking per email lets anyone block an account~~
    done in 6B (per address, per email and address, per email, per device cookie);
  - no email check, password reset, account deletion or "sign out everywhere" (email: needs an
    email service; deletion: 8A);
  - ~~no Content-Security-Policy header~~ done in 6B (nonce per request);
  - résumé redaction: 6B also removes a name line at the top, street addresses and postcodes,
    but it is rules, so unusual formats can still reach the AI provider when the user
    consents; PDF text order can be wrong for multi-column layouts (8A privacy review);
  - streamed turns run in a thread of the API process: a restart in the middle loses the turn
    (the message stays, marked interrupted), and several API processes are untested (8A);
  - `GET /me/agent/sessions/{id}/messages` returns stored tool results, which hold the user's
    own data only; fine now, to review if conversations are ever shared;
  - no screen-reader audit; tested in Chrome only;
  - nothing has been reviewed by a security professional.

### 6B. Feedback and protection

- **Tasks:** feedback on answers, admin statistics, rate limits, size limits for every endpoint,
  readable errors, missing screens, password reset and email check.
- **Depends on:** 6A. Email needs an external service, which needs approval.
- **Accepted when:** repeated sign-in attempts are slowed down (done per email in 6A; per IP
  address still open); every input has a tested limit;
  no error shows internals; statistics need an admin role; LLM use is limited per user.
- **Result (2026-12-21):** met, except password reset and email check (they need an external
  email service, which needs approval). Built: explicit feedback on recommended jobs and
  assistant answers, one row per user and target, linked to the latest impression, kept apart
  from saves and dismissals; an admin role set only on the command line and checked on every
  request; `/admin/stats` with definitions, denominators and "not recorded" where nothing is
  measured; rate limits in PostgreSQL for every expensive endpoint (429 + `Retry-After`) with a
  device cookie against lockouts; a trusted-proxy rule for client addresses; a 64 KB default
  body limit; résumé parsing in a separate process with a time limit; one error format with
  codes; a content security policy with a nonce per page view; more redaction; a fixed web port
  (3100). 699 backend tests, 14 frontend unit tests, 23 Playwright tests (no real AI called).
  Details: [docs/security.md](docs/security.md), [docs/auth.md](docs/auth.md).
- **Open:** password reset and email check (approval); a CAPTCHA if shared addresses hit the
  sign-in limit; load tests of the limits with several processes (8A); Redis for the counters
  if the database write becomes a bottleneck (8A); account deletion and retention (8A); an
  audit log of admin actions; the feedback isn't used for ranking yet (7, 9).

### 6C. Agent and extraction hardening

- **Done in 2B:** unsupported values are dropped, more skill names are recognised, instructions
  in a search query can't create a filter.
- **Tasks:** recover from malformed agent output without hiding a completed action; extend the
  vocabulary using real unmatched names; injection tests in which the model *does* try to act.
- **Depends on:** 5, 6A. Vocabulary work needs more extracted jobs.
- **Accepted when:** the original's "save on request" scenario passes in repeated runs; a
  scripted model that obeys an injected instruction is stopped in a test for every write tool.
- **Result (2026-12-21):** the second criterion is met; the first is not yet shown, because
  the live check wasn't rerun (repeated runs belong to 7C). An audit of the saved live runs,
  the reports of 2B to 6B and the code found these defects. Each was reproduced in a failing
  test before it was fixed:
  - search applied filters the user never asked for (the profile's city), which caused the
    original "save on request" failure;
  - the live-check checks passed a skill gap for the wrong job and a search answer that showed
    no stored job, because they only asked whether a tool ran;
  - job ids in the tool results counted as evidence for any equal number;
  - the write guard refused ordinary wordings, acted on one target of several, ignored "not
    #13", and let "remove from my saved jobs" dismiss;
  - "Save the first one. Actually, don't save it." saved the job;
  - answers called jobs "fully remote" or "senior" without data.

  Also done:
  - **Injection tests:** 12 tests with a model that obeys text in synthetic postings, résumés,
    memories and pasted documents.
  - **6B integration review:**
    - a 1 MB résumé passes the upload limit;
    - no parser process survives a timeout or failure;
    - streaming replays and admin privacy were already tested;
    - the port and proxy settings agree.
  - **Coverage snapshot script:** `evals/coverage.py`.
  - **Backfill:** a second batch of 18 postings, 0 failures.
  - **Recommendations:** no implementation bug reproduced; missing data is shown as unknown,
    and skill gaps keep required and preferred apart.

  748 backend tests, 14 frontend unit tests, 23 Playwright tests. Details:
  [docs/agent.md](docs/agent.md#phase-6c-audit-of-the-live-runs),
  [docs/learning/phase-6c-reliability.md](docs/learning/phase-6c-reliability.md).
- **Left for later:**
  - the vocabulary (the 19 deferred proposals, in 7A);
  - recovery from malformed agent output beyond the existing fallback;
  - repeated live runs (7C).

## Phase 7 readiness: what the current evaluations can't show

Written at the end of 6C, before any Phase 7 work. Each item is a reason not to read the
numbers so far as accuracy.

| Weakness | Where | Consequence |
|---|---|---|
| Labels are AI-made, not human-reviewed | search (44 queries), recommendations (10 profiles), extraction (5 + 40 pilot) | the metrics measure agreement with Claude's judgement, not with people |
| Small, invented candidate set | 10 invented profiles in `recommendation_profiles.json` | no estimate for real users; personalisation's interval includes zero |
| Pilot examples were inspected | the 40 pilot postings shaped the rules and the vocabulary | pilot scores are optimistic; only the 60 reserved postings can estimate extraction quality |
| Labels may favour the weighted ranking | recommendation labels judge role, place and level, which are also ranking features | the weighted ranker may look better than the vector baseline partly for that reason |
| Incomplete relevance judgements | only jobs some system put in its top 10 are judged; the rest count as 0 | recall-type metrics are unreliable; a new system finding unjudged good jobs is penalised |
| Little independent interaction data | saves and feedback come from tests and fictional users | no click or save data to evaluate or train on (9A stays blocked) |
| Limited live agent evaluation | 18 live conversations, one model, one profile; not rerun after 6C | no reliability rate; injection resistance of the real model unmeasured (7C) |
| Incomplete extraction coverage | 68 of 1,212 jobs extracted, 63 with skills (2026-12-22; 103 and 92 on 2026-12-25) | skill features fall back to the typical value for about 95% of jobs (92% on 2026-12-25) |

**Reusable for Phase 7:**
- **Datasets:** `evals/data/` — search queries and labels, recommendation profiles and AI
  labels, extraction pilot sample and labels, the backfill plan, the 60-posting holdout,
  query-understanding cases.
- **Scripts:** `jobmatch_ai.evals` — `search_eval`, `recommendation_eval`, `extraction_eval`,
  `agent_eval` (now with exact job, argument and database-state checks), `backfill`,
  `coverage`, `vocabulary`, `pool`, `metrics`, and `results` (date, commit, model and dataset
  stamps).
- **Review page:** the extraction review page (`review_template.html`).
- **Tests:** 46 regression tests from 6C that pin the defects above.

**For 7B's before-and-after coverage comparison:** run `coverage` and `recommendation_eval` on
the same labels before and after further backfill batches. Report both coverage snapshots with
the metrics. Don't change the weights between the two runs.

### 7A. Evaluation tools

- **Done:** results saved with date, commit, model and dataset version (search, extraction,
  truncation); a human review page for extraction.
- **Tasks:** one command for all suites; human labelling for search and recommendations; human review of the 20
  pilot postings, starting with the skill lists where the two automated sets differ; the 19 deferred
  skill proposals; a check of the 83 accepted ones on postings they weren't made from;
  versioned label files; dataset version in the older embedding experiment.
- **Accepted when:** one command lists and runs every suite; AI and human labels can't be mixed
  by accident; a report refuses to compare different dataset versions without a warning.
- **Result (2026-12-22):** met for the infrastructure; the human labelling itself is open.
  Built:
  - **`python -m jobmatch_ai.evals.run`:** suites, `--deterministic`, `--dry-run`, dataset
    versions, baselines, seeds, output folder, `--live` opt-in with request and token budgets.
    Deterministic runs block every live LLM client.
  - **A dataset registry** with purposes, label sources, exposure and limits, file hashes and
    leakage checks.
  - **Corpus and feature snapshots.**
  - **One result format** (`result-v1`).
  - **Metrics:** consolidated and tested by hand, including MRR, coverage, diversity, F1,
    field rates, agent check rates, percentiles and Cohen's kappa.
  - **Paired comparisons** that resample units.
  - **A blind annotation page** with a strict import into `evals/data/labels_human/`.

  Findings:
  - The runner reproduced Phase 3's search scores and intervals exactly.
  - The recommendation suite can't score until 3 newly ranked jobs are judged: the backfill
    changed the features since 4B.
  - 29 reserved postings, not 25, were graded for search.

  Details: [docs/evals.md](docs/evals.md).
- **Still open (moved to 7B and 7C):**
  - human review of the pilot and the 19 deferred skill proposals;
  - a check of the 83 accepted proposals on postings they weren't made from;
  - the dataset version in the older embedding experiment.

### 7B. Larger search and recommendation benchmarks

- **Tasks:** more queries (more German and cross-language ones), more profiles, diversity and
  catalogue coverage, interactions held back for testing, error analysis. Reconsider the
  multilingual model with these labels.
- **Depends on:** 4B, 7A, and the owner's time for labelling.
- **Accepted when:** a test set is kept apart from the data used for tuning; a human has reviewed
  a stated share of the labels; intervals are reported; negative results are kept.
- **Status (2026-12-22): done**, committed as `8839943`.
  - Done: 80 queries and 25 profiles with development and final splits; 743 + 530 new blind AI
    judgements; paired intervals; ablations, masking, before/after-backfill and simulated
    personalisation; charts.
  - Report: [phase-7b-report.md](docs/experiments/phase-7b-report.md).
  - **Not met:** no human has reviewed labels yet. A 40 + 40 item audit sample is prepared.
    Until then every result is preliminary.

### 7C. Larger extraction and agent evaluations

- **Tasks:** more labelled postings per language and field, agent scenarios run several times,
  factuality, a judge model from a different family, latency and cost.
- **Depends on:** 5, 6C, 7A, API quota. **Blocked:** 100 requests a day don't cover this.
- **Prepared:** [60 reserved postings](docs/ingestion.md#reserved-for-the-final-test). The pilot can't serve as
  the final test, because rules were changed after looking at it.
- **Status (2026-12-25): closed.** Confirmatory runs complete on the frozen pipeline: 60 of 60
  held-out postings and 84 of 84 agent runs (28 scenarios × 3), scored without any model call.
  Extraction meets all 7 registered thresholds (official scorer, 33 postings; a labelled
  re-score of all 60 after a scorer defect also meets all 7). Agent: 75 of 84 runs passed
  (81 of 84 after correcting two wrong expected replies in the benchmark), 0 unrequested
  changes. One genuine model failure (F15, salary currency left out). See
  [the report](docs/experiments/phase-7c-report.md). The fixes in
  [fix-plan-7c.md](docs/fix-plan-7c.md) were made afterwards (see 8B, "Fixes after 7C"); none of
  them changes a 7C number, and F15 has not been re-measured with a live model.
- **Acceptance status:** frozen before extraction ✅; intervals for every field ✅ (33–60
  judged values each); human labels without seeing the answers ❌ (AI labels only); a judge's
  agreement with human labels ❌ (no judge model, no human labels).
- **Accepted when:** rules, prompt and vocabulary are frozen before the reserved postings are extracted, and a
  human has labelled them without seeing the model's answer; the judge's agreement with human labels is reported next to its scores;
  each field has enough labelled values to give an interval.

### 7D. Regression tests and CI

- **Done:** deterministic tests with stand-ins for the LLM and embedding models. GitHub Actions
  workflow (backend, frontend, browser tests; actions, tools and the database image pinned)
  and the quality gate `evals.regression` on made-up fixtures with recorded embeddings. Fault
  injection (`experiments/fault_injection.py`): 12 deliberate faults, each now failing at
  least one test. A fusion experiment showing that a small benchmark can flip on a tie.
  [Design comparisons](docs/design-comparisons.md) from the measured results. All steps pass
  locally with no API key.
- **Hosted run (2026-12-25):** the CI workflow passed on GitHub for the push and the pull
  request of `63709bb`. No secrets are configured, so no real model could be called.
- **Accepted when:** CI passes with no API key and makes no real model call.

### 8A. Production infrastructure

- **Tasks:** Docker image, scheduled worker for collection, monitoring and alerts, backup and
  restore, failure recovery, export and deletion of personal data, retention of query logs.
- **Depends on:** 6B, 7D.
- **Accepted when:** the whole system starts locally from the images; killing the worker halfway
  loses nothing; a restore has been tried; deleting an account removes all of its rows (tested).
- **Done (2026-12-23, local only):** multi-stage non-root images for the API (also worker and
  migrations) and the web app; `docker-compose.prod.yml` with Caddy as the only open port,
  secrets as files, an internal database network, separate owner and app database roles, health
  checks, restart policies and graceful stop ([deploy.md](docs/deploy.md)). Worker: advisory
  lock against overlap, stage checkpoints, abandoned-run recovery, backoff with jitter,
  long `Retry-After` deferred, dead letters with a retry command ([operations.md](docs/operations.md)).
  Metrics for requests, readiness, ingestion, freshness, LLM use and cost estimate, and
  recommendation engagement, each with its denominator on the admin page. Data export, account
  deletion with password and confirmation, configurable retention ([privacy.md](docs/privacy.md)).
  Backup and restore scripts with a verified rehearsal on synthetic data
  ([backup-restore.md](docs/backup-restore.md)). Security self-review with open risks
  ([security.md](docs/security.md#phase-8a-security-review)). CI gains a `containers` job
  (images, Compose, smoke test, restore rehearsal); passed on GitHub on 2026-12-25.
- **Acceptance status:** starts from the images ✅ (smoke test 15/15); restore tried ✅; account
  deletion removes all rows ✅ (tested); killing the worker halfway ◐: simulated in tests (a crash
  after storing, a dropped lock connection), not by killing a container during a real sync.
- **Open:** HTTPS, alerting, off-site backups and image scanning (8B or approval); a load test.

### 8B. Deployment

- **Tasks:** choose a host, deploy, public dashboard, collect feedback from real users.
- **Depends on:** 8A. **Blocked** until host, cost and account are approved. Arbeitnow's
  non-commercial condition and Groq's terms must be checked again first.
- **Accepted when:** the deployment can be repeated from the guide and rolled back, and each
  source is credited as its terms require.
- **Prepared locally (2026-12-23), not deployed:** decisions recorded in
  [deploy-plan-8b.md §15](docs/deploy-plan-8b.md#15-decisions-needed-from-you): no hosting or
  domain bought yet, no public LLM, Arbeitnow out of any public instance. Built: a read-only
  demonstration mode enforced by the API (allow-list, no LLM, nothing stored, `noindex`, source
  switch) on a synthetic dataset with a recorded walkthrough ([demo-mode.md](docs/demo-mode.md));
  embedding batch 64 → 16 (peak 2,050 → 679 MB, measured); pip-audit, npm audit, Trivy and
  Dependabot ([security.md](docs/security.md#dependency-and-container-scanning-phase-8b)); a
  single-server checklist ([deploy-checklist.md](docs/deploy-checklist.md)); portfolio drafts
  ([docs/portfolio/](docs/portfolio/)).
- **Fixes after 7C (2026-12-25, committed as `f7bc773`..`5b6159a` on `phase-7d-ci`):** all eight items of
  [fix-plan-7c.md](docs/fix-plan-7c.md): salary currency from the user's words, evaluator
  formatting, the unknown-job-number metric (version 2), a versioned field-level extraction
  scorer, a fail-closed reserved-posting list, no ingestion in demo mode, a retrieval check of
  embedding batch 16, and golden tests and closed raw checkpoints that keep the 7C results
  reproducible. No 7C number changed and no live run was repeated.
- **Search-page fix (2026-12-25):** the search page sent its empty filter fields with every
  search, overriding the filters read from the typed words (since 6A, `73c0c06`). It now sends
  only the filters a person sets or clears, with a *Reset filters* button. Six browser tests,
  five web unit tests and four backend tests cover it. The API, benchmarks and walkthrough were
  not affected, and no Python source changed.
- **First hosted runs (2026-12-25):** CI passed; the Security workflow fails only on the Pillow
  advisory ([security.md](docs/security.md#dependency-and-container-scanning-phase-8b)).
- **Open:** the Pillow advisory (no fixed release on PyPI or GitHub on 2026-12-25; Dependabot
  alerts and security updates turned on the same day); hosting, domain, off-site backups and
  monitoring accounts.

### 9A. Supervised learning-to-rank

- **Tasks:** train a ranking model, compare it with the rule-based scorer and plain similarity,
  remove features one at a time.
- **Depends on:** 7B and real feedback from 8B. **Blocked:** there are no interactions and no
  human labels. AI-made labels would teach the model to copy the assistant.
- **Accepted when:** the number of labels needed is fixed before training; users and queries in
  the test set aren't in training; the result is reported even if the model loses.

### 9B. Documentation and portfolio

- **Tasks:** architecture diagrams, "What I learned", interview notes, résumé bullets.
- **Depends on:** the phases it describes.
- **Accepted when:** every number links to a saved result, and AI assistance and the origin of
  the code are stated.
- **Status (2026-12-25): done locally, apart from the author's own writing.**
  - Done: README and roadmap corrected, with current database counts from a saved coverage run
    kept apart from the dated benchmark snapshots; architecture diagram re-drawn and checked by
    rendering it; 13 screenshots of the local demonstration, the search one retaken from the
    live page after the search-page fix ([screenshots.md](docs/portfolio/screenshots.md));
    demonstration instructions checked from a fresh checkout
    ([demo-script.md](docs/portfolio/demo-script.md)); interview guide with résumé
    bullets ([interview-guide.md](docs/portfolio/interview-guide.md)); pull-request description
    ([pr-phase-7d-9b.md](docs/pr-phase-7d-9b.md)).
  - Not done, by design: "What I learned" and the personal reflections
    ([ai-ml-guide.md](docs/portfolio/ai-ml-guide.md#my-reflections)) are the author's to write.

## Baseline configuration

Changes are compared with this and need a decision before they are adopted.

- Embeddings: `BAAI/bge-small-en-v1.5`, 384 dimensions, first 2,000 characters of a posting
- Search: hybrid, reciprocal rank fusion with k = 60, 100 candidates per method, no reranking
- Score: NDCG@10 0.681 on 43 queries ([report](evals/results/search_20261220_083349_d849825-dirty.md))
- LLM: `openai/gpt-oss-20b` on Groq; extraction prompt `extract-v2`, first 10,000 characters

## Decisions

| Date | Decision | Reason |
|---|---|---|
| 2026-12-20 | Keep BGE-small | No improvement shown by the multilingual model, which needs twice the memory. The test is too small to call BGE better in general ([details](docs/search.md#multilingual-embedding-experiment-2026-12-20)) |
| 2026-12-20 | Reranking off by default | No measurable gain, about 4 s slower |
| 2026-12-20 | The LLM sees 10,000 characters of a posting | 6,000 hid a salary in 66 of 321 postings that mention one ([report](evals/results/description_limits_20261220_083023_d849825-dirty.md)) |
| 2026-12-20 | "Manager" isn't a seniority level | It says what someone does, not how senior they are |
| 2026-12-20 | Extracted facts need a quote from the posting | Unknown is better than invented |
| 2026-12-20 | No skill matching by similarity | A wrong skill is worse than a missing one |
| 2026-12-20 | Extract up to 200 more postings with the free plan, at most 45 a day; buy no quota | Enough to develop phase 4, with a reserve for search |
| 2026-12-20 | Reserve 60 random postings for the final extraction test | The pilot influenced the rules, so it can't show how they generalise |
| 2026-12-20 | New skills need a person's decision | Most unmatched names aren't useful skills |
| 2026-12-20 | Apply the AI assistant's 83 accepted skills; the owner approved them as a whole | Each has a recorded reason; human checks follow in phase 7 |
| 2026-12-20 | Category tags never give a job a skill | "Sales" would have marked 110 postings, whatever the job asks for |
| 2026-12-21 | The assistant's final answer is plain text, not a `respond` tool | The tool caused the original's malformed-output failure |
| 2026-12-21 | No merging of memories by embedding similarity | Same-meaning pairs scored 0.75 to 0.98, different-meaning pairs up to 0.89 |
| 2026-12-21 | No LangChain or LangGraph | One loop of about 170 lines; nothing a framework would add is needed yet |
| 2026-12-21 | Session token in an HttpOnly cookie, backed by a session row | Scripts can't read it, and sign-out ends it on the server |
| 2026-12-21 | The web app forwards `/api/*` to FastAPI with a Next.js rewrite | One site for the browser: first-party cookie, no CORS, backend address and keys stay on the server |
| 2026-12-21 | No CSS framework or data-fetching library in the web app | Ten pages don't need them; fewer things to learn and update |
| 2026-12-25 | Publish as a new repository `jobmatch-ai`, private at first; no history rewriting | The original repository stays unchanged; the first hosted CI runs are seen before anything is public |
| 2026-12-25 | Repository published as public: github.com/srinidhireddychittedi-bit/jobmatch-ai | The author's decision; replaces "private at first" |
| 2026-12-25 | Package metadata and new commits use the GitHub noreply email address | Keeps a personal address out of new public content; existing commits are unchanged (no history rewriting) |
| 2026-12-25 | No paid hosting or cloud deployment | The portfolio runs locally from the documented steps; 8B stays prepared, not deployed |

**Open:** whether to extract more than these 200. New postings appear faster than the free plan can process them.

## Evaluation labels

| File in `evals/data/` | Labels | Made by | Reviewed by a human |
|---|---|---|---|
| `search_labels.json` | 1,026 query and job pairs | AI assistant | 0 |
| `search_labels_multilingual_extra.json` | 229 pairs, not graded blind | AI assistant | 0 |
| `extraction_labels.json` | 5 postings | AI assistant | 0 |
| `extraction_pilot_labels_ai.json` | 20 postings | AI assistant | 0 |
| `extraction_pilot_labels_automated_review.json` | The same 20 postings, with quotes | The same AI assistant | 0 |
| `extraction_pilot_labels_human.json` | Doesn't exist until the review is imported | Project owner | – |
| `skill_mentions_classified.csv`, `skill_candidates.csv` | 487 names, 110 proposals with decisions | AI assistant | 0 |
| `extraction_holdout.json` | 60 postings, no labels yet | – | – |
| `query_understanding_cases.json` | 8 queries | AI assistant | 0 |

Until a human reviews a sample, scores compare methods with each other and aren't
evidence of real-world quality.
