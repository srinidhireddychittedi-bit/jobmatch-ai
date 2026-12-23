# Screenshots to capture

From the local demonstration (setup in [demo-script.md](demo-script.md)), browser window about
1280 × 800, light theme. Save them under `docs/portfolio/screenshots/` with the names below.
Before saving any screenshot, check that it shows only synthetic data: company names ending in
"(demo)", fictional people (Robin Example, Sam Example), no real email, no browser bookmarks or
other tabs.

| # | File | Page and state | What it should show |
|---|---|---|---|
| 1 | `01-home.png` | `/` | demonstration banner, the introduction, navigation without sign-in |
| 2 | `02-search-hybrid.png` | `/search`, query `payments` | results found by keyword and by meaning, source credit on each card |
| 3 | `03-search-filters.png` | `/search`, query `remote python jobs paying over 70k` | the filters read from the query, shown back above the results |
| 4 | `04-job-page.png` | a job page from the results | fictional company, "Fictional posting" line, source credit, `example.com` link |
| 5 | `05-walkthrough-overview.png` | `/demo`, top | recording facts (date, commit, dataset, models) and the three step labels |
| 6 | `06-walkthrough-recommendations.png` | `/demo`, steps 3–4 | scores with reasons, missing skills |
| 7 | `07-walkthrough-resume.png` | `/demo`, step 5 | redaction counts, Rust removed by grounding, the "scripted model" badge |
| 8 | `08-walkthrough-guard.png` | `/demo`, step 8 | injected save blocked, requested save allowed |
| 9 | `09-walkthrough-fallback.png` | `/demo`, step 9 | "Simulated outage" badge and the rule-based answers |
| 10 | `10-register-refused.png` | `/register` | the demonstration notice instead of the form |
| 11 | `11-api-refusal.png` | terminal: `curl -i -X POST http://127.0.0.1:8480/api/auth/register` | `403`, `"code":"demo_mode"`, `X-Robots-Tag: noindex, nofollow` |
| 12 | `12-architecture.png` | [architecture.md](architecture.md) rendered on GitHub | the component diagram |

Optional, from the development setup with your own test account (not the demonstration, and only
with invented data): the profile review screen, the assistant's confirmation of a save, the
admin statistics page.

The browser tests already save screenshots of some of these pages to `web/e2e/.generated/`
(ignored by Git); those are test evidence, not portfolio images.

Not to capture: anything from the development database with real postings next to a personal
account, `.env` or `deploy/secrets/`, the Phase 7C evaluation folders.
