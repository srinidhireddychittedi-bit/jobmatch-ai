"use client";

import Link from "next/link";

import { useAuth } from "@/components/AuthProvider";

export default function Home() {
  const { user } = useAuth();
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
