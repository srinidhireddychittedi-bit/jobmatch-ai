"use client";

// The career assistant. Each message is streamed: the page shows each tool step as it
// finishes, then the reply. Every message carries a random id; sending it again (after a
// lost connection) returns the stored answer instead of running the tools a second time.

import { useCallback, useEffect, useRef, useState } from "react";

import { FeedbackButtons } from "@/components/FeedbackButtons";
import { JobCard } from "@/components/JobCard";
import { RequireAuth } from "@/components/RequireAuth";
import { Empty, ErrorMessage, Loading } from "@/components/Status";
import { api, ApiError, newMessageId, stream } from "@/lib/api";
import type { AgentReply, Conversation, Feedback, StoredMessage } from "@/lib/types";

type Step = { tool: string; status: string; latency_ms?: number };
type Turn = {
  key: string;
  text: string;
  clientId?: string;
  steps: Step[];
  reply?: AgentReply;
  error?: string;
  waiting?: boolean;
};

const TOOL_NAMES: Record<string, string> = {
  search_jobs: "Searched jobs",
  recommend_jobs: "Ranked jobs for your profile",
  get_job: "Read a job posting",
  compare_job_to_profile: "Compared a job with your profile",
  get_profile: "Read your profile",
  get_saved_jobs: "Read your saved jobs",
  draft_cover_letter: "Drafted a cover letter",
  save_job: "Saved a job",
  dismiss_job: "Dismissed a job",
  update_preferences: "Updated your preferences",
  remember: "Remembered a note",
};
const WRITES = new Set(["save_job", "dismiss_job", "update_preferences", "remember"]);
const STATUS: Record<string, string> = {
  ok: "done",
  invalid: "refused: bad request",
  blocked: "not allowed",
  error: "failed",
  repeated: "skipped: repeated",
  over_budget: "skipped: step limit",
};

function stepText(step: Step): string {
  return `${TOOL_NAMES[step.tool] ?? step.tool}: ${STATUS[step.status] ?? step.status}`;
}

/** Rebuilds the turns from stored messages. A turn without a final answer was interrupted;
 * its finished tool steps still show what was changed. */
function toTurns(messages: StoredMessage[]): Turn[] {
  const turns: Turn[] = [];
  for (const message of messages) {
    const data = (message.tool_calls ?? {}) as Record<string, unknown>;
    if (message.role === "user") {
      turns.push({ key: `m${message.id}`, text: message.content ?? "", steps: [] });
    } else if (turns.length === 0) {
      continue;
    } else if (message.role === "tool" && typeof data.name === "string") {
      turns.at(-1)!.steps.push({ tool: data.name, status: String(data.status) });
    } else if (message.role === "assistant" && data.final && data.reply) {
      turns.at(-1)!.reply = { ...(data.reply as AgentReply), message_id: message.id };
    }
  }
  for (const turn of turns) {
    if (!turn.reply) turn.error = "This message was interrupted before the answer was stored.";
  }
  return turns;
}

function Reply({ reply, feedback }: { reply: AgentReply; feedback?: Feedback | null }) {
  const [copied, setCopied] = useState(false);
  return (
    <>
      <div>{reply.message}</div>
      {reply.actions.length > 0 && (
        <ul className="success" aria-label="Changes made">
          {reply.actions.map((action, index) => (
            <li key={index}>✓ {action.text}</li>
          ))}
        </ul>
      )}
      {reply.jobs.length > 0 && (
        <ul className="cards spaced">
          {reply.jobs.map((job) => (
            <li key={job.id}>
              <JobCard job={job} />
            </li>
          ))}
        </ul>
      )}
      {reply.cover_letter && (
        <div className="card">
          <h3>Cover letter draft</h3>
          <pre>{reply.cover_letter.text}</pre>
          {reply.cover_letter.placeholders.length > 0 && (
            <p className="hint">
              Fill in before sending: {reply.cover_letter.placeholders.join(", ")}
            </p>
          )}
          {reply.cover_letter.notes.map((note) => (
            <p className="hint" key={note}>
              {note}
            </p>
          ))}
          <button
            type="button"
            className="secondary"
            onClick={() =>
              navigator.clipboard
                .writeText(reply.cover_letter!.text)
                .then(() => setCopied(true))
                .catch(() => setCopied(false))
            }
          >
            {copied ? "Copied" : "Copy letter"}
          </button>
        </div>
      )}
      {reply.notes.map((note) => (
        <p className="hint" key={note}>
          {note}
        </p>
      ))}
      {reply.trace.length > 0 && (
        <details>
          <summary>
            {reply.trace.length} {reply.trace.length === 1 ? "step" : "steps"}
            {reply.replayed ? " (stored answer)" : ""}
          </summary>
          <ul className="steps">
            {reply.trace.map((step, index) => (
              <li key={index}>
                {stepText(step)} · {step.latency_ms} ms
                {step.arguments != null && Object.keys(step.arguments as object).length > 0 && (
                  <pre>{JSON.stringify(step.arguments, null, 1)}</pre>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}
      {reply.message_id != null && (
        <FeedbackButtons
          kind="answer"
          targetId={reply.message_id}
          about="this answer"
          initial={feedback ?? null}
        />
      )}
    </>
  );
}

function TurnView({
  turn,
  onRetry,
  feedback,
}: {
  turn: Turn;
  onRetry?: () => void;
  feedback?: Feedback | null;
}) {
  const done = turn.steps.filter((s) => WRITES.has(s.tool) && s.status === "ok");
  return (
    <>
      <li className="message user">
        <span className="visually-hidden">You: </span>
        {turn.text}
      </li>
      <li className="message assistant" aria-busy={turn.waiting}>
        <span className="visually-hidden">Assistant: </span>
        {turn.reply ? (
          <Reply reply={turn.reply} feedback={feedback} />
        ) : (
          <>
            {turn.steps.length > 0 && (
              <ul className="steps" aria-label="Steps so far">
                {turn.steps.map((step, index) => (
                  <li key={index}>{stepText(step)}</li>
                ))}
              </ul>
            )}
            {turn.waiting && <Loading label="Thinking…" />}
            {turn.error && (
              <>
                {done.length > 0 && (
                  <div className="success">
                    These changes were made and stay made:
                    <ul>
                      {done.map((step, index) => (
                        <li key={index}>✓ {TOOL_NAMES[step.tool]}</li>
                      ))}
                    </ul>
                  </div>
                )}
                <ErrorMessage message={turn.error} onRetry={onRetry} />
              </>
            )}
          </>
        )}
      </li>
    </>
  );
}

function Assistant() {
  const [chats, setChats] = useState<Conversation[] | null>(null);
  const [active, setActive] = useState<number | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loadingTurns, setLoadingTurns] = useState(false);
  const [feedback, setFeedback] = useState<Map<number, Feedback>>(new Map());
  const controller = useRef<AbortController | null>(null);
  const busy = turns.some((turn) => turn.waiting);

  const loadChats = useCallback(() => {
    api<Conversation[]>("/me/agent/sessions")
      .then(setChats)
      .catch((caught) =>
        setError(caught instanceof ApiError ? caught.message : "Could not load conversations."),
      );
  }, []);

  useEffect(loadChats, [loadChats]);
  useEffect(() => () => controller.current?.abort(), []); // stop listening when leaving

  const open = useCallback(async (id: number) => {
    setActive(id);
    setTurns([]);
    setError(null);
    setLoadingTurns(true);
    try {
      const [messages, given] = await Promise.all([
        api<StoredMessage[]>(`/me/agent/sessions/${id}/messages`),
        api<Feedback[]>("/me/feedback").catch(() => [] as Feedback[]),
      ]);
      setFeedback(new Map(given.filter((f) => f.message_id).map((f) => [f.message_id!, f])));
      setTurns(toTurns(messages));
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Could not load the conversation.");
    } finally {
      setLoadingTurns(false);
    }
  }, []);

  function patch(key: string, change: Partial<Turn> | ((turn: Turn) => Partial<Turn>)) {
    setTurns((all) =>
      all.map((turn) =>
        turn.key === key ? { ...turn, ...(typeof change === "function" ? change(turn) : change) } : turn,
      ),
    );
  }

  async function run(chatId: number, turn: Turn) {
    const abort = new AbortController();
    controller.current = abort;
    let finished = false;
    try {
      await stream(
        `/me/agent/sessions/${chatId}/stream`,
        { message: turn.text, client_message_id: turn.clientId },
        ({ event, data }) => {
          if (event === "step") patch(turn.key, (t) => ({ steps: [...t.steps, data as Step] }));
          if (event === "reply") {
            finished = true;
            patch(turn.key, { reply: data as AgentReply, waiting: false, error: undefined });
          }
          if (event === "error") {
            finished = true;
            patch(turn.key, { error: (data as { detail: string }).detail, waiting: false });
          }
        },
        abort.signal,
      );
      if (!finished) {
        patch(turn.key, {
          error: "The connection closed before the answer arrived. Try again: nothing will run twice.",
        });
      }
    } catch (caught) {
      const message =
        caught instanceof DOMException && caught.name === "AbortError"
          ? "Stopped waiting. The assistant may still finish this answer: reload the conversation to see it, or try again."
          : caught instanceof ApiError
            ? caught.message
            : "Something went wrong. Try again: nothing will run twice.";
      patch(turn.key, { error: message });
    } finally {
      patch(turn.key, { waiting: false });
      controller.current = null;
      loadChats(); // a first message gives the conversation its title
    }
  }

  async function onSend(event: React.FormEvent) {
    event.preventDefault();
    const message = text.trim();
    if (!message || busy) return;
    setError(null);
    let chatId = active;
    if (chatId === null) {
      try {
        const chat = await api<Conversation>("/me/agent/sessions", { method: "POST" });
        chatId = chat.id;
        setActive(chat.id);
        setChats((all) => [chat, ...(all ?? [])]);
      } catch (caught) {
        setError(caught instanceof ApiError ? caught.message : "Could not start a conversation.");
        return;
      }
    }
    const turn: Turn = { key: newMessageId(), text: message, clientId: newMessageId(), steps: [], waiting: true };
    setTurns((all) => [...all, turn]);
    setText("");
    await run(chatId, turn);
  }

  function retry(turn: Turn) {
    if (active === null || busy) return;
    patch(turn.key, { waiting: true, error: undefined });
    void run(active, { ...turn, steps: [] });
  }

  async function remove(id: number) {
    if (!window.confirm("Delete this conversation?")) return;
    try {
      await api(`/me/agent/sessions/${id}`, { method: "DELETE" });
      setChats((all) => (all ?? []).filter((chat) => chat.id !== id));
      if (active === id) {
        setActive(null);
        setTurns([]);
      }
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Could not delete the conversation.");
    }
  }

  return (
    <div className="chat-layout">
      <aside aria-label="Conversations">
        <button
          type="button"
          className="secondary"
          id="new-conversation"
          disabled={busy}
          onClick={() => {
            setActive(null);
            setTurns([]);
          }}
        >
          New conversation
        </button>
        {chats === null ? (
          <Loading />
        ) : (
          <ul className="conversations">
            {chats.map((chat) => (
              <li key={chat.id} className="row conversation">
                <button
                  type="button"
                  aria-current={chat.id === active}
                  disabled={busy}
                  onClick={() => open(chat.id)}
                >
                  {chat.title ?? "New conversation"}
                </button>
                <button
                  type="button"
                  className="danger"
                  aria-label={`Delete conversation ${chat.title ?? chat.id}`}
                  disabled={busy}
                  onClick={() => remove(chat.id)}
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
        )}
      </aside>

      <section aria-label="Conversation">
        {error && <ErrorMessage message={error} />}
        {loadingTurns ? (
          <Loading />
        ) : turns.length === 0 ? (
          <Empty>
            <p>Ask about jobs, your profile or your saved jobs. For example:</p>
            <ul>
              <li>Find remote Python jobs for juniors</li>
              <li>Which of my saved jobs fits me best, and what am I missing?</li>
              <li>Save the first one</li>
              <li>Remember that I don&apos;t want to relocate</li>
            </ul>
            <p className="hint">
              Your message, a short version of your profile, relevant memories and tool results
              are sent to the AI provider. The assistant only saves, dismisses or remembers
              things when you ask, and every change it made is listed under its answer.
            </p>
          </Empty>
        ) : (
          <ol className="messages" aria-live="polite">
            {turns.map((turn) => (
              <TurnView
                key={turn.key}
                turn={turn}
                onRetry={turn.clientId && !turn.waiting ? () => retry(turn) : undefined}
                feedback={turn.reply?.message_id ? feedback.get(turn.reply.message_id) : null}
              />
            ))}
          </ol>
        )}
        {active !== null && turns.some((t) => t.error && !t.waiting) && (
          <p>
            <button type="button" className="link-button" disabled={busy} onClick={() => open(active)}>
              Reload conversation
            </button>
          </p>
        )}
        <form onSubmit={onSend}>
          <label htmlFor="message">Message</label>
          <textarea
            id="message"
            rows={3}
            maxLength={2000}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                e.currentTarget.form?.requestSubmit();
              }
            }}
          />
          <p className="hint">Enter sends, Shift+Enter starts a new line.</p>
          <div className="row">
            <button type="submit" disabled={busy || !text.trim()}>
              Send
            </button>
            {busy && (
              <button type="button" className="secondary" onClick={() => controller.current?.abort()}>
                Stop
              </button>
            )}
          </div>
        </form>
      </section>
    </div>
  );
}

export default function AssistantPage() {
  return (
    <>
      <h1>Career assistant</h1>
      <RequireAuth>
        <Assistant />
      </RequireAuth>
    </>
  );
}
