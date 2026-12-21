// Phase 6B in a real browser: feedback, admin access, sign-in limits, ended sessions, the
// security headers and the content security policy, and small screens.

import { expect, test, type Browser, type Page } from "@playwright/test";

import { PASSWORD, newEmail, register, saveProfileFromResume, screenshot } from "./helpers";

// Made up in tests/e2e_server.py; the admin role is set there, as the CLI would.
const ADMIN = { email: "admin@example.com", password: "e2e admin password" };

async function signIn(page: Page, email: string, password: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
}

/** Collects every content-security-policy violation the page reports. */
function watchPolicy(page: Page): string[] {
  const violations: string[] = [];
  page.on("console", (message) => {
    if (/Content Security Policy/i.test(message.text())) violations.push(message.text());
  });
  page.on("pageerror", (error) => violations.push(`page error: ${error.message}`));
  return violations;
}

test("feedback on a recommendation is stored apart from saving it", async ({ page }) => {
  await register(page);
  await saveProfileFromResume(page);
  await page.goto("/recommendations");
  const first = page.getByRole("article").first();
  await expect(first).toBeVisible();

  await first.getByRole("button", { name: "👍 Yes" }).click();
  await expect(first.getByText("Thanks, noted.")).toBeVisible();
  await expect(first.getByRole("button", { name: "👍 Yes" })).toHaveAttribute("aria-pressed", "true");
  await first.getByText("Add a reason (optional)").click();
  await first.getByLabel("Reason").selectOption("skills_match");
  await first.getByLabel("Comment").fill("Exactly the stack I use.");
  await first.getByRole("button", { name: "Save reason" }).click();
  await expect(first.getByText("Thanks, noted.")).toBeVisible();
  // A thumbs up is not a save: the job is still undecided.
  await expect(first.getByRole("button", { name: /^Save/ }).first()).toBeVisible();

  await page.reload();
  const again = page.getByRole("article").first();
  await expect(again.getByRole("button", { name: "👍 Yes" })).toHaveAttribute("aria-pressed", "true");
  await again.getByRole("button", { name: "👎 No" }).click();
  await expect(again.getByRole("button", { name: "👎 No" })).toHaveAttribute("aria-pressed", "true");
  await screenshot(page, "feedback");

  await page.goto("/saved");
  await expect(page.getByText("Nothing saved yet.")).toBeVisible();
});

test("feedback on an assistant answer survives a reload", async ({ page }) => {
  await register(page);
  await page.goto("/assistant");
  await page.getByLabel("Message").fill("find python jobs");
  await page.getByRole("button", { name: "Send" }).click();
  const reply = page.locator(".message.assistant").last();
  await expect(reply.getByText("Done. The details are below.")).toBeVisible({ timeout: 10_000 });

  await reply.getByRole("button", { name: "👎 No" }).click();
  await expect(reply.getByText("Thanks, noted.")).toBeVisible();

  await page.reload();
  await page.getByRole("button", { name: "find python jobs", exact: true }).click();
  const stored = page.locator(".message.assistant").last();
  await expect(stored.getByRole("button", { name: "👎 No" })).toHaveAttribute("aria-pressed", "true");
});

test("only an administrator sees the admin page", async ({ page }) => {
  await register(page);
  await expect(page.getByRole("link", { name: "Admin" })).toHaveCount(0);
  await page.goto("/admin");
  await expect(page.getByText("This page is for administrators only.")).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).click();

  await signIn(page, ADMIN.email, ADMIN.password);
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  await page.getByRole("link", { name: "Admin" }).click();
  await expect(page.getByRole("heading", { name: "Jobs", exact: true })).toBeVisible();
  await expect(page.getByRole("row").filter({ hasText: "Active jobs" }).first()).toContainText("5");
  await expect(page.getByRole("row").filter({ hasText: "Visitors without an account" }))
    .toContainText("not recorded");
  await screenshot(page, "admin");
});

async function freshBrowser(browser: Browser): Promise<Page> {
  return (await browser.newContext()).newPage();
}

test("guessing a password pauses sign-in, but not in the owner's own browser", async ({ page, browser }) => {
  const email = await register(page); // this browser now holds a device cookie
  await page.getByRole("button", { name: "Sign out" }).click();

  const attacker = await freshBrowser(browser);
  for (let i = 0; i < 5; i += 1) {
    await signIn(attacker, email, "wrong password guess");
    await expect(attacker.locator(".error")).toContainText("Incorrect email or password.");
  }
  await signIn(attacker, email, PASSWORD); // even the right password waits now
  await expect(attacker.locator(".error")).toContainText("Too many failed sign-ins");
  await expect(attacker.locator(".error")).toContainText("from a browser you have signed in with before");
  await attacker.context().close();

  await signIn(page, email, PASSWORD);
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
});

test("a session that ends while a page is open asks to sign in again", async ({ page, context }) => {
  await register(page);
  await page.goto("/assistant");
  await page.waitForLoadState("networkidle"); // the page's own first requests are done
  // As if it had expired: the browser still sends a session cookie, but it is no longer valid.
  await context.addCookies([
    { name: "jobmatch_session", value: "expired.or.revoked", url: page.url(), httpOnly: true, sameSite: "Strict" },
  ]);
  await page.getByLabel("Message").fill("hello");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("Your session has ended, so you were signed out.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Sign in" }).first()).toBeVisible();
});

test("pages and the API send security headers, and the policy blocks nothing of ours", async ({ page, request }) => {
  const violations = watchPolicy(page);
  const response = await page.goto("/search");
  const headers = response!.headers();
  const csp = headers["content-security-policy"];
  expect(csp).toMatch(/script-src 'self' 'nonce-[A-Za-z0-9+/=]+' 'strict-dynamic'/);
  expect(csp).not.toContain("unsafe-inline");
  expect(csp).not.toContain("unsafe-eval");
  expect(csp).toContain("frame-ancestors 'none'");
  expect(headers["x-frame-options"]).toBe("DENY");
  expect(headers["x-content-type-options"]).toBe("nosniff");
  expect(headers["cross-origin-opener-policy"]).toBe("same-origin");
  expect(headers["x-powered-by"]).toBeUndefined();

  // A new nonce for every page view.
  const second = (await page.goto("/search"))!.headers()["content-security-policy"];
  expect(second).not.toBe(csp);

  // The page works under the policy: scripts ran, search answered.
  await page.getByLabel("What are you looking for?").fill("python");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByRole("article").first()).toBeVisible();
  const email = await register(page, newEmail());
  expect(email).toContain("@");
  for (const path of ["/recommendations", "/assistant", "/profile", "/settings", "/memories", "/saved"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  }
  expect(violations).toEqual([]);

  const api = await request.get("/api/health");
  expect(api.headers()["content-security-policy"]).toBe("default-src 'none'; frame-ancestors 'none'");
  const tooLarge = await request.post("/api/auth/login", {
    data: "x".repeat(70_000),
    headers: { "content-type": "application/json" },
  });
  expect(tooLarge.status()).toBe(413);
  expect((await tooLarge.json()).code).toBe("too_large");
});

test("narrow screens: no sideways scrolling on the main pages", async ({ page }) => {
  await register(page);
  await saveProfileFromResume(page);
  await page.setViewportSize({ width: 375, height: 800 });
  for (const path of ["/search", "/recommendations", "/assistant", "/saved", "/settings"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, path).toBeLessThanOrEqual(1);
  }
  await page.getByRole("button", { name: "Menu" }).click();
  await expect(page.getByRole("link", { name: "Recommendations" })).toBeVisible();
});
