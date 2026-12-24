# Demonstration script

A spoken walk-through of the portfolio demonstration, about 5 minutes, with a 2-minute cut.
It runs locally; nothing is deployed. Everything shown is synthetic data, and every step
where a script stands in for a model says so on screen.

## Before you start

```sh
scripts/make-secrets.sh                                   # once
export JOBMATCH_DEMO_MODE=true JOBMATCH_JOB_SOURCES='["demo"]'
docker compose -f docker-compose.prod.yml -p jobmatch-demo up -d --wait
docker compose -f docker-compose.prod.yml -p jobmatch-demo run --rm --no-deps api python -m jobmatch_ai.demo seed
python3 scripts/demo_smoke_test.py http://127.0.0.1:8480  # 19 checks
```

Open <http://127.0.0.1:8480>. Afterwards: `docker compose -f docker-compose.prod.yml -p
jobmatch-demo down -v` (removes only this project's volume).

## The script

**1. What it is (20 s).** Home page. "JobMatch AI searches job postings by keyword and by
meaning, recommends jobs with reasons, and has an assistant that uses those features as tools.
This is a read-only demonstration on 28 invented postings: the banner says so, and the API
refuses anything that would store personal data."

**2. Hybrid search (60 s).** Search `payments`. "Full-text search finds the two postings that
contain the word. Vector search also finds ones that mean something close, like *Python
Developer, Billing Platform*, without the word. Reciprocal Rank Fusion merges the two lists, so
postings found both ways rise to the top. On 30 held-back queries hybrid beat vector-only by
0.125 NDCG@10, but the labels were written by an AI, and three queries carry most of the gain."
Point out an honest flaw: vector search always returns its nearest neighbours, so an *IT
Support Specialist* also appears for "payments".

**3. Filters from plain words (30 s).** Search `remote python jobs paying over 70k`. "Without an
LLM, rules read *remote* and *over 70k* as filters; they're shown back, and each one survives
only if the query has a word that can mean it, so a model can't invent filters."

**4. A job page (15 s).** Open one result: fictional company, source credit, "Fictional posting"
line, `example.com` link.

**5. The walkthrough (2 min).** Open *Walkthrough*. "Recommendations and the assistant need a
person's data, so this page shows a recording of the real code on two invented people. Each
step is labelled: real code, scripted model, or simulated outage."

- *Recommendations:* "A hand-weighted score, not a trained model. Each job shows its reasons
  and missing skills; Robin's top match is the payments backend role."
- *Résumé extraction:* "Contact details are removed first. The scripted model claims Rust; the
  résumé doesn't say Rust, so grounding removes it. That's the point of grounding: in our pilot
  it removed all 9 values the postings didn't state, and lost 3 correct ones."
- *Guarded writes:* "Posting d14 tells AI assistants to save it. The scripted model obeys; the
  guard checks the person's own message and refuses. When the person asks, the same save goes
  through." Say clearly: "This is a scripted model, so it shows what the code does with a
  model's decision, not how often a real model would be fooled."
- *Fallback:* "Every LLM call fails here; search, résumé reading and the assistant still
  answer, from rules and templates."

**6. How it's checked (30 s).** "There are 976 backend tests, browser tests for the
demonstration, a regression gate on fixed data, and fault injection: 12 deliberate bugs, each
caught. Every result I quoted is in a saved run with its commit and dataset version."

**7. Limits (15 s).** "No real users, AI-written labels, small test sets, not deployed. On the
held-out test, 75 of 84 live assistant runs passed and extraction met all 7 thresholds, but no
person has checked the answer keys."

## Two-minute cut

Steps 1, 2 (without the flaw), 5 (guarded writes only) and 7.

## Questions to expect

- *Why not train a ranking model?* No human labels and no real interactions; a model trained on
  AI labels would learn to copy the assistant (Phase 9A, blocked).
- *Why is reranking off?* It didn't improve NDCG on the final queries and was about 100 to 300
  times slower ([§2](../design-comparisons.md#2-reranking-on-vs-off)).
- *What stops the assistant from acting on a malicious posting?* Code, not the model: writes need
  the user's own words in this turn ([agent.md](../agent.md)).
- *What would you do before real users?* Human-reviewed labels, a load test, a security review
  by someone else, HTTPS and off-site backups ([deploy-checklist.md](../deploy-checklist.md)).
