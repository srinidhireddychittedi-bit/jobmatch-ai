// The portfolio demonstration (docs/demo-mode.md). The web server reads the same variable as
// the API, JOBMATCH_DEMO_MODE, at request time. Hiding things here is a courtesy: the API refuses
// everything but search, job pages and the walkthrough on its own.

const TRUE = new Set(["1", "true", "yes", "on"]);

/** Server-side only: process.env isn't available in the browser. */
export function demoMode(): boolean {
  return TRUE.has((process.env.JOBMATCH_DEMO_MODE ?? "").trim().toLowerCase());
}

export const NOINDEX = "noindex, nofollow";
