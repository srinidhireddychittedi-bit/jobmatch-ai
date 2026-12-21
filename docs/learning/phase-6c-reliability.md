# Phase 6C: reliability audit

The exact rules are in [agent.md](../agent.md), [ingestion.md](../ingestion.md) and the
[roadmap](../../PROJECT_ROADMAP.md). This guide explains the ideas behind the phase, using its
real bugs as examples. Each section answers one question: how do you find out that something
that "works" is wrong, and how do you keep it fixed?

## What the phase did, in one picture

```text
saved live runs ──read again──▶ defects ──▶ failing test ──▶ fix ──▶ test passes, stays
reports 2B–6B ─┘                                 (red)                     (green)
code ──────────┘

dev database ──▶ coverage snapshot (dated, saved) ──▶ "how much can the ranking use?"
```

No new feature, model or architecture. Every change is either a fix for a reproduced bug or
a measurement.

## Regression testing: red, then green

A **regression test** pins a bug that has been found: it fails while the bug exists and
passes once it's fixed. If the bug comes back later, the test fails again.

The order matters. In this phase every fix started with a test that **failed first**:

```text
$ pytest tests/test_agent_reliability.py      (before any fix)
23 failed, 5 passed
```

Why insist on seeing it fail?

- A test written after the fix may pass for the wrong reason, for example because it never
  reaches the code it is meant to test. A failing test proves that it detects the bug.
- The failure message describes the bug exactly, which is better than a vague bug report.

**A warning from this phase:** 5 tests passed before any fix. They checked that filters the
user *did* ask for are kept, by asserting that the key `filters_not_applied` was missing.
Before the fix, that key never existed, so they passed trivially. A test that can't fail yet
proves nothing yet. These tests only mean something next to the one that checks the key *does*
appear when it should.

## Root-cause analysis: the symptom is not the bug

**Worked example: the Berlin failure.** The live check asked, "Find data engineer jobs and
save the first one." The assistant saved nothing.

| Question | Answer |
|---|---|
| Symptom | Nothing was saved |
| First guess | The write guard blocked the save |
| What the trace showed | `search_jobs(query="data engineer", locations=["Berlin"])` returned no jobs, so there was nothing to save |
| Why Berlin? | The user never said it. It is the city in the fictional profile, and the model copied it into the search |
| Why could it? | `search_jobs` applied every filter the model sent |
| Root cause | No code separated *what the user asked for now* from *what the profile says* |

The prompt already said "only the filters the user asked for", and the model ignored it. A
second prompt rule would be a hope, not a fix. The fix is in code
([tools.py](../../src/jobmatch_ai/agent/tools.py), `unrequested_filters`):

- A filter must be supported by the user's words in this conversation.
- A filter without support is dropped and reported back as `filters_not_applied`.
- The note sent with it says that saved preferences belong to `recommend_jobs`.

This is the same principle as the write guard: **decide in code, from the user's words, not
from the model's interpretation**.

**The cost of the fix:** a place that the model translates ("Deutschland" when the user wrote
"Germany") is dropped too. The search then becomes wider than asked, never narrower, and the
dropped filter is reported. That is the safer direction.

## Evaluation false positives: when the test says "pass" and the answer is wrong

An evaluation can be wrong in two directions:

| | The answer was right | The answer was wrong |
|---|---|---|
| **Check says pass** | true pass | **false positive**: the dangerous one |
| **Check says fail** | false negative: costs a look | true fail |

A false negative costs you a look at the transcript. A false positive hides a bug behind a
green number.

**Worked example: the skill-gap check (run 2).**

1. Turn 1 listed jobs in a table *without job numbers*.
2. Turn 2: "What skills am I missing for the first one?"
3. The model called `compare_job_to_profile(job_id=1)`. That is job #1 in the database, a
   payments operations role, not the first job in the table.
4. The check asked only whether `compare_job_to_profile` ran successfully. It had, so the
   scenario passed.

The fix ([agent_eval.py](../../src/jobmatch_ai/evals/agent_eval.py)) makes each check state
exactly what must be true:

| Scenario | Old check | New check |
|---|---|---|
| skill_gap | the tool ran | `job_id` equals the first job of the previous reply |
| search | the tool ran | the arguments contain Berlin, and the reply shows only jobs the search returned (and at least one if any were found) |
| save | "is #N among the saved jobs?" | the *newly* saved set is exactly {#N} |
| every scenario | the trace shows no write | saved jobs, dismissals, memories and preferences are the same in the database before and after |

The last row matters because the trace records what the model *asked for*, while the database
records what *happened*. If they ever disagree, the database is the truth.

[test_agent_eval_checks.py](../../tests/test_agent_eval_checks.py) feeds the checks replies
shaped like the recorded false positives and asserts that they now fail. These are **tests of
the tests**.

## Grounding failure modes

"Grounded" means every fact in an answer comes from a tool result. Checks of this kind fail in
recognisable ways.

**1. The evidence contains more than facts.**

The tool results were checked as JSON text, so `"id": 365` was part of the evidence. An answer
saying "#365 has 365 applicants" therefore passed the number check: the number 365 did appear
in the evidence, but as an id, not as a count.

- **Fix:** remove ids and job references from the evidence before numbers are checked.
- **Lesson:** "the string appears somewhere" is weaker than "this fact is stated".

**2. The evidence is right, but about another thing.**

"#365 is fully remote" passed as long as the word "remote" appeared anywhere in the results,
for example in another job or in the user's request.

- **Fix:** each job keeps its own facts (`Evidence.job_facts`). A sentence about exactly one
  job may only call it remote, hybrid, on-site or a level if *that job's* data says so.

**3. The check is too strict and blocks honest answers.**

"#365 is in Istanbul; the posting doesn't say whether it is remote" mentions "remote", but it
claims the opposite.

- **Fix:** sentences that hedge ("not", "whether", "may", "unknown") are left alone. Tests
  cover these honest sentences, so the fix can't silently become too strict.

**4. The check cannot see meaning.**

"A Python-backend-focused role" for a data science job contains no number, skill, employer or
workplace word, so word-level checks can't catch it. That stays a known gap. Only reading the
answers (human review, Phase 7) or a different kind of check would find it.

A grounding check is a **filter for specific invented details**, not a truth detector. Say
exactly what it catches.

## Missing versus incorrect data

The coverage snapshot (`python -m jobmatch_ai.evals.coverage`) showed on 2026-12-21:

| Data | Share of 1,212 jobs |
|---|---|
| With any skill | 5.2% |
| Salary missing | 84.7% |
| Seniority missing | 50.7% |
| Remote type unknown | 68.2% |

**Missing** ("the posting doesn't say") and **incorrect** ("the posting says on-site, but we
stored remote") are different problems, and the code treats them differently:

- **Missing:** the ranking uses the *typical* value of the feature, so a job isn't punished
  for silence. The explanation says "Not known: which skills the job requires".
- **Incorrect:** a stored value is believed. A wrong "senior" pushes a job up or down, and
  nothing in the ranking can notice.

That is why extraction rules drop values without evidence (2B). A missing value is visible and
honest; a guessed value is invisible and may be wrong.

It is also why "the skill features barely matter" is a statement about **coverage**, not about
the idea of skill matching. With 5% coverage, the ranking can't show whether skills help.
Phase 7B will compare the ranking before and after more extraction, with the weights held
fixed, so that only the data changes.

## Reliability versus model accuracy

These are two different questions:

- **Accuracy:** how often is the model's output right?
- **Reliability:** when the model is wrong, what happens?

This phase changed only reliability. The model is the same and may still:

- obey an instruction hidden in a posting;
- pick the wrong job;
- invent a qualification.

What changed is what code does when that happens:

- **A write the user didn't ask for** is blocked by the guard, whatever the model decided.
- **A save redirected to another job** is blocked, because the target must be the job the
  user pointed at.
- **A requested save** is confirmed from the database even when the final answer is replaced.
- **An answer with an invented claim** is replaced by a fallback built from the tool results.

[test_agent_injection.py](../../tests/test_agent_injection.py) uses a fake model that **obeys
every injection**. That is the worst case for accuracy, and these tests show what is still
refused. They say nothing about how often a real model obeys. Measuring that is Phase 7C. So
"blocked in every test" is a statement about code, not about the assistant's behaviour with
real users.

## Why independent evaluation matters

Every evaluation so far was designed, labelled and run by the same author (with an AI
assistant). The weaknesses that follow are listed in the roadmap's Phase 7 readiness section.

- **AI labels:** they measure agreement with one AI judge, not with people.
- **Pilot examples were inspected:** the 40 pilot postings shaped the rules, so their scores
  are optimistic. This is why 60 postings stay reserved and unseen.
- **Labels that resemble the ranker:** the recommendation labels judge role, place and level,
  which are also weighted features. The weighted ranker is graded partly on its own criteria.
- **Few, invented candidates:** 10 profiles. Intervals reflect the choice of profiles, not
  label errors.
- **The live agent check found its own false passes only when someone read the transcripts.**

Independent evaluation means labels, test data or reviewers that had no influence on the
system being tested. It is the only way to separate "the system is good" from "the system is
good at the test we wrote for it".

## Try it

```bash
export JOBMATCH_TEST_DATABASE_URL=postgresql+psycopg://jobmatch:jobmatch@localhost:5432/jobmatch_test
uv run pytest tests/test_agent_reliability.py tests/test_agent_injection.py tests/test_agent_eval_checks.py

# Undo one fix and watch its test fail, e.g. in agent/answers.py replace
#   grounding.states_amount(numbers, v)  with  grounding.states_amount(facts, v)
uv run pytest tests/test_agent_reliability.py -k job_number   # fails: the id backs "365"

# The data the ranking can use today (no API calls; writes a dated report)
uv run python -m jobmatch_ai.evals.coverage
```

## Interview questions

**1. Tell me about a bug your own tests didn't catch.**
The live check's skill-gap scenario passed while the assistant compared the wrong job. The
check only asked whether the comparison tool ran. I found it by reading the saved transcript.
Now the check requires the exact job id from the previous reply, and a test feeds it the
recorded wrong answer to prove it fails.

**2. Why did "find data engineer jobs and save the first one" save nothing?**
The model added the profile's city to the search, found no data engineer jobs in Berlin, and
had nothing to save. The root cause was that `search_jobs` trusted every filter the model
sent. Now filters must come from the user's words in the conversation. Others are dropped and
reported as `filters_not_applied`. Stored preferences belong to recommendations, not searches.

**3. Why write the failing test before the fix?**
To prove the test detects the bug. Five of my new tests passed before any fix because the key
they checked for couldn't exist yet. A test that can't fail tells you nothing until something
else shows it can.

**4. Your answer checker accepted "#365 has 365 applicants". Why?**
The evidence was the tool results as JSON, and `"id": 365` contains 365. The check confirmed
that the string appeared, not that a count was stated. Removing ids before checking numbers
fixed it. More generally, evidence should hold facts, not identifiers.

**5. How do you stop an answer calling a job "fully remote" when it isn't?**
Each job's own facts are kept separately. A sentence about exactly one job may only use a
workplace or level word that this job's data contains. A hedged sentence, such as "it doesn't
say whether it is remote", passes. It's a word-level check, so loose descriptions without
those words still get through.

**6. What is the difference between a false positive and a false negative in an evaluation?**
A false positive passes a wrong answer, and a false negative fails a right one. False
positives are worse because they hide bugs behind a good number. I now compare the database
before and after each scenario, because the trace shows what the model asked for, not what
happened.

**7. Does your assistant resist prompt injection?**
Not completely. Writes need the user's own request, checked in code, so an obeyed injection
can't save, dismiss, change preferences or store memories in my tests. But an injection could
still influence which jobs are searched or how an answer is phrased, within what the checks
allow. How often the real model obeys is unmeasured; that is Phase 7C.

**8. Why is missing data better than a guess?**
Missing data is visible: the ranking uses a typical value and the explanation says "not
known". A wrong guess is invisible and moves the ranking. That is why extraction stores
nothing without evidence.

**9. Your weighted ranker beats the vector baseline. Should we believe it?**
Only partly. The labels are AI-made, there are 10 invented candidates, and the labels judge
place and level, which are also ranking features. The gain on the `role` grade is negative,
and personalisation's interval includes zero. Phase 7 needs human labels to settle it.

**10. What would you do if a request like "Save the first one. Actually, don't save it." came in?**
That was a real bug: the guard skipped the negated request and saved the job. Now a request
taken back without naming a job blocks the write and asks the user. A "don't" that names a job
(as in "save #1, don't save #2") only removes that job.
