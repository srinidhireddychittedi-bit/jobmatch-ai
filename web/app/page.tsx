"use client";

import Link from "next/link";

import { useAuth } from "@/components/AuthProvider";
import { useDemo } from "@/components/Demo";

export default function Home() {
  const { user } = useAuth();
  const demo = useDemo();
  if (demo) return <DemoHome />;
  return (
    <>
      <h1>Find jobs that fit what you can do</h1>
      <p>
        Search public job postings in plain words, such as &ldquo;remote Python data jobs in
        Germany&rdquo;. With an account, you can also compare jobs with your profile, keep a list
        of saved jobs and ask the assistant for help.
      </p>
      <p className="row">
        <Link className="button" href="/search">
          Search jobs
        </Link>
        {user ? (
          <Link href="/recommendations">See your recommendations</Link>
        ) : (
          <Link href="/register">Create an account</Link>
        )}
      </p>
      <h2>How it works</h2>
      <ul>
        <li>Postings come from public job boards, and each one links to its original.</li>
        <li>
          Your profile is built from a résumé you upload, but nothing is saved until you have
          reviewed it.
        </li>
        <li>
          Recommendations are ranked by rules you can read: matching skills, missing skills and
          what a posting doesn&apos;t say. The score is not a chance of being hired.
        </li>
      </ul>
    </>
  );
}

function DemoHome() {
  return (
    <>
      <h1>JobMatch AI, a portfolio demonstration</h1>
      <p>
        A job search and matching system: hybrid keyword and meaning search, explainable
        rule-based recommendations, résumé reading with grounding, and an assistant that calls
        tools under a write guard. Here it runs on 28 made-up job postings.
      </p>
      <p className="row">
        <Link className="button" href="/search">
          Search the demonstration jobs
        </Link>
        <Link href="/demo">See the recorded walkthrough</Link>
      </p>
      <h2>What you can try here, and what you can&apos;t</h2>
      <ul>
        <li>Search in plain words, with filters, and open each job&apos;s page.</li>
        <li>
          Accounts, résumé upload, recommendations and the assistant need personal data, so they
          are switched off here. The walkthrough shows them on fictional people, recorded with a
          scripted model instead of a live one, and says so at every step.
        </li>
      </ul>
    </>
  );
}
