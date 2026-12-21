// The one place that talks to the backend. Every request goes to /api/* on this app, which
// forwards it to FastAPI (next.config.ts). The session cookie is httpOnly: this code never
// sees the token, the browser attaches it.

import { readEvents, type ServerEvent } from "./sse";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    /** The backend's stable error code, e.g. "rate_limited" (docs/security.md). */
    public code: string = "",
  ) {
    super(message);
  }
}

/** Sent on window when the backend says the session is gone; AuthProvider listens. */
export const SIGNED_OUT_EVENT = "jobmatch:signed-out";

/** Reads the backend's error: {"detail": "...", "code": "..."}. Never a stack trace. */
export async function readError(response: Response): Promise<ApiError> {
  let detail = "";
  let code = "";
  try {
    const body = await response.json();
    if (typeof body.detail === "string") detail = body.detail;
    if (typeof body.code === "string") code = body.code;
  } catch {
    // not JSON, e.g. a proxy's own error page
  }
  return new ApiError(response.status, detail || friendlyStatus(response.status), code);
}

export async function errorMessage(response: Response): Promise<string> {
  return (await readError(response)).message;
}

export function friendlyStatus(status: number): string {
  if (status === 401) return "Please sign in.";
  if (status === 403) return "This request was refused.";
  if (status === 404) return "Not found.";
  if (status === 413) return "This is too large to send.";
  if (status === 429) return "Too many attempts. Please wait a little and try again.";
  if (status === 502 || status === 503 || status === 504) {
    return "The server isn't reachable right now. Please try again in a moment.";
  }
  if (status >= 500) return "The server had a problem. Please try again in a moment.";
  return `The request failed (${status}).`;
}

/** A sign-in that ended (expired, or signed out elsewhere) while the page was open. */
function noticeSignOut(path: string, error: ApiError): void {
  const ended = error.code === "session_expired" || error.code === "not_signed_in";
  if (error.status === 401 && ended && !path.startsWith("/auth/") && typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent(SIGNED_OUT_EVENT, { detail: error.code }));
  }
}

type Options = { method?: string; json?: unknown; form?: FormData; signal?: AbortSignal };

async function send(path: string, options: Options): Promise<Response> {
  const headers: Record<string, string> = { Accept: "application/json" };
  let body: BodyInit | undefined;
  if (options.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.json);
  } else if (options.form) {
    body = options.form; // the browser sets the multipart boundary
  }
  try {
    return await fetch(`/api${path}`, {
      method: options.method ?? "GET",
      headers,
      body,
      credentials: "same-origin",
      signal: options.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "Can't reach the server. Check your connection and try again.");
  }
}

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const response = await send(path, options);
  if (!response.ok) {
    const error = await readError(response);
    noticeSignOut(path, error);
    throw error;
  }
  return response.status === 204 ? (undefined as T) : ((await response.json()) as T);
}

/** POST and read the answer as Server-Sent Events, one call of onEvent per event. */
export async function stream(
  path: string,
  json: unknown,
  onEvent: (event: ServerEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const response = await send(path, { method: "POST", json, signal });
  if (!response.ok || !response.body) {
    const error = await readError(response);
    noticeSignOut(path, error);
    throw error;
  }
  await readEvents(response.body, onEvent);
}

/** A random id for a message, so a retried request is recognised and not run twice.
 * getRandomValues, unlike randomUUID, also works on plain http other than localhost. */
export function newMessageId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}
