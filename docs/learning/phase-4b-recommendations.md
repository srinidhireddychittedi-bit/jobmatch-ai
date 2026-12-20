# Phase 4B: recommending jobs

The exact rules and results are in [recommendations.md](../recommendations.md). This guide explains the ideas.

## Search and recommendation

In **search**, the user says what they want. In a **recommendation system**, nobody typed anything: the
system has to work out what fits from a profile and from past behaviour.

There are two classic families:

| | Content-based filtering | Collaborative filtering |
|---|---|---|
| Idea | "This job resembles your profile" | "People like you saved this job" |
| Needs | Descriptions of jobs and people | Many users with many clicks |
| New job | Works at once | Can't be recommended until somebody clicks |

We have no users yet, so ours is content-based.

## Two stages

**Candidate generation** quickly picks a few hundred plausible jobs. Missing a good job here is final, so it
should be generous. **Ranking** calculates detailed features for only those and orders them.

With 1,213 jobs we could rank all of them. With a million we couldn't. We use three generators because each
has a blind spot: similar text, shared skills, similarity to saved jobs. Their union is ranked.

## Cosine similarity

An embedding is a list of numbers that represents meaning. Cosine similarity compares directions:

```text
cos(a, b) = (a · b) / (|a| × |b|)

a = (1, 2), b = (2, 1)
a · b = 1×2 + 2×1 = 4        |a| = |b| = √5
cos = 4 / (√5 × √5) = 0.8
```

1 means the same direction, 0 unrelated. In practice BGE's values are squeezed together: for our test
profiles the *typical* job has about 0.56 and the *best* about 0.77. So we stretch 0.55..0.80 over 0..1:
0.70 becomes (0.70 − 0.55) / 0.25 = 0.6. Without this, a good and a typical job would differ by only 0.2 × the weight.

Choose the band badly and jobs tie at the top. That happened in the original project.

## Features

A **feature** is one measurable fact, as a number. **Feature engineering** is choosing and calculating them. Ours
all run from 0 to 1, so that the weights alone decide their importance. If salary were in euros, 80,000
would drown everything else.

Skills: a job requires Python, SQL, Kafka and Docker, and you have Python and SQL. The value is 2/4 = 0.5.

### Missing isn't zero

If a posting says nothing about skills, is the overlap 0? No: we don't know. So a feature can be `None`.
The score still needs a number, and choosing it is called **imputation**. The usual choice is the middle, 0.5.

For skills that was wrong, and only measuring showed it. A typical overlap is 0.17. With 0.5 for
"unknown", a job whose skills we *had* read nearly always lost to one we hadn't. The better stand-in is
the typical value.

## The weighted score

```text
score = Σ weight × value          the weights add up to 1
```

Compare two jobs (other features equal and left out):

| | semantic × 0.50 | location × 0.12 | seniority × 0.10 | Sum |
|---|---|---|---|---|
| A: very similar, wrong country, level unknown | 0.90 → 0.450 | 0 → 0 | 0.5 → 0.050 | 0.500 |
| B: similar, right place, right level | 0.65 → 0.325 | 1 → 0.120 | 1 → 0.100 | **0.545** |

Vector-only ranking prefers A, the weighted one B.

The weights are a **heuristic**: a person's judgement. In **supervised learning** an algorithm would find them
from many examples of jobs that people did or didn't want.

| | Heuristic ranking (this phase) | Supervised ranking (phase 9A, if data allows) |
|---|---|---|
| Weights come from | A person | Training on labelled examples |
| Needs labels | Only to evaluate | Thousands, to train *and* to evaluate |
| Explaining a result | Easy: a sum of parts | Harder |
| Main risk | Wrong intuition | Overfitting, learning biases from clicks |

Don't call the first one machine learning in an interview. Saying clearly that it isn't is a strength.

## Cold start

A new user has no history, and a new job no clicks. We rely on the profile, and on the job's text. Personalisation
starts only after three decisions.

## Personalisation

**Stated** preferences are what you write; **inferred** ones are what your clicks suggest. People
often write "remote" and save office jobs.

For each feature we compare liked with dismissed jobs. Say the liked jobs had location 1, 1, 1 and
the dismissed ones 0, 0, 0:

```text
gap    = 1 − 0 = 1
trust  = n / (n + 10) = 6 / 16 = 0.375
factor = exp(2 × 0.375 × 1) = 2.12
weight = 0.12 × 2.12 = 0.254  →  divided by the new sum 1.134  →  0.224
```

`n / (n + 10)` is **shrinkage**: with little evidence, stay close to the default. `exp` makes equal and opposite gaps
multiply and divide by the same amount, and a factor can't become negative.

Two traps, both covered by tests:

- **Repeated clicks.** Saving one job five times must not count as five opinions.
- **Learning from gaps in the data.** If the liked jobs happen to have known skills, the user doesn't
  therefore care about skills.

The second strategy is the **centroid**: the average vector of the saved jobs. Jobs near it get a bonus.
Its weakness: someone who saves both design and data jobs gets an average in between, near neither.

## Diversity

Ten jobs from one company can each be a good match and still be a bad list. We go down the ranking and skip
a company's third job. This is **greedy**: simple, and good enough. The cost is measured: NDCG@10 was 0.659
with the limit and 0.643 without, a difference that could be chance.

## Measuring a ranking

| Metric | Question |
|---|---|
| Precision@10 | How many of the ten are good? |
| Recall@10 | How many of all good jobs are among the ten? |
| NDCG@10 | Are the best ones at the top? |
| Coverage | How many different jobs do people see? |

NDCG by hand. Three jobs with the grades 1, 2, 0, in that order. The gain is 2^grade − 1, so 1, 3, 0, and it is divided by log2(position + 1):

```text
DCG   = 1/1 + 3/1.585 + 0 = 2.893
ideal = 3/1 + 1/1.585 + 0 = 3.631      (order 2, 1, 0)
NDCG  = 2.893 / 3.631 = 0.797
```

**A bootstrap interval** answers: would the result hold for ten other candidates? Draw ten candidates at random,
with repeats, calculate the average difference, and repeat thousands of times. The middle 95 % is the interval.
If it includes 0, don't claim a winner.

### What our numbers teach

- Weighted beat vector by 0.327 on `fit` and lost by 0.133 on `role`. **The label decides who wins.** Always say
  what a label measures.
- Our `fit` label contains place and level, and so does the formula. That is **circular** to a degree,
  and we say so next to the result.
- An **ablation** removes one part and measures again. Without location the advantage nearly
  vanished, so location is what we really added.
- Personalisation showed no gain. That's a result too, and hiding it would be dishonest.
- The measuring procedure can be the bug. The original project removed saved jobs from the results but not from the
  ideal list, which made its own system look worse.
- Looking at real output still matters. All tests passed while remote jobs for Argentina got full marks for a candidate in Berlin.
  One glance at a real list found it.

## Try it

```bash
uv run alembic upgrade head
uv run uvicorn jobmatch_ai.api.app:app
```

In a second terminal:

```bash
curl -s -X PUT localhost:8000/me/profile -H 'content-type: application/json' -d '{
  "target_titles": ["Backend Engineer"], "seniority": "senior", "locations": ["Berlin"],
  "remote_preference": "remote", "skills": [{"name": "python"}, {"name": "postgresql"}]}'
curl -s 'localhost:8000/me/recommendations?limit=5'
curl -s 'localhost:8000/me/recommendations?limit=5&ranking=vector'      # compare
curl -s localhost:8000/me/interactions -H 'content-type: application/json' \
  -d '{"job_id": 1, "type": "save"}'                                    # use an id from the list
curl -s localhost:8000/me/skill-gaps
curl -s -X DELETE localhost:8000/me/interactions/1                      # undo
```

Exercises: save three jobs of one kind and look at `weight_factors`. Set
`JOBMATCH_RECOMMENDATION_WEIGHTS='{"semantic": 1}'` and compare. Calculate one job's score by hand from its `features`.

Read the code in this order: `recommendations/features.py`, `scoring.py`, `candidates.py`, `service.py`
(`rank_jobs`), `explain.py`, then `tests/test_recommendation_units.py`.

## Interview questions

1. **Why two stages?** Detailed features for every job are too slow at scale. A cheap first stage finds
   a few hundred, a precise second stage orders them.
2. **Is this machine learning?** The embeddings come from a pretrained model. The ranking is a hand-weighted formula, and
   its personalisation is a fixed rule. I trained nothing.
3. **Why not train a model?** There are no real interactions and no human labels. A model trained on my own AI
   labels would learn my assumptions. I record impressions and decisions so that it becomes possible.
4. **How do you treat missing data?** It stays `None` until scoring, is shown as unknown, and counts as a typical value.
   For skills I measured that 0.5 punished jobs whose skills were known.
5. **How do you handle cold start?** The profile alone ranks. History needs three decisions, and shrinkage
   keeps its effect small at first.
6. **Did you beat the baseline?** On a label including place and level, yes: 0.659 against 0.332. On the kind
   of work only, no: 0.648 against 0.781. The labels are by an AI and there are ten test candidates.
7. **Isn't that comparison biased?** Partly. The label and the formula share place and level. It shows that the
   formula respects constraints. Only user behaviour or independent human labels can show that people prefer it.
8. **Does personalisation work?** Tests show that it moves jobs in the intended direction. The evaluation showed no gain:
   +0.006 [−0.083, +0.094]. With so few good jobs left, the test couldn't detect a small one.
9. **Why did the original lose to the baseline?** With a fair procedure the loss disappeared, and with its
   own procedure it came back. That suggests the measurement, but the intervals include 0, so I can't prove it.
10. **How do you stop an LLM from inventing reasons?** It gets only checked facts and may only reword the good
    ones. The text is checked for other skills, numbers and claims. If it fails, a template is used.
11. **Why log impressions?** A click rate needs to know what was shown. A job without clicks may never have been seen. The position
    matters too, because people click what is on top.
12. **What could be unfair here?** Personal characteristics aren't used, but indirect effects remain: the
    embeddings may carry biases, and estimating level from years disadvantages people who learned quickly.
