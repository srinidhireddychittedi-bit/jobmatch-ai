# Recommendations

How jobs are chosen and ranked for one candidate, and how well that works. For the ideas behind it,
start with the [learning guide](learning/phase-4b-recommendations.md).

**The ranking is a formula with weights chosen by hand. Nothing is trained, so it isn't machine
learning.** The only learned part is the pretrained embedding model, which is used as it is.

## Endpoints

| Request | Does |
|---|---|
| `GET /me/recommendations` | Ranked jobs with score, features and reasons. Options: `limit`, `company_cap`, `ranking` (`weighted`, `vector`), `personalised`, `hide_mismatches` |
| `GET /me/recommendations/{job_id}/summary` | One job in words. `use_ai=true` lets an LLM reword the reasons |
| `POST /me/interactions` | Records `view`, `save`, `apply` or `dismiss` |
| `DELETE /me/interactions/{job_id}` | Undo, so that the job can be recommended again |
| `GET /me/saved` | Saved and applied jobs |
| `GET /me/skill-gaps` | Skills that the saved jobs ask for and the profile lacks |

Errors: 409 without a saved profile, 404 for an unknown job, 422 for invalid input. All of them need
sign-in ([auth.md](auth.md)). The user is never taken from the request.

Added in 6A: `GET /me/interactions` (the history of saves and dismissals, newest first) and
`GET`/`PUT /me/preferences` (stated preferences, plus how many decisions personalisation has
seen, reported separately as inferred).

## From profile to list

```mermaid
flowchart LR
    P[Saved profile] --> V[Profile vector] --> C1[200 nearest jobs]
    P --> S[Skills] --> C2[100 jobs with most skills in common]
    I[Saved jobs] --> A[Average vector] --> C3[100 nearest jobs]
    C1 --> U[Union, without duplicates<br>and decided jobs]
    C2 --> U
    C3 --> U
    U --> F[7 features<br>0..1 or unknown] --> W[Weighted sum]
    I --> Z[Adjust weights] --> W
    W --> D[At most 2 per company] --> E[Reasons, concerns, unknowns]
```

Only active jobs are used, and only one copy of a job found on several sites. Jobs that the user
saved or dismissed don't come back. A candidate without history gets the same ranking from the profile alone.

## Features

| Feature | Weight | Value | Unknown when |
|---|---|---|---|
| `semantic` | 0.50 | (cosine − 0.55) / 0.25, kept within 0..1 | The profile or job has no vector |
| `required_skills` | 0.15 | Required skills that the candidate has / all recognised required skills | No required skill is known |
| `location` | 0.12 | See below | No preference, or the place isn't recognised |
| `seniority` | 0.10 | Same level 1, one step apart 0.5, further 0 | Either level is missing |
| `preferred_skills` | 0.05 | Same as required, for the pluses | No plus is known |
| `salary` | 0.05 | 1 if the top of the range reaches the wish, falling to 0 at half of it | No wish, no salary, or another currency |
| `freshness` | 0.03 | 0.5^(age in days / 14) | No date |
| `affinity` | 0.15 | (cosine with the average saved job − 0.65) / 0.25. Only once three decisions exist; the others then share 0.85 | No saved job |

**Seniority** is the stated level. Without one it is estimated from years of experience: under 2 junior,
under 5 mid, otherwise senior. The explanation says so. Years of experience aren't a separate feature,
because most postings don't give them as data, and they would count the level twice.

**Location:**

| Job | Value |
|---|---|
| In a wanted place, or remote and open to it | 1 |
| Remote, with no place named ("Remote", "Homeoffice") | 1 |
| Remote, but on-site or hybrid is wanted | 0.7 |
| In a wanted place, remote is wanted, and the posting doesn't say it's remote | 0.6 |
| In another known place, or remote for another country only | 0 |
| A place that our small list doesn't know ("Delft", "Argentina") | Unknown |

Name, age, gender, nationality, schools, employers and career gaps are never used.

## Unknown is not a mismatch

Most postings don't state most facts. Of 1,213 active jobs on 2026-12-20:

| Known | Jobs | Share |
|---|---|---|
| Embedding | 1,212 | 99.9 % |
| Location | 1,172 | 97 % |
| Level | 597 | 49 % |
| Remote type | 381 (372 of them remote) | 31 % |
| Salary | 183 | 15 % |
| Any skill | 48 (required 42, preferred 20) | 4 % |

An unknown value stays `null` in the answer, is listed under `unknown` in the explanation and is never
called a gap. In the score it counts as 0.5, so a silent posting ranks below one known to fit and above one
known not to. This is a choice, not a fact: a silent posting does get half of that weight.

Skills count as **0.2 (required) and 0.05 (preferred)** when unknown. With 0.5, reading a job's skills
*punished* it, because real overlaps are low: 0.17 and 0.05 on average over the nearest jobs of ten test
profiles. For 122 pairs of candidate and job with known skills, we compared the rank with and without that knowledge:

| Unknown counts as | Moved up | Moved down | Same |
|---|---|---|---|
| 0.5 | 9 | 104 | 9 |
| 0.2 / 0.05 | 28 | 68 | 26 |

The first row is from [`recommendations_20261220_170858`](../evals/results/recommendations_20261220_170858_8866ee5-dirty.md).
More still move down than up, because most overlaps are below the average. These values were set from the
distribution of the feature, not from the relevance labels.

## Score: a worked example

A job with cosine 0.75, the right level, the right place, posted two days ago, with unknown skills and salary:

| Feature | Value | × weight | = |
|---|---|---|---|
| semantic | (0.75 − 0.55) / 0.25 = 0.80 | 0.50 | 0.4000 |
| required skills | unknown → 0.20 | 0.15 | 0.0300 |
| preferred skills | unknown → 0.05 | 0.05 | 0.0025 |
| seniority | 1 | 0.10 | 0.1000 |
| location | 1 | 0.12 | 0.1200 |
| salary | unknown → 0.50 | 0.05 | 0.0250 |
| freshness | 0.90 | 0.03 | 0.0270 |
| **Score** | | | **0.7045** |

The API returns every one of these parts. A test checks this table. Scores only order the jobs of one
list; 0.70 doesn't mean "a 70 % match".

`JOBMATCH_RECOMMENDATION_WEIGHTS` changes the weights and `JOBMATCH_RECOMMENDATION_RANKING` the default
ranking. Weights are scaled to add up to 1; unknown names and negative numbers are rejected at startup.

## Learning from saves and dismissals

- **Stated preferences** are in the profile: "Berlin", "remote". **Inferred** ones come from behaviour. They
  only shift weights. They never change the profile and never hide a job.
- For each feature: `gap = average of liked jobs − average of dismissed jobs`, and
  `factor = exp(2 × n / (n + 10) × gap)`, within 1/3 and 3. `n` counts the decisions where the value is known.
- Example: three liked jobs in the right place, three dismissed ones elsewhere. Gap 1, n 6, factor
  exp(2 × 6/16) = 2.12. The weight of location rises from 0.12 to 0.25, and after scaling all weights to 1, to 0.22.
- Fewer than three decisions change nothing.
- Only the latest decision per job counts. Saving five times is one opinion, and viewing isn't one.
- Unknown values are left out. Otherwise the weights would learn which postings happen to be complete.
- `personalised=false` turns it off. The answer shows `weight_factors`, so the effect is visible.

## Explicit feedback (Phase 6B)

Saves and dismissals are *implicit* signals: they show what someone did, not why. A save can
mean "apply later" or "show a friend"; a dismissal can mean "wrong city" or "seen it already".
Phase 6B adds *explicit* feedback: "Is this job relevant to you?" with 👍/👎, an optional reason
from a fixed list (`skills_match`, `wrong_location`, `wrong_seniority`, ...) and an optional
comment ([api/feedback.py](../src/jobmatch_ai/api/feedback.py)).

The two are stored apart and never mixed: feedback is not turned into a save, and a save is
not counted as "relevant". Each feedback row points at the latest impression of that job for
that user (`impression_id`), so it carries the position and the ranking (`weighted` or
`vector`) the job had when it was judged. That is what a future evaluation needs to measure,
for example, whether jobs judged relevant were ranked higher, and what a learning-to-rank model
would train on, with position bias in mind (jobs at the top are looked at more).

Nothing uses the feedback yet: the ranking, its weights and the personalisation are unchanged
in 6B, and there is not enough feedback to train or evaluate anything. Feedback from the
assistant ("Was this answer helpful?", reasons such as `incorrect` or `missed_request`) is meant
for the assistant's evaluation in the same way.

## Variety and skill gaps

At most two jobs per company, unless there aren't enough others. Jobs without a company aren't capped.

`/me/skill-gaps` counts required skills and pluses separately, and only from jobs whose skills are known. It
also returns `jobs_with_known_skills`: with 4 % coverage, an empty list usually means "we don't know".

## Explanations

Templates turn the features into `reasons` (strongest first), `concerns` and `unknown`. They are always available.
With `use_ai=true`, an LLM rewords **only the reasons**, and gets only the job title, the reasons and the
matching skills. Its text is dropped if it contains another skill, a new number or a claim such as "expert". Missing skills
and concerns always come from the template. The check knows our skill list and a list of claim words, so
an unusual false statement could still pass.

Each list that is shown is stored in `recommendation_impressions`, so that click rates can be calculated later.

## Evaluation

> **Preliminary.** Ten invented candidates. The 270 judgements are by an AI assistant (Claude, which also wrote
> the code) and **weren't checked by a person**. Phase 7 repeats this with human labels.

Run `uv run python -m jobmatch_ai.evals.recommendation_eval`. All figures are from
[`recommendations_20261220_171527`](../evals/results/recommendations_20261220_171527_8866ee5-dirty.md):
commit `8866ee5` plus this phase's uncommitted code, dataset `3d5e481a0432`, BGE-small, 1,213 jobs.

Two earlier runs of the same day are kept: `170858`, before unknown skills counted as typical, and `171103`, before
remote jobs in unrecognised places stopped getting full marks (weighted `fit` 0.648 instead of 0.659). Both
changes fix errors; neither was chosen to raise the score. Run `170858` shows higher values (weighted 0.690, vector 0.378), but
it had 244 judgements. The 26 added later changed the ideal order, so its scores can't be compared with the others.

Each pair was judged on three facts (kind of work, place, level), without showing which system had found
the job. Two grades follow:

- **role**: only the kind of work, like the original project's labels.
- **fit**: the kind of work, but 0 in a wrong place and one lower at a wrong level.

P@10 and R@10 count only the top `fit` grade.

| Ranking, no decisions yet | NDCG@10 fit | NDCG@10 role | P@10 | R@10 | Coverage | Companies in 10 | Median / p95 |
|---|---|---|---|---|---|---|---|
| Vector only (baseline) | 0.332 | **0.781** | 0.150 | 0.620 | 0.890 | 8.4 | 24 / 26 ms |
| Original project's formula | 0.483 | 0.641 | 0.170 | 0.693 | 0.790 | 9.1 | |
| **Weighted (default)** | **0.659** | 0.648 | 0.190 | 0.849 | 0.840 | 9.1 | 27 / 30 ms |

Coverage: different jobs shown to the ten candidates, divided by the 100 places.

**Weighted − vector: fit +0.327 [+0.186, +0.459], role −0.133 [−0.169, −0.091]** (95 % bootstrap intervals).

- The weighted ranking gives up some closeness of the work to respect place and level. Whether that's
  better depends on the candidate, so `ranking=vector` stays available.
- **The comparison on `fit` favours it**: the grade contains place and level, and so does the formula. It
  shows that the formula does what it was designed for, not that users are happier.
- **Nearly all of the gain is location.** Without it the lead is +0.048 [−0.017, +0.127], which could be chance.
- Seniority helps (−0.110 [−0.208, −0.033] without it). For skills (−0.044 [−0.122, +0.020] without them),
  salary and freshness no effect could be shown.
- It is the default because it isn't worse on `fit`, the closer grade to what a candidate wants. It **is** worse on `role`.

**Personalisation showed no measurable gain.** After three saves and three dismissals: weighted 0.471,
personalised 0.478, difference +0.006 [−0.083, +0.094]. The test is weak: few good jobs remain once the
saved ones are removed. The unit tests show that it moves jobs in the intended direction, not that this helps.

### Why did the original lose to plain similarity?

It scored 0.592 and 0.624 against 0.692. Its labels can't be reused, because the job ids differ. We rebuilt its formula and its
conditions (no stated preferences, judged on role only):

| | Vector | Original formula | Difference |
|---|---|---|---|
| Fair procedure | 0.781 | 0.791 | +0.009 [−0.045, +0.074] |
| The original's procedure | 0.612 | 0.571 | −0.042 [−0.092, +0.008] |

Its procedure took the simulated saves from the tested system's own list, then removed them from the results but
not from the ideal order. That takes the best jobs away from the system being tested. The direction
flips, so this is a **likely contributor, not a proven cause**; all these intervals include 0, as did the original's own. Its formula had
real faults too, each fixed and tested here:

- "Similar to saved jobs" used the scale meant for profiles, so 84 % of the best candidates got the same
  maximum. Now 1 %.
- A remote job got full marks for location even if it was open to another country only.
- Salaries were compared when the currency was unknown.
- Pluses counted as required skills if no required ones were known.
- Repeated clicks counted several times.

## Phase 7B benchmark (2026-12-22)

25 synthetic candidates (10 development, 15 final). Each candidate–job pair is judged blind on
five facts: role, place, pay, level and skills. From those facts three grades are scored
separately:

- **A role**: the right kind of work;
- **B practical**: A, but 0 if place or pay is bad;
- **C qualified**: A, adjusted for level and skills.

On the final candidates:

| Ranking | A role | B practical | C qualified |
|---|---|---|---|
| vector | **0.821** | 0.461 | 0.654 |
| original formula | 0.684 | 0.495 | 0.612 |
| weighted (default) | 0.753 | **0.650** | **0.677** |

- **Weighted − vector:** role −0.068 [−0.121, −0.003], practical +0.189 [+0.096, +0.286].
- **Location drives the trade-off.** Vector's top 10 is 62% jobs in a known-wrong place, the
  weighted top 10 29%. Removing location raises role by +0.119 and lowers practical by −0.206.
- **Skills, salary and freshness change almost nothing**, because they are rarely known.
- **Hiding location** costs the most practical relevance.
- **Simulated personalisation** raises practical relevance but lowers role relevance.

Weights unchanged. Details: [phase-7b-report.md](experiments/phase-7b-report.md).

## Limits

- Skills are known for 5 % of the jobs (63 of 1,212 on 2026-12-21, from
  `python -m jobmatch_ai.evals.coverage`), so the skill features barely matter yet: for the
  rest they take the typical value. Phase 7B compares the ranking before and after more
  extraction, with the weights unchanged.
- The Phase 6C audit looked for implementation errors in missing data, preferences and skill
  gaps and reproduced none: unknown values are shown as unknown, not as a mismatch, and skill
  gaps keep required, preferred and unknown apart (tests in `test_recommendations.py`).
- Personalisation from saves isn't shown to improve the ranking: its interval includes zero.
- Ten invented candidates and one AI judge, from the same author as the code. The intervals cover only the choice of candidates, not errors
  in the labels.
- The weights were chosen before judging and not tuned. Better ones probably exist.
- The place list covers 24 countries and their large cities.
- "Remote" without a country is assumed to be open to everyone.
- A level can mislead: a first-line support job marked "senior" ranked fifth for a senior backend engineer.
- Nobody has used this yet: there are no real interactions, only simulated ones.
