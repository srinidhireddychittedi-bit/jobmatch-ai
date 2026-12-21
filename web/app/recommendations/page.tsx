"use client";

import Link from "next/link";
import { useState } from "react";

import { DecisionButtons } from "@/components/DecisionButtons";
import { FeedbackButtons } from "@/components/FeedbackButtons";
import { JobCard } from "@/components/JobCard";
import { RequireAuth } from "@/components/RequireAuth";
import { Empty, ErrorMessage, Loading } from "@/components/Status";
import type { Explanation, Feedback, Recommendations } from "@/lib/types";
import { useApi } from "@/lib/useApi";

function SkillList({ title, items, tone }: { title: string; items: string[]; tone?: string }) {
  if (items.length === 0) return null;
  return (
    <div>
      <h4 className="hint">{title}</h4>
      <ul className={tone ? `chips ${tone}` : "chips"}>
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

function Why({ explanation }: { explanation: Explanation }) {
  return (
    <div className="why">
      {explanation.reasons.length > 0 && (
        <ul>
          {explanation.reasons.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      )}
      {explanation.concerns.length > 0 && (
        <ul className="concerns">
          {explanation.concerns.map((concern) => (
            <li key={concern}>⚠ {concern}</li>
          ))}
        </ul>
      )}
      <SkillList title="Skills you have that it asks for" items={explanation.matched_skills} tone="good" />
      <SkillList
        title="Required skills not in your profile"
        items={explanation.missing_required_skills}
        tone="bad"
      />
      <SkillList title="Nice-to-have skills not in your profile" items={explanation.missing_preferred_skills} />
      {explanation.unknown.length > 0 && (
        <p className="hint">The posting doesn&apos;t say: {explanation.unknown.join("; ")}.</p>
      )}
    </div>
  );
}

function RecommendationList() {
  const [hideMismatches, setHideMismatches] = useState(false);
  const { data, error, status, reload } = useApi<Recommendations>(
    `/me/recommendations?limit=20&hide_mismatches=${hideMismatches}`,
  );

  // Earlier feedback, so the buttons show what was said before. Not essential: without it
  // the buttons start empty and still work.
  const { data: feedback } = useApi<Feedback[]>("/me/feedback");
  const given = new Map((feedback ?? []).filter((f) => f.job_id).map((f) => [f.job_id!, f]));

  if (status === 409) {
    return (
      <Empty>
        <p>Recommendations compare jobs with your profile, and you haven&apos;t saved one yet.</p>
        <Link className="button" href="/profile">
          Create your profile
        </Link>
      </Empty>
    );
  }
  if (error) return <ErrorMessage message={error} onRetry={reload} />;

  return (
    <>
      <div className="notice">
        <p>
          Jobs are ranked by rules: how similar each posting is to your profile, which skills
          match, the place, the salary and how recent it is. The score orders this list; it is
          not a chance of being hired.
        </p>
        {data?.personalised && (
          <p>
            The order is also adjusted to the jobs you saved and dismissed. In our tests this
            hasn&apos;t yet been shown to improve recommendations.
          </p>
        )}
      </div>
      <label className="inline">
        <input
          type="checkbox"
          checked={hideMismatches}
          onChange={(e) => setHideMismatches(e.target.checked)}
        />
        Hide jobs known to be in the wrong place or to pay too little (jobs that don&apos;t say
        stay in)
      </label>
      {!data ? (
        <Loading label="Ranking jobs…" />
      ) : data.results.length === 0 ? (
        <Empty>No jobs to recommend right now. Dismissed jobs are left out.</Empty>
      ) : (
        <ol className="cards">
          {data.results.map((job) => (
            <li key={job.id}>
              <JobCard job={job}>
                <p>
                  Match score <span className="score">{job.score.toFixed(2)}</span>{" "}
                  <span className="hint">(rule-based, 0 to 1)</span>
                </p>
                <Why explanation={job.explanation} />
                <DecisionButtons jobId={job.id} title={job.title} />
                {feedback && (
                  <FeedbackButtons
                    kind="job"
                    targetId={job.id}
                    about={job.title}
                    initial={given.get(job.id) ?? null}
                  />
                )}
              </JobCard>
            </li>
          ))}
        </ol>
      )}
      {data && data.notes.length > 0 && (
        <ul className="hint">
          {data.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      )}
    </>
  );
}

export default function RecommendationsPage() {
  return (
    <>
      <h1>Recommendations</h1>
      <RequireAuth>
        <RecommendationList />
      </RequireAuth>
    </>
  );
}
