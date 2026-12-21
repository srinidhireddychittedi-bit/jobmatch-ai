import path from "node:path";

import { expect, type Page } from "@playwright/test";

export const PASSWORD = "correct horse battery";
export const GENERATED = path.join(import.meta.dirname, ".generated");
export const RESUME = path.join(GENERATED, "alex-example-resume.docx");

let count = 0;

/** A new made-up account for each test, so tests don't share data. */
export function newEmail(): string {
  count += 1;
  return `person-${Date.now()}-${count}@example.com`;
}

export async function register(page: Page, email = newEmail()): Promise<string> {
  await page.goto("/register");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/profile$/);
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  return email;
}

/** Reads the made-up résumé (rules only, no AI) and saves the reviewed draft. */
export async function saveProfileFromResume(page: Page): Promise<void> {
  await page.goto("/profile");
  await page.getByLabel(/Résumé file/).setInputFiles(RESUME);
  await page.getByRole("button", { name: "Read résumé" }).click();
  await expect(page.getByText("Review this draft before saving.")).toBeVisible();
  await page.getByLabel("Job titles you want").fill("Junior Python Developer");
  await page.getByRole("button", { name: "Save reviewed profile" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Profile saved." })).toBeVisible();
}

export async function screenshot(page: Page, name: string): Promise<void> {
  await page.screenshot({ path: path.join(GENERATED, "screenshots", `${name}.png`), fullPage: true });
}
