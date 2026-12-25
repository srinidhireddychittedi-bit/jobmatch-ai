# Screenshots

Captured on 2026-12-25 from the local demonstration, set up from a fresh clone of commit
`5b6159a` by following [demo-script.md](demo-script.md). Dataset `demo-v1:e3af76a3457d` (28
invented postings). The walkthrough pages show the recording made on 2026-12-23 (commit
`c76b38f-dirty`, scripted model `scripted-demo`, no AI provider contacted). Chrome driven by
Playwright, 1080 × 800 window at 2× scale, light theme, no browser frame.

Every image was checked to contain only synthetic data: company names ending in "(demo)",
fictional people, `example.com` links, no real email or posting.

| # | Image | Page | What it shows |
|---|---|---|---|
| 1 | [01-home.png](screenshots/01-home.png) | `/` | demonstration banner; what can and can't be tried here |
| 2 | [02-search-hybrid.png](screenshots/02-search-hybrid.png) | `/search`, query `payments` | keyword matches first, then postings found by meaning; source credit and "synthetic" line on each card |
| 3 | [03-search-filters.png](screenshots/03-search-filters.png) | `/search`, query `remote python jobs paying over 70k` | the filters read from the words shown above the results (remote; at least 70,000 a year, or not stated); every result remote |
| 4 | [04-job-page.png](screenshots/04-job-page.png) | a job page | fictional company, required and nice-to-have skills, "synthetic" line |
| 5 | [05-walkthrough-overview.png](screenshots/05-walkthrough-overview.png) | `/demo`, top | recording facts (date, commit, dataset, models) and step 1, hybrid search |
| 6 | [06-recommendations.png](screenshots/06-recommendations.png) | `/demo`, step 3 | ranked jobs with score, reason and missing skills; "Real code, no model" |
| 7 | [07-skill-gaps.png](screenshots/07-skill-gaps.png) | `/demo`, step 4 | skills the saved jobs ask for that the profile lacks |
| 8 | [08-resume-grounding.png](screenshots/08-resume-grounding.png) | `/demo`, step 5 | redaction counts; Rust, suggested by the scripted model, removed by grounding |
| 9 | [09-assistant-tools.png](screenshots/09-assistant-tools.png) | `/demo`, step 6 | a tool call and the job numbers the answer cites |
| 10 | [10-assistant-memory.png](screenshots/10-assistant-memory.png) | `/demo`, step 7 | a memory saved in the person's words and used in the next conversation |
| 11 | [11-guarded-writes.png](screenshots/11-guarded-writes.png) | `/demo`, step 8 | the injected save blocked, the requested save allowed |
| 12 | [12-fallback.png](screenshots/12-fallback.png) | `/demo`, step 9 | "Simulated outage": search, assistant and résumé reading fall back to rules |
| 13 | [13-register-refused.png](screenshots/13-register-refused.png) | `/register` | the demonstration notice instead of the form |

Image 3 was retaken on 2026-12-25 after the search-page fix, from a fresh clone of `5b6159a` with
only the fix's files copied in (before it was committed), the same way. The page sent no filters
of its own and the API answered with the two read from the words; all six results are remote and
state a top salary of at least 70,000. Until the fix the page sent its empty filter fields, which
overrode those filters, so the first version of image 3 came from the recorded walkthrough. The
first result, posting d14, contains an instruction addressed to AI assistants: it is planted on
purpose and comes back in image 11.

The API's own answer to a refused request, from the same run:

```text
$ curl -si -X POST http://127.0.0.1:8480/api/auth/register -H 'content-type: application/json' \
    -H 'origin: http://127.0.0.1:8480' -d '{"email":"someone@example.com","password":"…"}'
HTTP/1.1 403 Forbidden
Content-Type: application/json
X-Robots-Tag: noindex, nofollow
{"detail":"This is a portfolio demonstration with made-up jobs: accounts, résumé upload and the assistant are switched off.","code":"demo_mode"}
```

The component diagram is in [architecture.md](architecture.md); GitHub draws it from its Mermaid
source, so there is no image of it here.

Not captured, on purpose: the profile review, the live assistant and the admin page. They need an
account, and the demonstration has none; the walkthrough shows what they do on fictional
people. The browser tests save their own screenshots to `web/e2e/.generated/` (ignored by Git);
those are test evidence, not portfolio images. Never capture the development database with real
postings, `.env`, `deploy/secrets/` or the Phase 7C evaluation folders.
