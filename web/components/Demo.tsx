"use client";

// What the pages need to know about the portfolio demonstration, decided on the server
// (app/layout.tsx reads JOBMATCH_DEMO_MODE) and handed down.

import Link from "next/link";
import { createContext, useContext } from "react";

const DemoContext = createContext(false);

export function DemoProvider({ demo, children }: { demo: boolean; children: React.ReactNode }) {
  return <DemoContext.Provider value={demo}>{children}</DemoContext.Provider>;
}

export function useDemo(): boolean {
  return useContext(DemoContext);
}

export function DemoBanner() {
  if (!useDemo()) return null;
  return (
    <div className="demo-banner" role="note">
      <strong>Portfolio demonstration.</strong> Every job here is made up. Accounts, résumé upload
      and the AI assistant are switched off, and nothing you type is stored.{" "}
      <Link href="/demo">See the recorded walkthrough</Link> for the features you can&apos;t try
      here.
    </div>
  );
}

export function DemoNotice({ what }: { what: string }) {
  return (
    <div className="empty">
      <p>
        {what} isn&apos;t available in this portfolio demonstration, which collects no personal
        data.
      </p>
      <p>
        <Link className="button" href="/search">
          Search the demonstration jobs
        </Link>{" "}
        or <Link href="/demo">see the recorded walkthrough</Link>.
      </p>
    </div>
  );
}
