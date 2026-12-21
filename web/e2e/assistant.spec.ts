// The assistant here is a script (tests/e2e_server.py), not a model: these tests check the
// page, the stream and the safeguards, not the quality of real answers.

import { expect, test, type Page } from "@playwright/test";

import { register, screenshot } from "./helpers";

test.beforeEach(({ page }) => {
  page.on("dialog", (dialog) => dialog.accept());
});

async function send(page: Page, text: string) {
  await page.getByLabel("Message").fill(text);
  await page.getByRole("button", { name: "Send" }).click();
}

const assistantMessages = (page: Page) => page.locator(".message.assistant");

test("steps stream before the answer, and jobs and changes are shown", async ({ page }) => {
  await register(page);
  await page.goto("/assistant");
  await send(page, "slow find python jobs");

  // The scripted model waits 3 s after the search: the step must already be on the page.
  const reply = assistantMessages(page).last();
  await expect(reply.getByText("Searched jobs: done")).toBeVisible({ timeout: 2_000 });
  await expect(reply.getByText("Thinking…")).toBeVisible();
  await expect(reply.getByText("Done. The details are below.")).toBeVisible({ timeout: 10_000 });
  await expect(reply.getByRole("article").first()).toBeVisible();

  await reply.getByText(/1 step/).click(); // expandable tool summary
  await expect(reply.getByText(/Searched jobs: done · \d+ ms/)).toBeVisible();
  await screenshot(page, "assistant");
});

test("a save stays confirmed when the AI provider fails afterwards", async ({ page }) => {
  await register(page);
  await page.goto("/assistant");
  await send(page, "save #2 and then fail");
  const reply = assistantMessages(page).last();
  await expect(reply.getByLabel("Changes made")).toContainText("Saved #2: Backend Engineer (Python)", {
    timeout: 15_000,
  });
  await expect(reply).toContainText("The AI service didn't answer");

  await page.goto("/saved");
  await expect(page.getByRole("article").filter({ hasText: "Backend Engineer (Python)" })).toBeVisible();

  // The history comes back from the server after a reload, with the confirmed change.
  await page.goto("/assistant");
  await page.getByRole("button", { name: "save #2 and then fail", exact: true }).click();
  await expect(assistantMessages(page).last().getByLabel("Changes made")).toContainText("Saved #2");
});

test("stopping a slow answer, then reloading, shows the finished answer once", async ({ page }) => {
  await register(page);
  await page.goto("/assistant");
  await send(page, "slow find python jobs");
  await expect(assistantMessages(page).last().getByText("Searched jobs: done")).toBeVisible();
  await page.getByRole("button", { name: "Stop" }).click();
  await expect(page.getByText(/Stopped waiting/)).toBeVisible();

  await page.waitForTimeout(4_000); // the turn finishes on the server meanwhile
  await page.getByRole("button", { name: "Reload conversation" }).click();
  await expect(assistantMessages(page)).toHaveCount(1);
  await expect(assistantMessages(page).last()).toContainText("Done. The details are below.");
});

test("remembered notes can be edited and deleted", async ({ page }) => {
  await register(page);
  await page.goto("/assistant");
  await send(page, "Remember that I prefer small teams");
  await expect(assistantMessages(page).last().getByLabel("Changes made")).toContainText(
    "I prefer small teams",
  );

  await page.goto("/memories");
  await expect(page.getByText("I prefer small teams", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: /^Edit memory/ }).click();
  await page.getByLabel("Memory").fill("I prefer teams of under twenty people");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("I prefer teams of under twenty people", { exact: true })).toBeVisible();
  await screenshot(page, "memories");

  await page.getByRole("button", { name: /^Delete memory/ }).click();
  await expect(page.getByText("No memories yet.")).toBeVisible();
});

test("conversations can be deleted", async ({ page }) => {
  await register(page);
  await page.goto("/assistant");
  await send(page, "hello");
  await expect(assistantMessages(page).last()).toContainText("I can search jobs");
  await page.getByRole("button", { name: "Delete conversation hello" }).click();
  await expect(page.getByRole("button", { name: "hello", exact: true })).toHaveCount(0);
});
