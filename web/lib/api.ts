// The one place that talks to the backend. Every request goes to /api/* on this app, which
// forwards it to FastAPI (next.config.ts). The session cookie is httpOnly: this code never
// sees the token, the browser attaches it.

import { readEvents, type ServerEvent } from "./sse";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

/** Says what went wrong in plain words; never a stack trace or a server internal. */
export async function errorMessage(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail) && body.detail.length > 0) {
      return body.detail
        .map((item: { loc?: unknown[]; msg?: string }) => {
          const field = item.loc?.filter((part) => part !== "body").join(" ");
          const text = (item.msg ?? "is not valid").replace(/^Value error, /, "");
          return field ? `${field}: ${text}` : text;
        })
        .join("; ");
    }
  } catch {
    // not JSON
  }
  return friendlyStatus(response.status);
}

export function friendlyStatus(status: number): string {
  if (status === 401) return "Please sign in.";
  if (status === 403) return "This request was refused.";
  if (status === 404) return "Not found.";
  if (status === 413) return "The file is too large.";
  if (status === 429) return "Too many attempts. Please wait a little and try again.";
  if (status >= 500) return "The server had a problem. Please try again in a moment.";
  return `The request failed (${status}).`;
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
  if (!response.ok) throw new ApiError(response.status, await errorMessage(response));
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
    throw new ApiError(response.status, await errorMessage(response));
  }
  await readEvents(response.body, onEvent);
}

/** A random id for a message, so a retried request is recognised and not run twice. */
export function newMessageId(): string {
  return crypto.randomUUID().replaceAll("-", "");
}
