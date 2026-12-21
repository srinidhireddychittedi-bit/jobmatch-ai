"use client";

// Save, dismiss and undo for one job. Each click is sent at once; the label changes only
// after the server confirms, so the page never shows a decision that wasn't stored.

import { useState } from "react";

import { api, ApiError } from "@/lib/api";

type Decision = "save" | "dismiss" | null;

type Props = {
  jobId: number;
  title: string;
  initial?: Decision;
  onChange?: (decision: Decision) => void;
};

export function DecisionButtons({ jobId, title, initial = null, onChange }: Props) {
  const [decision, setDecision] = useState<Decision>(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(next: Decision) {
    setBusy(true);
    setError(null);
    try {
      if (next) {
        await api("/me/interactions", { method: "POST", json: { job_id: jobId, type: next } });
      } else {
        await api(`/me/interactions/${jobId}`, { method: "DELETE" });
      }
      setDecision(next);
      onChange?.(next);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "That didn't work. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="decision">
      <div className="row" aria-live="polite">
        {decision === null ? (
          <>
            <button type="button" className="secondary" disabled={busy} onClick={() => run("save")}>
              Save<span className="visually-hidden"> {title}</span>
            </button>
            <button
              type="button"
              className="secondary"
              disabled={busy}
              onClick={() => run("dismiss")}
            >
              Not for me<span className="visually-hidden">: {title}</span>
            </button>
          </>
        ) : (
          <>
            <span className="badge">{decision === "save" ? "Saved" : "Dismissed"}</span>
            <button type="button" className="link-button" disabled={busy} onClick={() => run(null)}>
              Undo<span className="visually-hidden"> for {title}</span>
            </button>
          </>
        )}
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
