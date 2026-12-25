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
            <div className="row nowrap">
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
                className="narrow-input"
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

      <YourData />
    </>
  );
}

// Export and deletion (api/account.py, docs/privacy.md).
function YourData() {
  const { setUser } = useAuth();
  const router = useRouter();
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  async function onDelete(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setDeleting(true);
    try {
      await api("/me/account/delete", { method: "POST", json: { password, confirmation } });
      setUser(null);
      router.push("/");
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Your account could not be deleted.");
      setDeleting(false);
    }
  }

  return (
    <>
      <h2>Your data</h2>
      <div className="card">
        <p>
          Download everything this app stores about you: profile, saved and dismissed jobs,
          recommendations shown, conversations, memories, feedback and searches, as a JSON file.
        </p>
        {/* A plain link: the browser downloads the file with the session cookie. */}
        <a className="button" href="/api/me/export" download>
          Download my data
        </a>
      </div>
      <form className="card" onSubmit={onDelete} aria-labelledby="delete-heading">
        <h3 id="delete-heading">Delete my account</h3>
        <p>
          This deletes your account and everything stored with it, at once and for good. You are
          signed out on every device. It can&apos;t be undone.
        </p>
        <div className="field">
          <label htmlFor="delete-password">Your password</label>
          <input
            id="delete-password"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </div>
        <div className="field">
          <label htmlFor="delete-confirmation">Type DELETE to confirm</label>
          <input
            id="delete-confirmation"
            value={confirmation}
            onChange={(e) => setConfirmation(e.target.value)}
            autoComplete="off"
            required
          />
        </div>
        {error && <ErrorMessage message={error} />}
        <button
          type="submit"
          className="danger"
          disabled={deleting || confirmation !== "DELETE" || password === ""}
        >
          {deleting ? "Deleting…" : "Delete my account"}
        </button>
      </form>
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
