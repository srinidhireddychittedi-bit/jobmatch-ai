// Browser tests: the real web app (production build) against the real FastAPI app, with a
// fresh database of made-up jobs and scripted AI (tests/e2e_server.py). Uses the Chrome
// already installed on this machine, so no browser download is needed.
// Docs: https://playwright.dev/docs/test-webserver

import { defineConfig, devices } from "@playwright/test";

const API_PORT = 8123;
const WEB_PORT = 3123;
const web = `http://127.0.0.1:${WEB_PORT}`;

export default defineConfig({
  testDir: "./e2e",
  testIgnore: ["demo.spec.ts"], // playwright.demo.config.ts runs it against a demo backend
  fullyParallel: false,
  workers: 1, // one shared database
  retries: 0,
  timeout: 60_000,
  reporter: [["list"]],
  use: {
    baseURL: web,
    channel: "chrome",
    trace: "retain-on-failure",
  },
  projects: [{ name: "desktop", use: { ...devices["Desktop Chrome"], channel: "chrome" } }],
  webServer: [
    {
      command: "uv run python -m tests.e2e_server",
      cwd: "..",
      url: `http://127.0.0.1:${API_PORT}/health`,
      env: { E2E_API_PORT: String(API_PORT), E2E_WEB_PORT: String(WEB_PORT) },
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `npx next build && npx next start -p ${WEB_PORT} -H 127.0.0.1`,
      url: web,
      env: { API_URL: `http://127.0.0.1:${API_PORT}`, NEXT_DIST_DIR: ".next-e2e" },
      reuseExistingServer: false,
      timeout: 300_000,
    },
  ],
});
