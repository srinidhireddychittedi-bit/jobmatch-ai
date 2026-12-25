import path from "node:path";

import { expect, test } from "@playwright/test";

import {
  GENERATED,
  PASSWORD,
  register,
  RESUME,
  saveProfileFromResume,
  screenshot,
} from "./helpers";

test.beforeEach(({ page }) => {
  page.on("dialog", (dialog) => dialog.accept()); // "Delete …?" confirmations
});

test("résumé upload: wrong type refused, draft reviewed, saved, edited and deleted", async ({
  page,
}) => {
  await register(page);
  await page.getByLabel(/Résumé file/).setInputFiles(path.join(GENERATED, "notes.txt"));
  await page.getByRole("button", { name: "Read résumé" }).click();
  await expect(page.locator(".error")).toHaveText("Please choose a PDF or DOCX file.");

  await expect(page.getByLabel(/Send the résumé text to the AI provider/)).not.toBeChecked();
  await page.getByLabel(/Résumé file/).setInputFiles(RESUME);
  await page.getByRole("button", { name: "Read résumé" }).click();
  await expect(page.getByText("Simple rules read your résumé")).toBeVisible();
  await expect(page.getByLabel("Skill 1", { exact: true })).not.toHaveValue("");
  const skills = await page.locator(".skill-row input[aria-label^='Skill ']").evaluateAll(
    (inputs) => inputs.map((input) => (input as HTMLInputElement).value),
  );
  expect(skills).toContain("python");
  await screenshot(page, "profile-draft");

  await page.getByLabel("Job titles you want").fill("Junior Python Developer");
  await page.getByRole("button", { name: "Add a skill" }).click();
  await page.getByLabel(`Skill ${skills.length + 1}`, { exact: true }).fill("pandas");
  await page.getByRole("button", { name: "Save reviewed profile" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Profile saved." })).toBeVisible();

  await page.reload();
  await expect(page.getByText("Junior Python Developer")).toBeVisible();
  await expect(page.getByRole("listitem").filter({ hasText: /^pandas/ })).toBeVisible();

  await page.getByRole("button", { name: "Edit profile" }).click();
  await page.getByLabel("Seniority").selectOption("junior");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByText("Junior", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Delete profile" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Profile deleted." })).toBeVisible();
  await page.reload();
  await expect(page.getByText("You don't have a profile yet.")).toBeVisible();
});

test("recommendations: save, undo and dismiss are stored", async ({ page }) => {
  await register(page);
  await page.goto("/recommendations");
  await expect(page.getByText("you haven't saved one yet")).toBeVisible();

  await saveProfileFromResume(page);
  await page.goto("/recommendations");
  await expect(page.getByText("it is not a chance of being hired")).toBeVisible();
  const cards = page.getByRole("article");
  await expect(cards.first()).toBeVisible();
  await expect(cards.first()).toContainText("(rule-based, 0 to 1)");
  await screenshot(page, "recommendations");

  const first = cards.first();
  const firstTitle = (await first.getByRole("heading", { level: 3 }).textContent()) ?? "";
  await first.getByRole("button", { name: /^Save/ }).click();
  await expect(first.getByText("Saved", { exact: true })).toBeVisible();
  await first.getByRole("button", { name: /^Undo/ }).click();
  await expect(first.getByRole("button", { name: /^Save/ })).toBeVisible();
  await first.getByRole("button", { name: /^Save/ }).click();
  await expect(first.getByText("Saved", { exact: true })).toBeVisible();

  const second = cards.nth(1);
  const secondTitle = (await second.getByRole("heading", { level: 3 }).textContent()) ?? "";
  await second.getByRole("button", { name: /^Not for me/ }).click();
  await expect(second.getByText("Dismissed", { exact: true })).toBeVisible();

  await page.goto("/saved");
  const saved = page.getByRole("article");
  await expect(saved).toHaveCount(1);
  await expect(saved.first()).toContainText(firstTitle);
  const history = page.getByRole("table");
  await expect(history.getByRole("row").filter({ hasText: "Dismissed" })).toContainText(secondTitle);
  // Undo forgot the first save entirely, so only the second one is in the history.
  await expect(history.getByRole("row").filter({ hasText: "Saved" })).toHaveCount(1);

  await page.goto("/recommendations");
  await expect(page.getByRole("article").first()).toBeVisible();
  await expect(page.getByRole("heading", { name: secondTitle, exact: true })).toHaveCount(0);
});

test("excluded words in settings remove jobs from search", async ({ page }) => {
  await register(page);
  await page.goto("/search");
  await page.getByLabel("What are you looking for?").fill("python");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByRole("article").filter({ hasText: "Crypto Trading Engineer" })).toBeVisible();

  await page.goto("/settings");
  await page.getByLabel("Never show jobs that mention").fill("crypto");
  await page.getByRole("button", { name: "Save preferences" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Preferences saved." })).toBeVisible();
  await expect(page.getByText("This is inferred, not something you stated")).toBeVisible();
  await screenshot(page, "settings");

  await page.goto("/search");
  await page.getByLabel("What are you looking for?").fill("python");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByRole("article").first()).toBeVisible();
  await expect(page.getByRole("article").filter({ hasText: "Crypto Trading Engineer" })).toHaveCount(0);
  await expect(page.getByText("Without: crypto")).toBeVisible();
});

test("a salary without a valid currency is refused with a readable message", async ({ page }) => {
  await register(page);
  await page.goto("/settings");
  await page.getByLabel("Minimum yearly salary").fill("50000");
  await page.getByLabel("Currency").fill("E1");
  await page.getByRole("button", { name: "Save preferences" }).click();
  await expect(page.locator(".error")).toContainText("salary_currency");
});

test("a user can download their data and delete their account", async ({ page, request }) => {
  const email = await register(page);

  await page.goto("/settings");
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download my data" }).click();
  expect((await download).suggestedFilename()).toBe("jobmatch-export.json");

  const button = page.getByRole("button", { name: "Delete my account" });
  await page.getByLabel("Your password").fill(PASSWORD);
  await expect(button).toBeDisabled(); // DELETE not typed yet
  await page.getByLabel("Type DELETE to confirm").fill("DELETE");
  await button.click();
  await expect(page).toHaveURL(/\/$/);

  expect((await page.request.get("/api/auth/me")).status()).toBe(401);
  const login = await request.post("/api/auth/login", { data: { email, password: PASSWORD } });
  expect(login.status()).toBe(401);
});
