"use client";

// Counts for an administrator (api/admin.py). The server decides who may see them: for anyone
// else /admin/stats answers 403, whatever this page shows. Only counts arrive here, never a
// profile, a résumé or a conversation. Request and LLM counts start when Phase 8A was deployed.

import { RequireAuth } from "@/components/RequireAuth";
import { ErrorMessage, Loading } from "@/components/Status";
import type { AdminStats, Metric } from "@/lib/types";
import { useApi } from "@/lib/useApi";

function value(metric: Metric): string {
  if (metric.value === null) return "not recorded";
  const count = metric.value.toLocaleString("en");
  if (metric.denominator === null) return count;
  if (metric.denominator === 0) return `${count} of 0`;
  const share = Math.round((100 * metric.value) / metric.denominator);
  return `${count} of ${metric.denominator.toLocaleString("en")} (${share}%)`;
}

function Stats() {
  const { data, error, status, reload } = useApi<AdminStats>("/admin/stats");
  if (status === 403) {
    return <ErrorMessage message="This page is for administrators only." />;
  }
  if (error) return <ErrorMessage message={error} onRetry={reload} />;
  if (!data) return <Loading label="Counting…" />;

  const groups = [...new Set(data.metrics.map((m) => m.group))];
  return (
    <>
      <p className="hint">
        Counted from the database at {new Date(data.generated_at).toLocaleString("en-GB")}.
        &quot;Not recorded&quot; means the app doesn&apos;t measure it, which is not the same as zero.
      </p>
      {groups.map((group) => (
        <section key={group} aria-labelledby={`group-${group}`}>
          <h2 id={`group-${group}`}>{group}</h2>
          <div className="table-scroll">
            <table className="metrics">
              <thead>
                <tr>
                  <th scope="col">Metric</th>
                  <th scope="col">Value</th>
                  <th scope="col">What it counts</th>
                </tr>
              </thead>
              <tbody>
                {data.metrics
                  .filter((m) => m.group === group)
                  .map((m) => (
                    <tr key={m.key}>
                      <th scope="row">{m.label}</th>
                      <td className="number">{value(m)}</td>
                      <td className="hint">{m.definition}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </section>
      ))}
      <section aria-labelledby="by-source">
        <h2 id="by-source">Jobs by source</h2>
        <div className="table-scroll">
          <table className="metrics">
            <thead>
              <tr>
                <th scope="col">Source</th>
                <th scope="col">Active</th>
                <th scope="col">Expired</th>
                <th scope="col">Last successful sync</th>
                <th scope="col">Last run</th>
                <th scope="col">Dead letters</th>
              </tr>
            </thead>
            <tbody>
              {data.jobs_by_source.map((row) => (
                <tr key={row.name}>
                  <th scope="row">{row.name}</th>
                  <td className="number">{row.active}</td>
                  <td className="number">{row.expired}</td>
                  <td>
                    {row.last_success_at
                      ? new Date(row.last_success_at).toLocaleString("en-GB")
                      : "never"}
                  </td>
                  <td>{row.last_status ?? "none"}</td>
                  <td className="number">{row.dead_letters}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section aria-labelledby="llm-purpose">
        <h2 id="llm-purpose">LLM calls by purpose, last 30 days</h2>
        {data.llm_by_purpose.length === 0 ? (
          <p className="hint">No LLM calls recorded in the last 30 days.</p>
        ) : (
          <div className="table-scroll">
            <table className="metrics">
              <thead>
                <tr>
                  <th scope="col">Purpose</th>
                  <th scope="col">Calls</th>
                  <th scope="col">Without an answer</th>
                  <th scope="col">Tokens</th>
                  <th scope="col">Mean time (ms)</th>
                  <th scope="col">Estimated cost (USD)</th>
                </tr>
              </thead>
              <tbody>
                {data.llm_by_purpose.map((row) => (
                  <tr key={row.purpose}>
                    <th scope="row">{row.purpose}</th>
                    <td className="number">{row.calls}</td>
                    <td className="number">{row.errors}</td>
                    <td className="number">{row.tokens.toLocaleString("en")}</td>
                    <td className="number">{row.mean_latency_ms ?? "–"}</td>
                    <td className="number">{row.estimated_cost_usd.toFixed(4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="hint">
          Cost is tokens times the list price: an estimate, not a bill. The free plan charges
          nothing.
        </p>
      </section>
    </>
  );
}

export default function AdminPage() {
  return (
    <>
      <h1>Admin</h1>
      <RequireAuth>
        <Stats />
      </RequireAuth>
    </>
  );
}
