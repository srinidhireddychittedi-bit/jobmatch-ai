"use client";

// "Is this relevant?" on a recommended job, "Was this helpful?" on an assistant answer.
// Explicit feedback, stored apart from saves and dismissals (api/feedback.py). Only the rating,
// an optional reason from a short list and an optional comment are sent.

import { useState } from "react";

import { api, ApiError } from "@/lib/api";
import type { Feedback } from "@/lib/types";

// The same lists as api/feedback.py. Positive reasons go with 👍, the others with 👎.
const REASONS = {
  job: {
    up: { skills_match: "My skills match", good_location: "Good location", interesting_role: "Interesting role" },
    down: {
      skills_mismatch: "Skills don't match",
      wrong_location: "Wrong location",
      wrong_seniority: "Wrong level",
      not_interested: "Not interested",
    },
  },
  answer: {
    up: { helpful: "Helpful", accurate: "Accurate" },
    down: {
      not_helpful: "Not helpful",
      incorrect: "Incorrect",
      missed_request: "Didn't do what I asked",
      unsafe_action: "Did something I didn't ask for",
    },
  },
} as const;
const MAX_COMMENT = 500;

type Props = {
  kind: "job" | "answer";
  targetId: number;
  /** For screen readers: which job or answer the buttons are about. */
  about: string;
  initial?: Feedback | null;
};

export function FeedbackButtons({ kind, targetId, about, initial = null }: Props) {
  const [stored, setStored] = useState<Feedback | null>(initial);
  const [reason, setReason] = useState(initial?.reason ?? "");
  const [comment, setComment] = useState(initial?.comment ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const question = kind === "job" ? "Is this job relevant to you?" : "Was this answer helpful?";
  const target = kind === "job" ? { job_id: targetId } : { message_id: targetId };

  async function send(rating: 1 | -1, why: string, text: string) {
    setBusy(true);
    setError(null);
    try {
      const saved = await api<Feedback>("/me/feedback", {
        method: "POST",
        json: { ...target, rating, reason: why || null, comment: text.trim() || null },
      });
      setStored(saved);
      setReason(saved.reason ?? "");
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Your feedback wasn't saved. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!stored) return;
    setBusy(true);
    setError(null);
    try {
      await api(`/me/feedback/${stored.id}`, { method: "DELETE" });
      setStored(null);
      setReason("");
      setComment("");
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "That didn't work. Try again.");
    } finally {
      setBusy(false);
    }
  }

  const reasons = stored ? REASONS[kind][stored.rating === 1 ? "up" : "down"] : null;
  return (
    <div className="feedback" role="group" aria-label={`${question} ${about}`}>
      <div className="row">
        <span className="hint">{question}</span>
        <button
          type="button"
          className="secondary"
          aria-pressed={stored?.rating === 1}
          disabled={busy}
          // Changing the rating drops a reason that belonged to the other side.
          onClick={() => send(1, stored?.rating === 1 ? reason : "", comment)}
        >
          👍 Yes
        </button>
        <button
          type="button"
          className="secondary"
          aria-pressed={stored?.rating === -1}
          disabled={busy}
          onClick={() => send(-1, stored?.rating === -1 ? reason : "", comment)}
        >
          👎 No
        </button>
        {stored && (
          <span className="hint" role="status">
            Thanks, noted.
          </span>
        )}
      </div>
      {stored && reasons && (
        <details>
          <summary>Add a reason (optional)</summary>
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void send(stored.rating, reason, comment);
            }}
          >
            <div className="field">
              <label htmlFor={`reason-${kind}-${targetId}`}>Reason</label>
              <select
                id={`reason-${kind}-${targetId}`}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              >
                <option value="">No reason</option>
                {Object.entries(reasons).map(([value, text]) => (
                  <option key={value} value={value}>
                    {text}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor={`comment-${kind}-${targetId}`}>Comment</label>
              <textarea
                id={`comment-${kind}-${targetId}`}
                rows={2}
                maxLength={MAX_COMMENT}
                value={comment}
                onChange={(e) => setComment(e.target.value)}
              />
              <p className="hint">
                Up to {MAX_COMMENT} characters. Please don&apos;t include personal details.
              </p>
            </div>
            <div className="row">
              <button type="submit" disabled={busy}>
                Save reason
              </button>
              <button type="button" className="link-button" disabled={busy} onClick={remove}>
                Remove my feedback
              </button>
            </div>
          </form>
        </details>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
