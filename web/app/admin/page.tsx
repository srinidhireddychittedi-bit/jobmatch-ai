"use client";

// Counts for an administrator (api/admin.py). The server decides who may see them: for anyone
// else /admin/stats answers 403, whatever this page shows. Only counts arrive here, never a
// profile, a résumé or a conversation. The full dashboard is Phase 8.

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
              </tr>
            </thead>
            <tbody>
              {data.jobs_by_source.map((row) => (
                <tr key={row.name}>
                  <th scope="row">{row.name}</th>
                  <td className="number">{row.active}</td>
                  <td className="number">{row.expired}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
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
