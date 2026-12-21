"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { useAuth } from "@/components/AuthProvider";
import { ListField } from "@/components/ListField";
import { RequireAuth } from "@/components/RequireAuth";
import { ErrorMessage, Loading } from "@/components/Status";
import { api, ApiError } from "@/lib/api";
import type { Preferences, PreferencesResponse } from "@/lib/types";
import { useApi } from "@/lib/useApi";

function Settings() {
  const { data, error, reload } = useApi<PreferencesResponse>("/me/preferences");
  if (error) return <ErrorMessage message={error} onRetry={reload} />;
  if (!data) return <Loading />;
  return <PreferencesForm initial={data} />;
}

function PreferencesForm({ initial }: { initial: PreferencesResponse }) {
  const { user, signOut } = useAuth();
  const router = useRouter();
  const [data, setData] = useState(initial);
  const [form, setForm] = useState<Preferences>(initial.stated);
  const [salary, setSalary] = useState(initial.stated.salary_floor?.toString() ?? "");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    setSaved(false);
    setError(null);
    const floor = salary.trim() === "" ? null : Number(salary);
    const body: Preferences = {
      ...form,
      salary_floor: floor,
      salary_currency: floor == null ? null : (form.salary_currency || "EUR").toUpperCase(),
    };
    try {
      const response = await api<PreferencesResponse>("/me/preferences", { method: "PUT", json: body });
      setData(response);
      setForm(response.stated);
      setSaved(true);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Your settings could not be saved.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <form onSubmit={onSubmit}>
        <h2>Your job preferences</h2>
        <p className="hint">
          What you state here is applied everywhere: search (when signed in), recommendations
          and the assistant.
        </p>
        <ListField
          id="excluded"
          label="Never show jobs that mention"
          value={form.excluded_keywords}
          onChange={(v) => setForm({ ...form, excluded_keywords: v.map((w) => w.toLowerCase()) })}
          placeholder="gambling, crypto"
          hint="Words or short phrases, separated by commas. Matched in the title, text and company."
        />
        <ListField
          id="locations"
          label="Where you want to work"
          value={form.locations}
          onChange={(v) => setForm({ ...form, locations: v })}
          placeholder="Berlin, Lisbon"
          hint="Used to rank jobs. Jobs elsewhere are only hidden if you choose that on the recommendations page."
        />
        <div className="grid">
          <div className="field">
            <label htmlFor="remote">Workplace</label>
            <select
              id="remote"
              value={form.remote_preference ?? ""}
              onChange={(e) =>
                setForm({
                  ...form,
                  remote_preference: (e.target.value || null) as Preferences["remote_preference"],
                })
              }
            >
              <option value="">No preference</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">On-site</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="salary">Minimum yearly salary</label>
            <div className="row" style={{ flexWrap: "nowrap" }}>
              <input
                id="salary"
                type="number"
                min={0}
                step={1000}
                value={salary}
                onChange={(e) => setSalary(e.target.value)}
              />
              <input
                aria-label="Currency"
                maxLength={3}
                style={{ width: "5.5rem" }}
                placeholder="EUR"
                value={form.salary_currency ?? ""}
                onChange={(e) => setForm({ ...form, salary_currency: e.target.value.toUpperCase() })}
              />
            </div>
            <p className="hint">Three-letter currency code. Currencies are not converted.</p>
          </div>
        </div>
        {error && <ErrorMessage message={error} />}
        {saved && (
          <p className="success" role="status">
            Preferences saved.
          </p>
        )}
        <button type="submit" disabled={saving}>
          {saving ? "Saving…" : "Save preferences"}
        </button>
      </form>

      <h2>Learned from your decisions</h2>
      <div className="card">
        <p>
          You saved {data.inferred.saved} and dismissed {data.inferred.dismissed} jobs.{" "}
          {data.inferred.note}
        </p>
        <p className="hint">
          This is inferred, not something you stated, and it only changes the order of
          recommendations. Undo a decision on the saved jobs page to take it back.
        </p>
      </div>

      <h2>Account</h2>
      <div className="card">
        <p>Signed in as {user?.email}.</p>
        <button
          type="button"
          className="secondary"
          onClick={async () => {
            try {
              await signOut();
            } finally {
              router.push("/login");
            }
          }}
        >
          Sign out
        </button>
      </div>
    </>
  );
}

export default function SettingsPage() {
  return (
    <>
      <h1>Settings</h1>
      <RequireAuth>
        <Settings />
      </RequireAuth>
    </>
  );
}
