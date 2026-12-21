"use client";

// Résumé -> draft -> review -> save. Nothing read from a résumé is stored until the user
// saves the reviewed form, and the file itself is never stored.

import { useRef, useState } from "react";

import { cleanProfile, EMPTY_PROFILE, ProfileEditor } from "@/components/ProfileEditor";
import { RequireAuth } from "@/components/RequireAuth";
import { ErrorMessage, Loading } from "@/components/Status";
import { api, ApiError } from "@/lib/api";
import { checkFile } from "@/lib/files";
import { date, label, workplace } from "@/lib/format";
import type { CandidateProfile, Draft, StoredProfile } from "@/lib/types";
import { useApi } from "@/lib/useApi";

function Upload({ onDraft }: { onDraft: (draft: Draft) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    const file = input.current?.files?.[0];
    if (!file) return setError("Choose a file first.");
    const problem = checkFile(file);
    if (problem) return setError(problem);
    setError(null);
    setBusy(true);
    const form = new FormData();
    form.append("file", file);
    form.append("use_ai", String(consent));
    try {
      onDraft(await api<Draft>("/me/resume", { method: "POST", form }));
      if (input.current) input.current.value = "";
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The file could not be read.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card" onSubmit={onSubmit}>
      <h2 className="flush">Read a résumé</h2>
      <div className="field">
        <label htmlFor="resume">Résumé file (PDF or DOCX, at most 5 MB)</label>
        <input id="resume" ref={input} type="file" accept=".pdf,.docx" />
      </div>
      <label className="inline">
        <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
        <span>
          Send the résumé text to the AI provider to read it.
          <span className="hint block">
            What is sent: the text of your résumé, without emails, phone numbers, links,
            labelled personal lines (such as date of birth), street addresses, postcodes and a
            name at the top. These are removed by rules, so something personal written in an
            unusual way can remain. The file itself is never sent. Without this box, simple
            rules on our server find known skills and stated years, and nothing leaves it.
          </span>
        </span>
      </label>
      <p className="hint">
        The file is read and thrown away; only the profile you save is kept. Please use a
        made-up résumé in this demo.
      </p>
      {error && <ErrorMessage message={error} />}
      <button type="submit" disabled={busy}>
        {busy ? "Reading…" : "Read résumé"}
      </button>
      {busy && <Loading label="Reading your résumé. This can take a few seconds." />}
    </form>
  );
}

function DraftWarnings({ draft }: { draft: Draft }) {
  return (
    <div className="notice" role="status">
      <p>
        <strong>Review this draft before saving.</strong>{" "}
        {draft.method === "llm"
          ? "An AI model read your résumé. It can misread or invent things, so check every field."
          : "Simple rules read your résumé: they find known skills and stated years, nothing more."}
      </p>
      {draft.removed.length > 0 && (
        <details>
          <summary>{draft.removed.length} things were left out because the résumé doesn&apos;t clearly say them</summary>
          <ul>
            {draft.removed.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </details>
      )}
      {draft.redacted.length > 0 && (
        <p>
          Removed before reading{draft.method === "llm" ? " (not sent to the AI provider)" : ""}:{" "}
          {draft.redacted.join(", ")}.
        </p>
      )}
      {draft.unmatched_skills.length > 0 && (
        <p>
          Skills we don&apos;t recognise yet (kept, but they can&apos;t match jobs):{" "}
          {draft.unmatched_skills.join(", ")}
        </p>
      )}
      {draft.notes.length > 0 && (
        <ul>
          {draft.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Summary({ stored }: { stored: StoredProfile }) {
  const p = stored.profile;
  return (
    <div className="card">
      <dl className="facts">
        <div>
          <dt>Wanted titles</dt>
          <dd>{p.target_titles.join(", ") || "Not stated"}</dd>
        </div>
        <div>
          <dt>Seniority</dt>
          <dd>{label(p.seniority)}</dd>
        </div>
        <div>
          <dt>Experience</dt>
          <dd>{p.years_experience != null ? `${p.years_experience} years` : "Not stated"}</dd>
        </div>
        <div>
          <dt>Workplace</dt>
          <dd>{workplace(p.remote_preference)}</dd>
        </div>
        <div>
          <dt>Updated</dt>
          <dd>{date(stored.updated_at)}</dd>
        </div>
      </dl>
      <h3>Skills ({p.skills.length})</h3>
      <ul className="chips">
        {p.skills.map((skill) => (
          <li key={skill.name}>
            {skill.name}
            {stored.matched_skills.includes(skill.name) ? "" : " (not recognised)"}
          </li>
        ))}
      </ul>
      {!stored.embedded && (
        <p className="hint">Your profile hasn&apos;t been indexed yet; it will be on first use.</p>
      )}
    </div>
  );
}

function ProfileManager() {
  const loaded = useApi<StoredProfile>("/me/profile");
  // undefined: nothing changed here yet, so show what was loaded. null: no profile.
  const [changed, setStored] = useState<StoredProfile | null | undefined>(undefined);
  const stored = changed !== undefined ? changed : (loaded.data ?? null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function save(profile: CandidateProfile) {
    setSaving(true);
    setError(null);
    // Salary and excluded words are set on the settings page; a new résumé doesn't erase them.
    const kept = stored?.profile ?? EMPTY_PROFILE;
    const body = draft
      ? {
          ...cleanProfile(profile),
          salary_floor: kept.salary_floor,
          salary_currency: kept.salary_currency,
          excluded_keywords: kept.excluded_keywords,
        }
      : cleanProfile(profile);
    try {
      setStored(await api<StoredProfile>("/me/profile", { method: "PUT", json: body }));
      setDraft(null);
      setEditing(false);
      setMessage("Profile saved.");
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The profile could not be saved.");
    } finally {
      setSaving(false);
    }
  }

  async function onDelete() {
    if (!window.confirm("Delete your profile? Your saved jobs and conversations stay.")) return;
    try {
      await api("/me/profile", { method: "DELETE" });
      setStored(null);
      setEditing(false);
      setMessage("Profile deleted.");
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The profile could not be deleted.");
    }
  }

  if (loaded.loading) return <Loading />;
  if (loaded.error && loaded.status !== 404 && changed === undefined) {
    return <ErrorMessage message={loaded.error} onRetry={loaded.reload} />;
  }

  return (
    <>
      {message && (
        <p className="success" role="status">
          {message}
        </p>
      )}
      {error && <ErrorMessage message={error} />}

      {draft ? (
        <>
          <h2>Draft from your résumé</h2>
          <DraftWarnings draft={draft} />
          <ProfileEditor
            initial={draft.profile}
            saving={saving}
            submitLabel="Save reviewed profile"
            onSave={save}
            onCancel={() => setDraft(null)}
          />
        </>
      ) : editing ? (
        <>
          <h2>Edit your profile</h2>
          <ProfileEditor
            initial={stored?.profile ?? EMPTY_PROFILE}
            saving={saving}
            submitLabel="Save profile"
            onSave={save}
            onCancel={() => setEditing(false)}
          />
        </>
      ) : (
        <>
          {stored ? (
            <>
              <h2>Your profile</h2>
              <Summary stored={stored} />
              <div className="row">
                <button type="button" onClick={() => setEditing(true)}>
                  Edit profile
                </button>
                <button type="button" className="danger" onClick={onDelete}>
                  Delete profile
                </button>
              </div>
            </>
          ) : (
            <div className="empty">
              <p>You don&apos;t have a profile yet. Read one from a résumé, or type it in.</p>
              <button type="button" className="secondary" onClick={() => setEditing(true)}>
                Enter it by hand
              </button>
            </div>
          )}
          <h2>{stored ? "Replace it from a résumé" : "Start from a résumé"}</h2>
          <Upload
            onDraft={(next) => {
              setMessage(null);
              setDraft(next);
            }}
          />
        </>
      )}
    </>
  );
}

export default function ProfilePage() {
  return (
    <>
      <h1>Profile</h1>
      <RequireAuth>
        <ProfileManager />
      </RequireAuth>
    </>
  );
}
