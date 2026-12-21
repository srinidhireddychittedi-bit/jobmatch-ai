import assert from "node:assert/strict";
import { test } from "node:test";

import { NOT_STATED, label, safeNextPath, safeUrl, salary, splitList, workplace } from "./format.ts";

const pay = (min: number | null, max: number | null, currency: string | null = "EUR") => ({
  salary_min: min,
  salary_max: max,
  currency,
});

test("an unknown salary is 'not stated', never zero", () => {
  assert.equal(salary(pay(null, null)), NOT_STATED);
  assert.equal(salary(pay(0, 0)), "0 EUR a year");
});

test("salary ranges and open ends read naturally", () => {
  assert.equal(salary(pay(50000, 70000)), "50k–70k EUR a year");
  assert.equal(salary(pay(50000, null)), "from 50k EUR a year");
  assert.equal(salary(pay(null, 70000)), "up to 70k EUR a year");
  assert.equal(salary(pay(60000, 60000, null)), "60k a year");
});

test("an unknown workplace is not reported as on-site", () => {
  assert.equal(workplace(null), NOT_STATED);
  assert.equal(workplace("onsite"), "On-site");
  assert.equal(workplace("remote"), "Remote");
});

test("labels are readable and unknown stays unknown", () => {
  assert.equal(label("senior"), "Senior");
  assert.equal(label("full_time"), "Full time");
  assert.equal(label(null), NOT_STATED);
});

test("only http and https links are allowed", () => {
  assert.equal(safeUrl("https://example.com/job/1"), "https://example.com/job/1");
  assert.equal(safeUrl("javascript:alert(1)"), null);
  assert.equal(safeUrl("data:text/html,hi"), null);
  assert.equal(safeUrl("not a url"), null);
  assert.equal(safeUrl(null), null);
});

test("lists split on commas and lines, without blanks or repeats", () => {
  assert.deepEqual(splitList("Berlin, Lisbon\n\nBerlin ,"), ["Berlin", "Lisbon"]);
  assert.deepEqual(splitList("   "), []);
});

test("only paths on this site are followed after sign-in", () => {
  assert.equal(safeNextPath("/saved?tab=1#top"), "/saved?tab=1#top");
  for (const bad of [
    null,
    "",
    "https://evil.example/",
    "//evil.example/x",
    "/\\evil.example",
    "/\\/evil.example",
    "/ok\u0000",
    "javascript:alert(1)",
  ]) {
    assert.equal(safeNextPath(bad), "/recommendations", String(bad));
  }
});

test("job links must be plain web addresses without a user name", () => {
  assert.equal(safeUrl("https://jobs.example/1"), "https://jobs.example/1");
  assert.equal(safeUrl("javascript:alert(1)"), null);
  assert.equal(safeUrl("data:text/html,hi"), null);
  assert.equal(safeUrl("https://bank.example@evil.example/"), null);
});
