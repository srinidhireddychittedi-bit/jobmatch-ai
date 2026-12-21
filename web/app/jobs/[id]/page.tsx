"use client";

import Link from "next/link";
import { useParams } from "next/navigation";

import { useAuth } from "@/components/AuthProvider";
import { DecisionButtons } from "@/components/DecisionButtons";
import { JobCard } from "@/components/JobCard";
import { ErrorMessage, Loading } from "@/components/Status";
import type { JobDetails } from "@/lib/types";
import { useApi } from "@/lib/useApi";

function Skills({ title, skills }: { title: string; skills: string[] | null }) {
  return (
    <div>
      <h3>{title}</h3>
      {skills === null ? (
        <p className="hint">Not read from this posting yet, so unknown.</p>
      ) : skills.length === 0 ? (
        <p className="hint">None found in the posting.</p>
      ) : (
        <ul className="chips">
          {skills.map((skill) => (
            <li key={skill}>{skill}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function JobPage() {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const valid = /^\d{1,18}$/.test(id);
  const { data: job, error, status, reload } = useApi<JobDetails>(valid ? `/jobs/${id}` : null);

  if (!valid) return <ErrorMessage message="This job doesn't exist." />;
  if (error) return <ErrorMessage message={error} onRetry={status === 404 ? undefined : reload} />;
  if (!job) return <Loading />;

  return (
    <>
      <p>
        <Link href="/search">← Back to search</Link>
      </p>
      <h1 className="visually-hidden">{job.title}</h1>
      <JobCard job={job}>
        {user && <DecisionButtons jobId={job.id} title={job.title} />}
      </JobCard>
      {job.salary_text && (
        <p>
          <strong>Salary as written:</strong> {job.salary_text}
        </p>
      )}
      <div className="grid">
        <Skills title="Required skills" skills={job.required_skills} />
        <Skills title="Nice to have" skills={job.preferred_skills} />
      </div>
      <p className="hint">
        Skills were read from the posting by software and may be incomplete. The original
        posting is the reference.
      </p>
      <h2>Description</h2>
      <div className="card" style={{ whiteSpace: "pre-wrap" }}>
        {job.description}
      </div>
    </>
  );
}
