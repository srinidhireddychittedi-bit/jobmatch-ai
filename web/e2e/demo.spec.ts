// The portfolio demonstration, as a visitor sees it (playwright.demo.config.ts).

import { expect, test } from "@playwright/test";

import { screenshot } from "./helpers";

test("the demonstration says what it is and offers no account", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("note")).toContainText("Portfolio demonstration.");
  await expect(page.getByRole("note")).toContainText("nothing you type is stored");
  const nav = page.getByRole("navigation", { name: "Main" });
  await expect(nav.getByRole("link", { name: "Walkthrough" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Sign in" })).toHaveCount(0);
  await expect(nav.getByRole("link", { name: "Create account" })).toHaveCount(0);
  await screenshot(page, "demo-home");
});

test("a visitor searches the synthetic jobs; other sources stay hidden", async ({ page }) => {
  await page.goto("/search");
  await page.getByLabel("What are you looking for?").fill("payments");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  const card = page.getByRole("article").filter({ hasText: "Backend Engineer (Python, Payments)" });
  await expect(card).toContainText("Kestrel Pay (demo)");
  await expect(card).toContainText("Synthetic demonstration posting, not a real job");
  await expect(page.getByText("Hidden Payments Engineer")).toHaveCount(0);
  // Search results carry no status; an active job is never marked as expired.
  await expect(card).not.toContainText("This posting has");
  await screenshot(page, "demo-search");

  await card.getByRole("link", { name: "Backend Engineer (Python, Payments)", exact: true }).click();
  await expect(page).toHaveURL(/\/jobs\/\d+$/);
  await expect(page.getByText(/Fictional posting for the JobMatch AI demonstration/)).toBeVisible();
  await expect(page.getByRole("heading", { name: "Required skills" })).toBeVisible();
});

test("account pages explain they are off, and the API refuses them itself", async ({ page }) => {
  for (const path of ["/register", "/login", "/profile", "/assistant", "/memories"]) {
    await page.goto(path);
    await expect(page.getByText(/isn't available in this portfolio demonstration/)).toBeVisible();
  }
  const register = await page.request.post("/api/auth/register", {
    data: { email: "visitor@example.com", password: "long enough password" },
  });
  expect(register.status()).toBe(403);
  expect((await register.json()).code).toBe("demo_mode");
  const resume = await page.request.post("/api/me/resume", {
    multipart: { file: { name: "cv.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF") } },
  });
  expect(resume.status()).toBe(403);
});

test("the recorded walkthrough labels every scripted step", async ({ page }) => {
  await page.goto("/demo");
  await expect(page.getByRole("heading", { name: "Recorded walkthrough" })).toBeVisible();
  const steps = page.locator("ol.walkthrough > li");
  await expect(steps).toHaveCount(9);
  await expect(page.getByText("Scripted model, not live").first()).toBeVisible();
  await expect(page.getByText("Simulated outage")).toBeVisible();
  await expect(steps.filter({ hasText: "Guarded write operations" })).toContainText("blocked");
  await screenshot(page, "demo-walkthrough");
});

test("search engines are asked not to index anything", async ({ page }) => {
  const pageResponse = await page.goto("/search");
  expect(pageResponse?.headers()["x-robots-tag"]).toBe("noindex, nofollow");
  const api = await page.request.get("/api/health");
  expect(api.headers()["x-robots-tag"]).toBe("noindex, nofollow");
  const robots = await page.request.get("/robots.txt");
  expect(await robots.text()).toMatch(/Disallow: \/\s*$/m);
});
