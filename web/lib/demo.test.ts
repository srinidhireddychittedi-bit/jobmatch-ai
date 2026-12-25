import assert from "node:assert/strict";
import { test } from "node:test";

import { demoMode } from "./demo.ts";

test("demo mode follows JOBMATCH_DEMO_MODE as the API reads it", () => {
  const before = process.env.JOBMATCH_DEMO_MODE;
  try {
    for (const value of ["true", "1", "YES", " on "]) {
      process.env.JOBMATCH_DEMO_MODE = value;
      assert.equal(demoMode(), true, value);
    }
    for (const value of ["", "false", "0", "no", "demo"]) {
      process.env.JOBMATCH_DEMO_MODE = value;
      assert.equal(demoMode(), false, value);
    }
    delete process.env.JOBMATCH_DEMO_MODE;
    assert.equal(demoMode(), false);
  } finally {
    if (before === undefined) delete process.env.JOBMATCH_DEMO_MODE;
    else process.env.JOBMATCH_DEMO_MODE = before;
  }
});
