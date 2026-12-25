import assert from "node:assert/strict";
import { test } from "node:test";

import { chosenFilters, UNTOUCHED } from "./filters.ts";

test("untouched filters are not sent, so the ones read from the words apply", () => {
  assert.deepEqual(chosenFilters(UNTOUCHED), {});
});

test("only the touched filters are sent", () => {
  const form = { ...UNTOUCHED, remoteTypes: ["onsite"], salaryFloor: "50000" };
  assert.deepEqual(chosenFilters(form), { remote_types: ["onsite"], salary_floor: 50000 });
});

test("a filter cleared on purpose is sent empty, to override the one read", () => {
  const form = {
    ...UNTOUCHED,
    locations: " ",
    remoteTypes: [],
    salaryFloor: "",
    postedWithinDays: "",
  };
  assert.deepEqual(chosenFilters(form), {
    locations: [],
    remote_types: [],
    salary_floor: null,
    posted_within_days: null,
  });
});

test("keeping or dropping jobs without a salary is sent only once chosen", () => {
  assert.deepEqual(chosenFilters({ ...UNTOUCHED, includeUnknownSalary: false }), {
    include_unknown_salary: false,
  });
  assert.deepEqual(chosenFilters({ ...UNTOUCHED, includeUnknownSalary: true }), {
    include_unknown_salary: true,
  });
});

test("locations are split and numbers read", () => {
  const form = { ...UNTOUCHED, locations: "Berlin, Lisbon,Berlin", postedWithinDays: "7" };
  assert.deepEqual(chosenFilters(form), { locations: ["Berlin", "Lisbon"], posted_within_days: 7 });
});
