## What this merges

The `phase-7d-ci` branch into `main` (1d916ba, the Phase 7C close-out):

- **7D** (a77833a): regression gate on fixed fixtures, CI workflow, targeted fault tests, design comparisons.
- **8A** (c52d79b): production images and Compose file, scheduled worker, metrics, data export and deletion, retention, backup and restore rehearsal.
- **8B preparation** (c76b38f, c522773): deployment plan, read-only demonstration mode on synthetic data, pip-audit / npm audit / Trivy workflow, Dependabot. Nothing is deployed.
- **Merge of main** (404142f): brings in the Phase 7C results.
- **Fixes after 7C** (f7bc773..5b6159a): the eight items in `docs/fix-plan-7c.md`, closed raw 7C checkpoints, and two test-isolation fixes (one test was reaching the real job boards; one failed 2 % of the time).
- **Search-page fix**: the web search page sent its empty filter fields with every search, and they overrode the filters read from the typed words. It now sends only the filters a person sets or clears, with a *Reset filters* button. See below.
- **9B documentation**: README and roadmap corrections, a dated coverage measurement of the development database (`evals/results/coverage_20261225_104633_5b6159a`), the architecture diagram re-drawn, 13 screenshots of the local demonstration, a demonstration script checked from a fresh checkout, an interview guide, and this description.

## What it does not change

The frozen 7C protocol, scenarios, held-out data and saved results are byte-identical. The official results stay as published: extraction meets 7 of 7 thresholds on 33 scored postings, and the agent passed 75 of 84 runs. The post-hoc 81 of 84 stays labelled as post-hoc. No live model run was repeated after the fixes, so there is no new live score; F15 is fixed in code and covered by scripted tests only. All evaluation labels remain AI-written and unreviewed by a person.

## Checks run locally (2026-12-25)

- 1,023 backend tests, run with all outbound network refused.
- Web: lint, typecheck, 20 unit tests, production build; 30 browser tests and 5 demonstration browser tests.
- Regression gate: 11 of 11 thresholds met. `phase7c_final verify` rebuilds both saved 7C analyses identically.
- Containers: production smoke test, restore rehearsal, and the demonstration built from a fresh clone by following `docs/portfolio/demo-script.md` (19 of 19 checks; repeated with the search-page fix applied).
- Documentation: every Markdown link and anchor resolves; all four Mermaid diagrams render.

## Hosted results (2026-12-25)

First GitHub Actions runs, on `63709bb` (push) and on the pull-request merge commit:

- **CI** (runs 51785940667 and 51786018431): all four jobs passed. Backend: 1,023 tests, lint, types, migrations, registry and frozen-protocol checks, regression gate 11 of 11. Frontend: lint, typecheck, 20 unit tests, build. Browser: 30 tests and 5 demonstration tests. Containers: smoke test 15 of 15, non-root and read-only checks, demonstration 19 of 19, restore rehearsal. The same counts as the local run.
- **Security** (runs 51785940612 and 51786018414): npm audit and both Trivy scans passed; pip-audit failed on the Pillow advisory only, as expected below.

## Expected failure

The **Security** workflow fails (confirmed by the hosted runs above): pip-audit reports Pillow 13.0.0 (CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9), a dependency of fastembed. As of 2026-12-25 PyPI has no fixed release. This is deliberate: nothing is suppressed. Evidence and policy are in `docs/security.md`, "Dependency and container scanning".

## Search-page fix

The API lets every filter it is sent replace the one read from the typed words. Since Phase 6A (73c0c06) the search page sent all of its filter fields, empty ones included, so "remote … over 70k" in the browser searched without those filters. No browser test typed such a query. The page now sends only the filters a person sets or clears; a cleared filter stays cleared until *Reset filters*. Six browser tests (five fail against the old page; the sixth checks that a filter set in the form still wins, which already worked), five web unit tests and four backend tests cover it. The API, the benchmarks and the recorded walkthrough were not affected, and no Python source changed. The search screenshot was retaken from the corrected page.

## Merging

Use a merge commit, not squash or rebase. Documentation and result file names cite commits on this branch (for example 404142f and c522773), and those must stay reachable from `main`.
