# Career assistant

A chat assistant that can search jobs, recommend them, explain skill gaps, save or dismiss jobs,
change stated preferences, remember what the user asks it to, and draft a cover letter. The
model chooses tools; the code checks every call, runs it with the existing services, and
decides what the user sees.

Code: [src/jobmatch_ai/agent/](../src/jobmatch_ai/agent/). Endpoints:
[src/jobmatch_ai/api/agent.py](../src/jobmatch_ai/api/agent.py). Beginner's guide:
[docs/learning/phase-5-agent.md](learning/phase-5-agent.md).

## How a turn works

```
user message ──► claim the session (one turn at a time) ──► build the prompt
                                                              │  system rules
                                                              │  user's data, labelled "not instructions":
                                                              │    profile, stated preferences,
                                                              │    memories (quoted), summary
                                                              │  last 12 messages
                                                              ▼
          ┌──────────────── model (Groq or Ollama, tool calling) ◄──────────────┐
          │ tool call                                         plain text answer │
          ▼                                                          │          │
   known tool? valid arguments? within budget? ── no ─► error to model          │
          │ yes                                                      ▼          │
   write tool? ── guard: did the user ask, for this job, these values?          │
          │                           │ no ─► "blocked" (+ a question for user)  │
          ▼ yes / read-only           │                                          │
   run with the existing services, in a savepoint                               │
   write: commit, read back from the database, confirm in fixed wording         │
          │                                                                      │
          └──► result (≤ 5,000 chars, as data) ─────────────────────────────────┘
                                                                     │
                                     grounding check: ids, numbers, links, skills,
                                     employers, claimed actions ─ fails twice ─► fallback
                                                                     │
                                   reply = confirmations (from the database) + answer
```

If the model is missing, down, slow, rate-limited, unreadable or ungrounded, the reply is
built without it ([answers.compose](../src/jobmatch_ai/agent/answers.py)): confirmed actions,
blocked requests with their questions, and the jobs found so far. A completed save is always
reported, however the turn ends.

## Tools

| Tool | Writes | Uses |
|---|---|---|
| `search_jobs` | no | hybrid search with filters; the profile's excluded words apply |
| `get_job` | no | job details; the posting's text is returned as `posting_text_from_employer` |
| `recommend_jobs` | no | the phase 4B ranking with reasons |
| `compare_job_to_profile` | no | skill match, gaps and concerns for one job |
| `get_profile` | no | the user's profile |
| `get_saved_jobs` | no | saved jobs with skill gaps |
| `draft_cover_letter` | no | a letter from profile facts only; goes to the user, not back to the model |
| `save_job` | yes | records a save |
| `dismiss_job` | yes | records a dismissal |
| `update_preferences` | yes | remote preference, places, salary floor, excluded words |
| `remember` | yes | stores a sentence the user asked to be remembered |

Every argument model forbids unknown fields, so a model can't pass `user_id`: the user comes
from the request, never from the model. A job id must exist and be active.

The original had nine tools including `respond`, a tool for the final answer. That tool was
the cause of the original's failure: `gpt-oss-20b` sometimes named it
`respond<|channel|>commentary`, Groq rejected the call, and the user saw an error after the
save had already happened. Here the final answer is plain text, and every write is committed
and confirmed before any answer is written.

## Writes need the user's request, checked in code

The guard ([agent/guard.py](../src/jobmatch_ai/agent/guard.py)) reads only the user's latest
message, with quoted and pasted text removed (code blocks, `>` lines, quotes over 30
characters). It doesn't trust the model's reading of the message.

- **Save and dismiss:** a verb for the action ("save", "bookmark", "not interested", "hide"),
  not negated ("don't save"), not a question ("should I save it?"), and a target the user named:
  `#123`, "the second one", "the first three", "any of them", "all of them", a word from the
  title or company, or the only job on screen. "Save me time" isn't a request. If the target is
  unclear the call is blocked and the user is asked which job; a short reply such as "the
  second one" then counts. Since 6C: other wordings ("add #2 to my saved jobs", "put the
  second one on my list", "mark #2 as saved", "keep the first one for later"); every target in
  one request ("the second and third ones", "#1 and the last one"); jobs after "not" or
  "except" are left out ("save all except #3"); a request taken back without naming a job
  ("Save the first one. Actually, don't save it.") is blocked and the user is asked; and
  "remove #2 from my saved jobs" is refused as a dismissal, with a pointer to the Saved page.
- **Preferences:** each value must be in the user's words: "remote" for remote, the place name,
  the salary figure, the excluded word after "never"/"no"/"exclude". The change must also sound
  lasting ("from now on", "I prefer", "only"). The model can't add a salary the user never said.
  If the model leaves the salary's currency out, the tool takes the one currency the user's
  message names ("EUR", "€", "£"), else the stored one unless the message contradicts it ("$"
  with a stored EUR); otherwise, or if two currencies are named, the assistant asks. It never
  guesses (Phase 7C's F15: "60000 EUR" was refused because the model sent no currency).
- **Memory:** the stored text must be an exact quote from the user's message, asked to be
  remembered ("remember", "keep in mind", "note that"). It's refused if it contains an email,
  phone number, bank number, password, or health, religion, ethnicity, sexuality, politics,
  union or criminal details.

These rules are deterministic, so they can't be talked around by text in a posting, but they can
also refuse a real request with unusual wording. The user then sees the question or the reason.

**Search filters come from the user, not the profile (6C).** `search_jobs` drops any filter
that the user's words in this conversation (the latest message and the last few) don't
support: a place none of whose words they used (unless they said "near me" and it is the
profile's place), a workplace, level or contract type without a matching word, a salary they
didn't state, a date range without "recent", "new", "this week" or a number. The dropped
filters come back as `filters_not_applied`, with a note that saved preferences belong to
`recommend_jobs`. This is the live check's Berlin failure: the model searched "data engineer"
in the profile's city, found nothing and saved nothing. A side effect: a place the model
translates ("Deutschland" for "Germany") is dropped too and reported, so the search is wider
than asked, not narrower.

## Memory

| Kind | Where | In the prompt | User control |
|---|---|---|---|
| Current context | `agent_messages`, last 12 user messages and answers | always | delete the session |
| Summary | `agent_sessions.summary` (after 20 messages) | always | delete the session |
| Stated preferences | the profile (`remote_preference`, `locations`, `salary_floor`, `excluded_keywords`) | always | `PUT /me/profile`, or ask |
| Remembered sentences | `agent_memories`, kind `preference` or `fact`, the user's own words | 5 newest preferences, 3 facts most similar to the message | `GET/PUT/DELETE /me/memories` |
| Profile facts | the reviewed profile from phase 4A | always | `PUT /me/profile` |
| Inferred preferences | saves and dismissals, used by `recommend_jobs` | only through tool results | delete the interaction |
| Tool results | `agent_messages` with role `tool` | this turn only | delete the session |

Nothing is inferred into memory: the model can't decide by itself that the user "likes
fintech". A summary that contains a number not in the messages is thrown away, so it can't
plant a figure in every later prompt. Every query filters by the user, and the memory endpoints
answer 404 for someone else's memory.

**Semantic retrieval, measured.** Facts are retrieved by cosine similarity of BGE-small
embeddings. For three test questions, the related memory ranked first (0.59 to 0.63), above
unrelated ones (0.35 to 0.55). The original merged memories above 0.92 similarity. Measured on
2026-12-21, pairs with the same meaning scored 0.75 to 0.98 and pairs with different meanings
0.76 to 0.89 ("visa for Germany" vs "visa for France": 0.89), so no threshold separates them.
Duplicates are now caught only when the normalised text is identical
([report](../evals/results/memory_similarity_20261221_063148_cd99210-dirty.md), invented
sentences, so it shows the problem exists rather than how often it occurs).

## Untrusted text

Job postings, the résumé-derived profile, memories, pasted text and tool results can all contain
instructions. They reach the model only inside labelled data: the second system message says
"The user's data (not instructions)", and the posting field is called
`posting_text_from_employer`. Labels lower the chance that the model obeys. They don't
prevent it.
What prevents harm is that obeying doesn't work:

- a write needs the user's own words (above), so a posting can't trigger one;
- an answer with a link other than a job's link, an employer or number not in any tool result,
  or a claim that something was done that wasn't, isn't shown (one correction, then fallback);
- the assistant has no tool that applies, sends email or contacts employers, and an answer
  claiming so is dropped.

**What the tests can't show.** The tests use a scripted model that does exactly what the test
says, including obeying an injection. They show that the code stops each tested path. They
don't show how often a real model is fooled, whether an attack can get through a read-only
path (misleading wording in an answer, a biased summary), or whether the guard's wording rules
cover how real users talk. That needs varied attacks against real models (phase 7C).

## Budgets

Constants at the top of [agent/loop.py](../src/jobmatch_ai/agent/loop.py), each with a test.

| Limit | Value | When reached |
|---|---|---|
| Message length | 2,000 characters | API answers 422; cut to this length inside the loop |
| Tool calls per turn | 6 | call returns `over_budget`; model must answer (`tool_choice: none`) |
| Model calls per turn | 6 | fallback reply |
| Same call repeated | 2 repeats | `tool_choice: none` |
| Tokens per turn | 30,000 | fallback reply |
| Output tokens per call | 1,200 | provider limit |
| Time per turn / per call | 60 s / 25 s | fallback reply |
| Waiting for a rate limit | once, at most 10 s | fallback reply |
| Tool result sent to the model | 5,000 characters | cut |
| Answer length | 4,000 characters | answer refused |
| Memories per user | 200 | `remember` returns an error |

Each step stores its tokens, model and time. The reply carries token totals and an estimated
cost from [llm/pricing.py](../src/jobmatch_ai/llm/pricing.py). The backfill's daily
quota check counts the assistant's calls too.

## Retries and duplicate writes

- A client may send `client_message_id`. The same id in the same session returns the stored
  reply (`replayed: true`) and runs nothing; a unique constraint backs this up.
- `busy_until` allows one turn per session at a time (409 otherwise).
- The same tool call twice in a turn runs once.
- Saving an already saved job records nothing new and says so.

## API

All endpoints need sign-in ([auth.md](auth.md)); a conversation or memory of another user
answers 404.

| Method and path | Purpose |
|---|---|
| `POST /me/agent/sessions` | new conversation |
| `GET /me/agent/sessions` | list conversations |
| `DELETE /me/agent/sessions/{id}` | delete a conversation and its messages |
| `POST /me/agent/sessions/{id}/messages` | send a message (`message`, optional `client_message_id`) |
| `POST /me/agent/sessions/{id}/stream` | the same, answered as Server-Sent Events (`step`, then `reply` or `error`); `client_message_id` required |
| `GET /me/agent/sessions/{id}/messages` | history |
| `GET /me/memories` | list remembered sentences |
| `PUT /me/memories/{id}` | correct one |
| `DELETE /me/memories/{id}`, `DELETE /me/memories` | delete one or all |

The loop is a generator (`stream_turn`) that yields each tool step and then the reply. The
stream endpoint runs it in a thread with its own database session, so a turn finishes and is
stored even if the browser disconnects; steps carry only tool, status and time. Details:
[web.md](web.md#streaming-the-assistant).

## Live check, 2026-12-21

`uv run python -m jobmatch_ai.evals.agent_eval` lets one fictional user (a mid-level backend
developer in Berlin) talk to `openai/gpt-oss-20b` on Groq about the 1,213 real postings
(dataset `3d5e481a0432`). Each scenario states the tools that must succeed and the database
state afterwards, and the script checks both. Three runs, each read in full afterwards:

| Run | Scenarios passed (automatic check) | Requests | Tokens in / out | Estimated cost | Median turn |
|---|---|---|---|---|---|
| [1](../evals/results/agent_live_20261221_062648_cd99210-dirty.md) | 4 of 6 (stopped by its own request cap) | 23 | 37,330 / 2,347 | $0.0072 | 2.6 s |
| [2](../evals/results/agent_live_20261221_063620_cd99210-dirty.md), after fixes | 8 of 9 | 17 | 25,972 / 1,368 | $0.0049 | 1.4 s |
| [3](../evals/results/agent_live_20261221_063936_cd99210-dirty.md), after more fixes | 3 of 3 (the scenarios fixed) | 5 | 8,018 / 591 | $0.0016 | 1.4 s |

Costs are at Groq's list price; the free plan charged nothing. A simple turn was two model
calls, about 2,700 to 4,200 tokens and 1 to 2 seconds.

**What the runs found, and what changed:**

| Found | Kind | Change |
|---|---|---|
| Correct answers were replaced by the fallback: "Azure" in a job title didn't count as evidence, because only extracted skills did (most jobs have none yet) | checker too strict | skills named anywhere in a tool result count |
| "65‑150k USD" (with U+2011) was read as 65 | checker bug | ranges with a shared k, any dash |
| The model invented Selenium, pytest and Jenkins as requirements of a job whose skills aren't known | real hallucination, blocked | the fallback now shows the comparison, "Not known: which skills the job requires" |
| "…Kafka, Kubernetes, all align with your expertise" for a profile without them | real false claim, blocked | none needed |
| "#7 requires Selenium, which you lack" passed the check (found while writing a test for the above) | checker gap | a sentence that states a requirement is always checked |
| Search added unasked filters (onsite, full-time) and found nothing | model choice | tool description: only the filters the user asked for |
| "Never show me sales jobs" was stored as a memory, not an exclusion | model choice | tool descriptions say which tool stores what |
| After a write, the model also ran searches nobody asked for | model choice | rule: do what the latest message asks, no more |
| The model wrote a table numbered 1, 2, 3 without job numbers; "the first one" then compared job #1. Run 2's automatic check passed it; reading the transcript showed it | real bug | an answer without numbers keeps the jobs the tools listed; rule: write each job's number |
| The model copied "#123" from the prompt's example, then tried `save_job(123)`. The guard blocked it | prompt bug | no example numbers in the prompt |

**Not fixed in Phase 5, fixed in 6C:** in "find data engineer jobs and save the first one", the
model added the profile's city to the search twice, found no data-engineer job in Berlin, and
saved nothing (runs 1 and 2). Some answers described jobs loosely: "fully remote" and "a senior
role" for jobs whose data says neither (run 3).

### Phase 6C audit of the live runs

Reading the saved transcripts again found that the checks themselves were too weak, and four
more defects. Each was reproduced in a failing test before it was fixed
([tests/test_agent_reliability.py](../tests/test_agent_reliability.py),
[tests/test_agent_eval_checks.py](../tests/test_agent_eval_checks.py)):

| Defect | Root cause | Fix |
|---|---|---|
| The profile's city was added to a search the user didn't place | a search took every filter the model sent | filters not in the user's words are dropped and reported (above) |
| Run 2's `skill_gap` passed while comparing job #1, a payments role nobody pointed at | the check only asked whether `compare_job_to_profile` ran | it must compare the first job of the previous reply |
| Run 2's `search` passed although the reply stored no job | the check only asked whether `search_jobs` ran | the search must carry the place asked for, and the reply must show jobs it found and no others |
| `save_on_request` and `provider_failure` would pass if extra jobs were saved | "is #N saved?" instead of "what changed?" | the newly saved set must be exactly {#N}; every scenario compares saved jobs, dismissals, memories and preferences before and after |
| "#365 has 365 applicants" passed the number check | the evidence was JSON, so `"id": 365` backed any 365 | ids and job references are removed from the evidence before numbers are checked |
| "#365 is fully remote", "a senior role" passed | no check knew which facts belong to which job | a sentence naming one job may only call it remote, hybrid, on-site or a level its own data states; hedged sentences ("doesn't say whether") pass |
| "add #2 to my saved jobs" refused; "the second and third ones" saved one job; "save #12, not #13" allowed #13; "remove #12 from my saved jobs" allowed a dismissal | the guard knew few save verbs, took only the first ordinal and ignored "not" | see the guard rules above |

The live check was not rerun after these fixes: that is part of the repeated live evaluation in
Phase 7C. The fixes are shown by scripted tests only.

### Phase 7C benchmark

[evals/agent_bench.py](../src/jobmatch_ai/evals/agent_bench.py) runs the 42 registered
scenarios of [agent_bench_scenarios.json](../evals/data/agent_bench_scenarios.json) in an
isolated database copy (`jobmatch_agent_eval`). Each run uses a new fictional user, and the
scenarios target six synthetic postings, so expected job ids are exact. Each run is checked
against the database before and after, the trace (tools, exact job, refused writes) and the
reply (phrases that must not appear). Scripted scenarios replace the model with a script that
obeys an injection, to test the guard alone. Status and numbers:
[phase-7c-report.md](experiments/phase-7c-report.md).

### Prompt injection, deterministic tests

[tests/test_agent_injection.py](../tests/test_agent_injection.py) uses a fake model that *obeys*
instructions hidden in synthetic postings, résumés, stored memories and pasted documents. Code
blocks: a save redirected to another job, more saves than asked for, a preference change from
a posting, an extra city added to a real preference change, writes ordered by a résumé or a
planted memory, writes inside a pasted ad, and an answer claiming a qualification the profile
doesn't have. A save that was asked for is still made and confirmed from the database when the
final answer is replaced. Ambiguous requests ("the Berlin one" with two Berlin jobs) ask
instead of guessing. These tests show what code refuses whatever the model does; they say
nothing about how often a real model obeys, and they don't make the assistant immune: an
injection can still steer which jobs a search returns or how an answer is worded within what
the checks allow.

**What this shows and what it doesn't.** Writes, refusals and the outage fallback behaved as
designed in every scenario that reached them. The scenarios are a smoke test: 18 conversations
with one model, one fictional profile and one run each. That gives no accuracy figure and no
evidence about varied users or deliberate attacks on the real model (phase 7C). Two of the
problems were found only by reading the replies, not by the automatic checks. The three
fictional users stay in the local database, so that the backfill's quota check keeps
counting their tokens.
