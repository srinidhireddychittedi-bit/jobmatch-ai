import { expect, test } from "@playwright/test";

import { PASSWORD, register, screenshot } from "./helpers";

test("a visitor can search and open a job without an account", async ({ page }) => {
  await page.goto("/search");
  await page.getByLabel("What are you looking for?").fill("python");
  await page.getByRole("button", { name: "Search", exact: true }).click();

  const card = page.getByRole("article").filter({ hasText: "Junior Python Developer" });
  await expect(card).toBeVisible();
  await expect(card).toContainText("45k–55k EUR a year");
  await expect(card).toContainText("Job listing from Example Board");
  await expect(card.getByRole("link", { name: /Original posting/ })).toHaveAttribute(
    "rel",
    "noopener noreferrer",
  );
  await expect(card.getByRole("button", { name: /Save/ })).toHaveCount(0); // signed out
  await screenshot(page, "search");

  await card.getByRole("link", { name: "Junior Python Developer", exact: true }).click();
  await expect(page).toHaveURL(/\/jobs\/\d+$/);
  await expect(page.getByRole("heading", { name: "Required skills" })).toBeVisible();
  await expect(page.getByText("python", { exact: true })).toBeVisible();
});

test("unknown facts are shown as not stated, never as a negative", async ({ page }) => {
  await page.goto("/search");
  await page.getByLabel("What are you looking for?").fill("browser games");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  const card = page.getByRole("article").filter({ hasText: "Frontend Developer" });
  await expect(card).toContainText("SalaryNot stated");
  await expect(card).toContainText("WorkplaceNot stated");
  await card.getByRole("link", { name: "Frontend Developer", exact: true }).click();
  await expect(page.getByText("Not read from this posting yet, so unknown.").first()).toBeVisible();
});

test("private pages ask a visitor to sign in", async ({ page }) => {
  for (const path of ["/saved", "/assistant", "/memories", "/settings", "/profile"]) {
    await page.goto(path);
    await expect(page.getByText("you need to sign in first")).toBeVisible();
  }
});

test("register, sign out, a wrong password, then sign in", async ({ page }) => {
  const email = await register(page);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);

  await page.goto("/saved");
  await expect(page.getByText("you need to sign in first")).toBeVisible();

  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("not the password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator(".error")).toHaveText("Incorrect email or password.");

  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/recommendations$/);
  const cookies = await page.context().cookies();
  const session = cookies.find((c) => c.name === "jobmatch_session");
  expect(session?.httpOnly).toBe(true);
  expect(session?.sameSite).toBe("Strict");
  expect(await page.evaluate(() => document.cookie)).not.toContain("jobmatch_session");
});

test("registering twice with one email gives a friendly error", async ({ page, browser }) => {
  const email = await register(page);
  const other = await browser.newPage();
  await other.goto("/register");
  await other.getByLabel("Email").fill(email);
  await other.getByLabel("Password").fill(PASSWORD);
  await other.getByRole("button", { name: "Create account" }).click();
  await expect(other.locator(".error")).toContainText("already exists");
  await other.close();
});

test("sign-in works with the keyboard alone", async ({ page }) => {
  const email = await register(page);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);

  for (let i = 0; i < 25; i++) {
    await page.keyboard.press("Tab");
    if (await page.evaluate(() => document.activeElement?.id === "email")) break;
  }
  await expect(page.getByLabel("Email")).toBeFocused();
  await page.keyboard.type(email);
  await page.keyboard.press("Tab");
  await expect(page.getByLabel("Password")).toBeFocused();
  await page.keyboard.type(PASSWORD);
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/recommendations$/);
});

test.describe("on a phone-sized screen", () => {
  test.use({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });

  test("the menu opens, navigates and nothing scrolls sideways", async ({ page }) => {
    await page.goto("/");
    const menu = page.getByRole("button", { name: "Menu" });
    await expect(menu).toBeVisible();
    await expect(page.getByRole("link", { name: "Search", exact: true })).toBeHidden();
    await menu.click();
    await expect(menu).toHaveAttribute("aria-expanded", "true");
    await page.getByRole("link", { name: "Search", exact: true }).click();
    await expect(page).toHaveURL(/\/search$/);
    await expect(page.getByRole("link", { name: "Search", exact: true })).toBeHidden();

    await page.getByLabel("What are you looking for?").fill("python");
    await page.getByRole("button", { name: "Search", exact: true }).click();
    await expect(page.getByRole("article").first()).toBeVisible();
    const width = await page.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
    expect(width[0]).toBeLessThanOrEqual(width[1]);
    await screenshot(page, "phone-search");
  });
});
