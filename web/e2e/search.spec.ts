// Filters typed in plain words and filters picked in the form (tests/e2e_server.py has the jobs).
// "Junior Python Developer" is hybrid and pays 45k–55k; "Backend Engineer (Python)" and
// "Crypto Trading Engineer" (senior) are remote and don't state a salary.

import { expect, test, type Page } from "@playwright/test";

const card = (page: Page, title: string) => page.getByRole("article").filter({ hasText: title });
const chips = (page: Page) => page.locator("ul.chips");
const box = (page: Page, name: string) => page.getByRole("checkbox", { name, exact: true });

/** Searches and returns the filters the page sent to the API. */
async function search(page: Page, query: string): Promise<Record<string, unknown>> {
  await page.getByLabel("What are you looking for?").fill(query);
  const sent = page.waitForRequest((r) => r.method() === "POST" && r.url().endsWith("/search"));
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByRole("heading", { name: /^\d+ jobs?$/ })).toBeVisible();
  return (await sent).postDataJSON().filters;
}

async function moreFilters(page: Page): Promise<void> {
  await page.getByText("More filters").click();
}

test.beforeEach(async ({ page }) => {
  await page.goto("/search");
});

test("remote and salary in plain words become filters", async ({ page }) => {
  expect(await search(page, "remote python jobs paying over 60k")).toEqual({});

  await expect(chips(page)).toContainText("Remote");
  await expect(chips(page)).toContainText("Pays at least 60,000 a year, or not stated");
  await expect(card(page, "Backend Engineer (Python)")).toBeVisible();
  await expect(card(page, "Crypto Trading Engineer")).toBeVisible();
  await expect(card(page, "Junior Python Developer")).toHaveCount(0); // hybrid, and pays 55k at most
});

test("filters picked in the form apply", async ({ page }) => {
  await moreFilters(page);
  await box(page, "Remote").check();
  await box(page, "Senior").check();

  const sent = await search(page, "python");

  expect(sent).toEqual({ remote_types: ["remote"], seniorities: ["senior"] });
  await expect(page.getByRole("heading", { name: "1 job", exact: true })).toBeVisible();
  await expect(card(page, "Crypto Trading Engineer")).toBeVisible();
  await expect(chips(page)).toContainText("Remote");
  await expect(chips(page)).toContainText("Senior");
});

test("a filter picked in the form beats the same filter in the words", async ({ page }) => {
  await moreFilters(page);
  await box(page, "Hybrid").check();
  await page.getByLabel("Minimum yearly salary").fill("50000");

  await search(page, "remote python jobs paying over 60k");

  await expect(card(page, "Junior Python Developer")).toBeVisible();
  await expect(card(page, "Backend Engineer (Python)")).toHaveCount(0);
  await expect(chips(page)).toContainText("Hybrid");
  await expect(chips(page)).not.toContainText("Remote");
  await expect(chips(page)).toContainText("Pays at least 50,000 a year, or not stated");
});

test("a cleared filter overrides the words until the filters are reset", async ({ page }) => {
  await moreFilters(page);
  await box(page, "Remote").check();
  await box(page, "Remote").uncheck();
  await page.getByLabel("Minimum yearly salary").fill("1000");
  await page.getByLabel("Minimum yearly salary").fill("");

  const sent = await search(page, "remote python jobs paying over 60k");

  expect(sent).toEqual({ remote_types: [], salary_floor: null });
  await expect(card(page, "Junior Python Developer")).toBeVisible();
  await expect(chips(page)).toHaveCount(0);

  await page.getByRole("button", { name: "Reset filters" }).click();
  await expect(page.getByRole("button", { name: "Reset filters" })).toHaveCount(0);
  await expect(box(page, "Keep jobs that don't state a salary (most don't)")).toBeChecked();

  expect(await search(page, "remote python jobs paying over 60k")).toEqual({});
  await expect(chips(page)).toContainText("Remote");
  await expect(chips(page)).toContainText("Pays at least 60,000 a year, or not stated");
  await expect(card(page, "Junior Python Developer")).toHaveCount(0);
});

test("a search without filters sends none and shows none", async ({ page }) => {
  expect(await search(page, "python")).toEqual({});

  await expect(chips(page)).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Reset filters" })).toHaveCount(0);
  await expect(card(page, "Junior Python Developer")).toBeVisible();
  await expect(card(page, "Backend Engineer (Python)")).toBeVisible();
  await expect(card(page, "Crypto Trading Engineer")).toBeVisible();
});

test("jobs that don't state a salary stay in unless the box is unticked", async ({ page }) => {
  await search(page, "python jobs paying over 50k");
  await expect(chips(page)).toContainText("Pays at least 50,000 a year, or not stated");
  await expect(card(page, "Junior Python Developer")).toBeVisible();
  await expect(card(page, "Backend Engineer (Python)")).toBeVisible(); // no salary stated

  await moreFilters(page);
  await box(page, "Keep jobs that don't state a salary (most don't)").uncheck();
  const sent = await search(page, "python jobs paying over 50k");

  expect(sent).toEqual({ include_unknown_salary: false });
  await expect(chips(page)).toContainText("Pays at least 50,000 a year");
  await expect(chips(page)).not.toContainText("or not stated");
  await expect(card(page, "Junior Python Developer")).toBeVisible();
  await expect(card(page, "Backend Engineer (Python)")).toHaveCount(0);
  await expect(card(page, "Crypto Trading Engineer")).toHaveCount(0);
});
