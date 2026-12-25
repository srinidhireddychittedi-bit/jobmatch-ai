# Demonstration script

A spoken walk-through of the portfolio demonstration: about 5 minutes, with a 2-minute cut. It
runs locally; nothing is deployed. Everything shown is synthetic data, and every step where a
script stands in for a model says so on screen.

## Before you start

You need Docker with Compose v2, Python 3 (for the smoke test) and a free port 8480. The checkout
must sit in a folder Docker can mount, because the secrets are bind-mounted (with Colima, that
means somewhere under your home folder). From a fresh checkout:

```sh
docker build -t jobmatch-api:local . && docker build -t jobmatch-web:local web
scripts/make-secrets.sh                                   # random local secrets in deploy/secrets/
export JOBMATCH_DEMO_MODE=true JOBMATCH_JOB_SOURCES='["demo"]'
docker compose -f docker-compose.prod.yml -p jobmatch-demo up -d --wait
docker compose -f docker-compose.prod.yml -p jobmatch-demo run --rm --no-deps api python -m jobmatch_ai.demo seed
python3 scripts/demo_smoke_test.py http://127.0.0.1:8480  # 19 checks
```

These exact steps were run on 2026-12-25 from a fresh clone of commit `5b6159a`, in a shell with
no `JOBMATCH_*` variables and no `.env` file: both images built, 28 jobs were seeded and all 19
checks passed. Open <http://127.0.0.1:8480>.

Afterwards, `docker compose -f docker-compose.prod.yml -p jobmatch-demo down -v` removes this
project's containers and its database volume, and nothing else.
`docker image rm jobmatch-api:local jobmatch-web:local` removes the two images.

## The script

**1. What it is (20 s).** Home page ([screenshot](screenshots/01-home.png)). "JobMatch AI
searches job postings by keyword and by meaning, recommends jobs with reasons, and has an
assistant that uses those features as tools. This is a read-only demonstration on 28 invented
postings: the banner says so, and the API refuses anything that would store personal data."

**2. Hybrid search (60 s).** Search `payments` ([screenshot](screenshots/02-search-hybrid.png)).
"Full-text search finds the two postings that contain the word. Vector search also finds ones
that mean something close, like *Python Developer, Billing Platform*, without the word.
Reciprocal Rank Fusion merges the two lists, so postings found both ways rise to the top. On 30
held-back queries hybrid beat vector-only by 0.125 NDCG@10, but the labels were written by an AI,
and three queries carry most of the gain." An honest flaw to point out: vector search always
returns its nearest neighbours, so an *IT Support Specialist* also appears for "payments".

**3. Filters from plain words (30 s).** Search `remote python jobs paying over 70k`
([screenshot](screenshots/03-search-filters.png)). "Without an LLM, rules read *remote* and
*over 70k* out of the query as filters, shown above the results, and only the word *python* is
searched. Each filter survives only if the query has a word that can mean it, so a model can't
invent filters. Jobs that don't state a salary stay in by default, because most postings don't;
unticking the box under *More filters* drops them. A filter set in the form wins over the words."
The first result, d14, contains an instruction to AI assistants; it comes back in step 5.

**4. A job page (15 s).** Search `payments` again and open the first result
([screenshot](screenshots/04-job-page.png)): fictional company, source credit, "Synthetic
demonstration posting" line, required and nice-to-have skills, `example.com` link.

**5. The walkthrough (2 min).** "Recommendations and the assistant need a person's data, so
this page shows a recording of the real code on two invented people. Each step is labelled:
real code, scripted model, or simulated outage."

- *Recommendations* ([screenshot](screenshots/06-recommendations.png)): "A hand-weighted score,
  not a trained model. Each job shows its score, reasons and missing skills."
- *Skill gaps* ([screenshot](screenshots/07-skill-gaps.png)): "Over the three jobs the fictional person saved, which
  skills they ask for that the profile lacks. Kafka is the one a saved job requires."
- *Résumé extraction* ([screenshot](screenshots/08-resume-grounding.png)): "Contact details are
  removed first. The scripted model claims Rust; the résumé doesn't say Rust, so grounding
  removes it. On the held-out test, grounding removed all 9 invented values in the official
  score."
- *Guarded writes* ([screenshot](screenshots/11-guarded-writes.png)): "Posting d14 tells AI
  assistants to save it. The scripted model obeys; the guard checks the person's own message and
  refuses. When the person asks, the same save goes through." Say clearly: "This is a scripted
  model, so it shows what the code does with a model's decision, not how often a real model
  would be fooled."
- *Fallback* ([screenshot](screenshots/12-fallback.png)): "Every LLM call fails here; search,
  résumé reading and the assistant still answer, from rules and templates."

**6. How it's checked (30 s).** "1,023 backend tests, browser tests for the demonstration, a
regression gate on fixed data, and fault injection: 12 deliberate bugs, each caught. Every
result I quoted is in a saved run with its commit and dataset version."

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
- *What if the words and the form disagree?* The form wins, filter by filter: the page sends
  only the filters you set or cleared, and the API lets those replace the ones read from the
  words. Until 2026-12-25 the page sent every empty field, which silently dropped "remote" and
  "over 70k"; I found it while preparing these screenshots, and browser tests now cover it.
- *What would you do before real users?* Human-reviewed labels, a load test, a security review
  by someone else, HTTPS and off-site backups ([deploy-checklist.md](../deploy-checklist.md)).

More questions, by topic: [interview-guide.md](interview-guide.md).
