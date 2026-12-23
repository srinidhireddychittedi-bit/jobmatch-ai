// Browser tests of the portfolio demonstration (docs/demo-mode.md): the same web app and API as
// playwright.config.ts, both started with JOBMATCH_DEMO_MODE, on the synthetic dataset and
// without any account (tests/e2e_server.py with E2E_DEMO=1). Separate ports and build folder.

import { defineConfig, devices } from "@playwright/test";

const API_PORT = 8124;
const WEB_PORT = 3124;
const web = `http://127.0.0.1:${WEB_PORT}`;

export default defineConfig({
  testDir: "./e2e",
  testMatch: ["demo.spec.ts"],
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60_000,
  reporter: [["list"]],
  use: { baseURL: web, channel: "chrome", trace: "retain-on-failure" },
  projects: [{ name: "demo", use: { ...devices["Desktop Chrome"], channel: "chrome" } }],
  webServer: [
    {
      command: "uv run python -m tests.e2e_server",
      cwd: "..",
      url: `http://127.0.0.1:${API_PORT}/health`,
      env: { E2E_API_PORT: String(API_PORT), E2E_WEB_PORT: String(WEB_PORT), E2E_DEMO: "1" },
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `npx next build && npx next start -p ${WEB_PORT} -H 127.0.0.1`,
      url: web,
      env: {
        API_URL: `http://127.0.0.1:${API_PORT}`,
        NEXT_DIST_DIR: ".next-e2e-demo",
        JOBMATCH_DEMO_MODE: "true",
      },
      reuseExistingServer: false,
      timeout: 300_000,
    },
  ],
});
