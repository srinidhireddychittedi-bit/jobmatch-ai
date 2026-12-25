"use client";

import { useState } from "react";

import { useAuth } from "@/components/AuthProvider";
import { DecisionButtons } from "@/components/DecisionButtons";
import { JobCard } from "@/components/JobCard";
import { Empty, ErrorMessage, Loading } from "@/components/Status";
import { api, ApiError } from "@/lib/api";
import { chosenFilters, UNTOUCHED, type FilterForm } from "@/lib/filters";
import { label, workplace } from "@/lib/format";
import type { SearchFilters, SearchResponse } from "@/lib/types";

const REMOTE = ["remote", "hybrid", "onsite"];
const SENIORITY = ["intern", "junior", "mid", "senior", "lead", "principal"];

function toggle(list: string[], value: string): string[] {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value];
}

function describe(filters: SearchFilters): string[] {
  const parts: string[] = [];
  if (filters.locations.length) parts.push(`In: ${filters.locations.join(", ")}`);
  if (filters.remote_types.length) parts.push(filters.remote_types.map(workplace).join(" or "));
  if (filters.seniorities.length) parts.push(filters.seniorities.map(label).join(" or "));
  if (filters.employment_types.length) {
    parts.push(filters.employment_types.map(label).join(" or "));
  }
  if (filters.salary_floor != null) {
    const unknown = filters.include_unknown_salary ? ", or not stated" : "";
    parts.push(`Pays at least ${filters.salary_floor.toLocaleString()} a year${unknown}`);
  }
  if (filters.posted_within_days) parts.push(`Posted in the last ${filters.posted_within_days} days`);
  if (filters.exclude_keywords.length) parts.push(`Without: ${filters.exclude_keywords.join(", ")}`);
  return parts;
}

export default function SearchPage() {
  const { user } = useAuth();
  const [query, setQuery] = useState("");
  const [form, setForm] = useState<FilterForm>(UNTOUCHED);
  const [response, setResponse] = useState<SearchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(event?: React.FormEvent) {
    event?.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const filters = chosenFilters(form);
      setResponse(
        await api<SearchResponse>("/search", {
          method: "POST",
          json: { query: query.trim(), filters, limit: 20 },
        }),
      );
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The search failed.");
    } finally {
      setLoading(false);
    }
  }

  function change<K extends keyof FilterForm>(name: K, value: FilterForm[K]) {
    setForm((current) => ({ ...current, [name]: value }));
  }

  const touched = Object.values(form).some((value) => value !== null);
  const used = response ? describe(response.filters) : [];

  return (
    <>
      <h1>Search jobs</h1>
      <form onSubmit={onSubmit} role="search">
        <div className="field">
          <label htmlFor="query">What are you looking for?</label>
          <input
            id="query"
            type="search"
            maxLength={500}
            placeholder="e.g. remote junior Python developer in Germany"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <p className="hint">
            Plain words work. Places, &ldquo;remote&rdquo;, seniority and salaries in your words
            are turned into filters, shown above the results.
          </p>
        </div>
        <details>
          <summary>More filters</summary>
          <p className="hint">
            A filter you set or clear here replaces the one read from your words, until you
            reset the filters.
          </p>
          <div className="grid spaced">
            <div className="field">
              <label htmlFor="locations">Locations</label>
              <input
                id="locations"
                value={form.locations ?? ""}
                placeholder="Berlin, Lisbon"
                onChange={(e) => change("locations", e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="days">Posted within (days)</label>
              <input
                id="days"
                type="number"
                min={1}
                max={365}
                value={form.postedWithinDays ?? ""}
                onChange={(e) => change("postedWithinDays", e.target.value)}
              />
            </div>
            <fieldset>
              <legend>Workplace</legend>
              {REMOTE.map((value) => (
                <label className="inline" key={value}>
                  <input
                    type="checkbox"
                    checked={(form.remoteTypes ?? []).includes(value)}
                    onChange={() => change("remoteTypes", toggle(form.remoteTypes ?? [], value))}
                  />
                  {workplace(value)}
                </label>
              ))}
            </fieldset>
            <fieldset>
              <legend>Seniority</legend>
              {SENIORITY.map((value) => (
                <label className="inline" key={value}>
                  <input
                    type="checkbox"
                    checked={(form.seniorities ?? []).includes(value)}
                    onChange={() => change("seniorities", toggle(form.seniorities ?? [], value))}
                  />
                  {label(value)}
                </label>
              ))}
            </fieldset>
            <div className="field">
              <label htmlFor="salary">Minimum yearly salary</label>
              <input
                id="salary"
                type="number"
                min={0}
                step={1000}
                value={form.salaryFloor ?? ""}
                onChange={(e) => change("salaryFloor", e.target.value)}
              />
              <p className="hint">Currencies are not converted.</p>
              <label className="inline">
                <input
                  type="checkbox"
                  checked={form.includeUnknownSalary ?? true}
                  onChange={(e) => change("includeUnknownSalary", e.target.checked)}
                />
                Keep jobs that don&apos;t state a salary (most don&apos;t)
              </label>
            </div>
          </div>
        </details>
        <p className="row">
          <button type="submit" disabled={loading}>
            Search
          </button>
          {touched && (
            <button type="button" className="secondary" onClick={() => setForm(UNTOUCHED)}>
              Reset filters
            </button>
          )}
        </p>
      </form>

      {loading && <Loading label="Searching…" />}
      {error && <ErrorMessage message={error} onRetry={() => onSubmit()} />}
      {response && !loading && (
        <section aria-labelledby="results-heading">
          <h2 id="results-heading">
            {response.results.length} {response.results.length === 1 ? "job" : "jobs"}
          </h2>
          {used.length > 0 && (
            <div className="notice">
              <p>
                Filters used
                {response.parsed_by !== "none" && " (some read from your words, please check)"}:
              </p>
              <ul className="chips">
                {used.map((part) => (
                  <li key={part}>{part}</li>
                ))}
              </ul>
              {user && response.filters.exclude_keywords.length > 0 && (
                <p className="hint">Excluded words include those in your settings.</p>
              )}
            </div>
          )}
          {response.results.length === 0 ? (
            <Empty>
              No jobs match. Try fewer words or filters, or keep jobs that don&apos;t state a
              salary.
            </Empty>
          ) : (
            <ul className="cards">
              {response.results.map((job) => (
                <li key={job.id}>
                  <JobCard job={job} snippet={job.snippet}>
                    {user && <DecisionButtons jobId={job.id} title={job.title} />}
                  </JobCard>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </>
  );
}
