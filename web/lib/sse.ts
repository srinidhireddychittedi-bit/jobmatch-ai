// Reads a Server-Sent Events stream: blocks separated by a blank line, each with an
// "event:" line and "data:" lines. The browser's EventSource can't send a POST body, so the
// assistant's stream is read from fetch() and parsed here.
// Format: https://html.spec.whatwg.org/multipage/server-sent-events.html

export type ServerEvent = { event: string; data: unknown };

/** Splits text into complete events. Returns them and the unfinished rest of the text. */
export function parseEvents(text: string): { events: ServerEvent[]; rest: string } {
  const normalised = text.replace(/\r\n?/g, "\n");
  const blocks = normalised.split("\n\n");
  const rest = blocks.pop() ?? "";
  const events: ServerEvent[] = [];
  for (const block of blocks) {
    let event = "message";
    const data: string[] = [];
    for (const line of block.split("\n")) {
      if (line.startsWith(":")) continue; // a comment, e.g. the keep-alive ": ping"
      const colon = line.indexOf(":");
      const field = colon === -1 ? line : line.slice(0, colon);
      const value = colon === -1 ? "" : line.slice(colon + 1).replace(/^ /, "");
      if (field === "event") event = value;
      else if (field === "data") data.push(value);
    }
    if (data.length === 0) continue;
    try {
      events.push({ event, data: JSON.parse(data.join("\n")) });
    } catch {
      // Not JSON: our server never sends that, so skip it rather than break the stream.
    }
  }
  return { events, rest };
}

/** Feeds a byte stream through the parser, calling onEvent for each complete event. */
export async function readEvents(
  body: ReadableStream<Uint8Array>,
  onEvent: (event: ServerEvent) => void,
): Promise<void> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    const parsed = parseEvents(buffer + decoder.decode(value, { stream: true }));
    buffer = parsed.rest;
    parsed.events.forEach(onEvent);
  }
  parseEvents(buffer + "\n\n").events.forEach(onEvent);
}
