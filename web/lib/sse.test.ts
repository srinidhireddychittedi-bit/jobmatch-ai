import assert from "node:assert/strict";
import { test } from "node:test";

import { parseEvents, readEvents, type ServerEvent } from "./sse.ts";

test("complete events are parsed and an unfinished one is kept for later", () => {
  const text = 'event: step\ndata: {"tool":"search_jobs"}\n\nevent: reply\ndata: {"te';
  const { events, rest } = parseEvents(text);
  assert.deepEqual(events, [{ event: "step", data: { tool: "search_jobs" } }]);
  assert.equal(rest, 'event: reply\ndata: {"te');
});

test("keep-alive comments, CRLF line endings and multi-line data are handled", () => {
  const text = ': ping\r\n\r\nevent: reply\r\ndata: {"a":\r\ndata: 1}\r\n\r\n';
  assert.deepEqual(parseEvents(text).events, [{ event: "reply", data: { a: 1 } }]);
});

test("an event that is not JSON is skipped instead of breaking the stream", () => {
  const text = "data: hello\n\nevent: error\ndata: {\"detail\":\"x\"}\n\n";
  assert.deepEqual(parseEvents(text).events, [{ event: "error", data: { detail: "x" } }]);
});

test("events split across network chunks are put back together", async () => {
  const chunks = ['event: st', 'ep\ndata: {"n":1}\n', '\nevent: reply\ndata: {"n":2}'];
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      chunks.forEach((chunk) => controller.enqueue(encoder.encode(chunk)));
      controller.close();
    },
  });
  const seen: ServerEvent[] = [];
  await readEvents(body, (event) => seen.push(event));
  assert.deepEqual(seen, [
    { event: "step", data: { n: 1 } },
    { event: "reply", data: { n: 2 } },
  ]);
});
