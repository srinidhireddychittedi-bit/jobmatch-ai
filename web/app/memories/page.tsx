"use client";

import { useState } from "react";

import { RequireAuth } from "@/components/RequireAuth";
import { Empty, ErrorMessage, Loading } from "@/components/Status";
import { api, ApiError } from "@/lib/api";
import { date } from "@/lib/format";
import type { Memory } from "@/lib/types";
import { useApi } from "@/lib/useApi";

function MemoryItem({
  memory,
  onSaved,
  onDeleted,
}: {
  memory: Memory;
  onSaved: (memory: Memory) => void;
  onDeleted: (id: number) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [content, setContent] = useState(memory.content);
  const [kind, setKind] = useState(memory.kind);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onSaved(
        await api<Memory>(`/me/memories/${memory.id}`, {
          method: "PUT",
          json: { content: content.trim(), kind },
        }),
      );
      setEditing(false);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The memory could not be saved.");
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!window.confirm("Delete this memory?")) return;
    try {
      await api(`/me/memories/${memory.id}`, { method: "DELETE" });
      onDeleted(memory.id);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The memory could not be deleted.");
    }
  }

  return (
    <li className="card">
      {editing ? (
        <form onSubmit={save}>
          <div className="field">
            <label htmlFor={`memory-${memory.id}`}>Memory</label>
            <textarea
              id={`memory-${memory.id}`}
              value={content}
              minLength={3}
              maxLength={300}
              required
              onChange={(e) => setContent(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor={`kind-${memory.id}`}>Kind</label>
            <select
              id={`kind-${memory.id}`}
              value={kind}
              onChange={(e) => setKind(e.target.value as Memory["kind"])}
            >
              <option value="preference">Preference</option>
              <option value="fact">Fact about you</option>
            </select>
          </div>
          <div className="row">
            <button type="submit" disabled={busy}>
              Save
            </button>
            <button type="button" className="secondary" onClick={() => setEditing(false)}>
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <>
          <p style={{ margin: "0 0 0.25rem" }}>{memory.content}</p>
          <p className="hint">
            {memory.kind === "preference" ? "Preference" : "Fact"} · remembered{" "}
            {date(memory.created_at)}
          </p>
          <div className="row">
            <button type="button" className="secondary" onClick={() => setEditing(true)}>
              Edit<span className="visually-hidden"> memory: {memory.content}</span>
            </button>
            <button type="button" className="danger" onClick={remove}>
              Delete<span className="visually-hidden"> memory: {memory.content}</span>
            </button>
          </div>
        </>
      )}
      {error && <ErrorMessage message={error} />}
    </li>
  );
}

function MemoryList() {
  const { data: memories, error: loadError, reload, setData } = useApi<Memory[]>("/me/memories");
  const [error, setError] = useState<string | null>(null);

  async function forgetAll() {
    if (!window.confirm("Delete every memory? This can't be undone.")) return;
    try {
      await api("/me/memories", { method: "DELETE" });
      setData(() => []);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The memories could not be deleted.");
    }
  }

  if (loadError) return <ErrorMessage message={loadError} onRetry={reload} />;
  if (!memories) return <Loading />;

  return (
    <>
      <p className="hint">
        The assistant remembers things only when you ask it to (&ldquo;remember that I don&apos;t
        want to relocate&rdquo;). It reads relevant memories when it answers you. Unlike your
        settings, memories are notes in your words: they guide the assistant but don&apos;t
        filter search results.
      </p>
      {error && <ErrorMessage message={error} />}
      {memories.length === 0 ? (
        <Empty>No memories yet.</Empty>
      ) : (
        <>
          <ul className="cards">
            {memories.map((memory) => (
              <MemoryItem
                key={memory.id}
                memory={memory}
                onSaved={(next) => setData((all) => all.map((m) => (m.id === next.id ? next : m)))}
                onDeleted={(id) => setData((all) => all.filter((m) => m.id !== id))}
              />
            ))}
          </ul>
          <button type="button" className="danger" onClick={forgetAll}>
            Delete all memories
          </button>
        </>
      )}
    </>
  );
}

export default function MemoriesPage() {
  return (
    <>
      <h1>Memories</h1>
      <RequireAuth>
        <MemoryList />
      </RequireAuth>
    </>
  );
}
