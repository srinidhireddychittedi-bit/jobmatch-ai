"use client";

import Link from "next/link";

import { DecisionButtons } from "@/components/DecisionButtons";
import { JobCard } from "@/components/JobCard";
import { RequireAuth } from "@/components/RequireAuth";
import { Empty, ErrorMessage, Loading } from "@/components/Status";
import { date } from "@/lib/format";
import type { HistoryEntry, JobCard as Job } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const ACTION: Record<string, string> = { save: "Saved", dismiss: "Dismissed", apply: "Applied" };

function SavedJobs() {
  const saved = useApi<Job[]>("/me/saved");
  const history = useApi<HistoryEntry[]>("/me/interactions?limit=50");
  const error = saved.error ?? history.error;

  if (error) {
    return (
      <ErrorMessage
        message={error}
        onRetry={() => {
          saved.reload();
          history.reload();
        }}
      />
    );
  }
  if (!saved.data || !history.data) return <Loading />;

  return (
    <>
      <h2>Saved jobs</h2>
      {saved.data.length === 0 ? (
        <Empty>
          Nothing saved yet. Save jobs from <Link href="/search">search</Link> or your{" "}
          <Link href="/recommendations">recommendations</Link>.
        </Empty>
      ) : (
        <ul className="cards">
          {saved.data.map((job) => (
            <li key={job.id}>
              <JobCard job={job}>
                <DecisionButtons jobId={job.id} title={job.title} initial="save" />
              </JobCard>
            </li>
          ))}
        </ul>
      )}

      <h2>History</h2>
      <p className="hint">
        Your saves and dismissals, newest first. Undo forgets every decision on that job, so it
        can be recommended again.
      </p>
      {history.data.length === 0 ? (
        <Empty>No decisions yet.</Empty>
      ) : (
        <table className="history">
          <thead>
            <tr>
              <th scope="col">When</th>
              <th scope="col">What</th>
              <th scope="col">Job</th>
            </tr>
          </thead>
          <tbody>
            {history.data.map((entry, index) => (
              <tr key={`${entry.job.id}-${entry.at}-${index}`}>
                <td>{date(entry.at)}</td>
                <td>{ACTION[entry.type] ?? entry.type}</td>
                <td>
                  <Link href={`/jobs/${entry.job.id}`}>{entry.job.title}</Link>
                  {entry.job.company && <span className="hint"> · {entry.job.company}</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}

export default function SavedPage() {
  return (
    <>
      <h1>Saved jobs and history</h1>
      <RequireAuth>
        <SavedJobs />
      </RequireAuth>
    </>
  );
}
