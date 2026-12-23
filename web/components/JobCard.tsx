// One job, the same everywhere: search, recommendations, saved jobs and the assistant.
// Text from a posting is untrusted. React escapes it, and links are only shown for http(s).

import Link from "next/link";

import { date, label, safeUrl, salary, workplace } from "@/lib/format";
import type { JobCard as Job } from "@/lib/types";

type Props = { job: Job; children?: React.ReactNode; snippet?: string };

export function JobCard({ job, children, snippet }: Props) {
  const url = safeUrl(job.url);
  return (
    <article className="card job-card" aria-labelledby={`job-${job.id}`}>
      <h3 id={`job-${job.id}`}>
        <Link href={`/jobs/${job.id}`}>{job.title}</Link>
      </h3>
      <p className="company">{job.company ?? "Company not stated"}</p>
      {job.status && job.status !== "active" && (
        <p className="badge warning">This posting has {job.status}.</p>
      )}
      <dl className="facts">
        <div>
          <dt>Location</dt>
          <dd>{job.location ?? "Not stated"}</dd>
        </div>
        <div>
          <dt>Workplace</dt>
          <dd>{workplace(job.remote_type)}</dd>
        </div>
        <div>
          <dt>Salary</dt>
          <dd>{salary(job)}</dd>
        </div>
        <div>
          <dt>Seniority</dt>
          <dd>{label(job.seniority)}</dd>
        </div>
        <div>
          <dt>Posted</dt>
          <dd>{date(job.posted_at)}</dd>
        </div>
      </dl>
      {snippet && <p className="snippet">{snippet}</p>}
      {children}
      <p className="source">
        {url ? (
          <a href={url} target="_blank" rel="noopener noreferrer">
            Original posting<span className="visually-hidden"> for {job.title}</span>
          </a>
        ) : (
          "No safe link to the original posting"
        )}
        {" · "}
        {job.attribution ?? `Source: ${job.source}`}
      </p>
    </article>
  );
}
