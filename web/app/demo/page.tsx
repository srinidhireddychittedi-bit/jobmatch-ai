"use client";

// The recorded walkthrough (GET /demo/walkthrough): the features that need personal data or an
// LLM, shown once on fictional people. Each step says whether a scripted model played a part.

import Link from "next/link";

import { ErrorMessage, Loading } from "@/components/Status";
import type { Walkthrough } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const BADGE = {
  real: "Real code, no model",
  scripted: "Scripted model, not live",
  simulated_failure: "Simulated outage",
} as const;

const SHOWN = ["recorded_at", "commit", "dataset", "embedding_model", "reranker", "language_model"];

export default function WalkthroughPage() {
  const { data, error, loading, reload } = useApi<Walkthrough>("/demo/walkthrough");
  if (loading) return <Loading />;
  if (error || !data) return <ErrorMessage message={error ?? "Not found."} onRetry={reload} />;
  return (
    <>
      <h1>Recorded walkthrough</h1>
      <p>
        Every intelligent feature, run once by the real application on made-up jobs and
        fictional people. Where a feature needs a language model&apos;s decision, a script plays
        the model: those steps show what the application does with a decision, not how a real
        model would decide. No AI provider was contacted.
      </p>
      <dl className="facts">
        {SHOWN.map((key) => (
          <div key={key}>
            <dt>{key.replace("_", " ")}</dt>
            <dd>{String(data.meta[key] ?? "none")}</dd>
          </div>
        ))}
      </dl>
      <ol className="walkthrough">
        {data.steps.map((step) => (
          <li key={step.id} id={step.id}>
            <h2>
              {step.title} <span className={`badge badge-${step.method}`}>{BADGE[step.method]}</span>
            </h2>
            <p className="hint">{step.method_note}</p>
            <p>{step.summary}</p>
            <ul>
              {step.highlights.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
            <details>
              <summary>Recorded data</summary>
              <pre>{JSON.stringify(step.details, null, 2)}</pre>
            </details>
          </li>
        ))}
      </ol>
      <p>
        <Link href="/search">Search the jobs yourself</Link>
      </p>
    </>
  );
}
