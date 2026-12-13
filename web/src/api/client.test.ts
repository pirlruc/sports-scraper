import assert from "node:assert/strict";
import test from "node:test";

import { createApi } from "./client.ts";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}

test("client reads events and rejects an error response", async () => {
  const api = createApi("http://127.0.0.1:8000", async (input) => {
    const url = input instanceof Request ? input.url : String(input);
    if (url.includes("/events/serra")) {
      return jsonResponse({ name: "Serra", distances: [], logistics: {}, historical_stats: [] });
    }
    if (url.endsWith("/enrollments")) {
      return jsonResponse({ items: [] });
    }
    if (url.endsWith("/tracked")) {
      return jsonResponse({ id: "1" }, 201);
    }
    return jsonResponse({ items: [{ id: "1", name: "Serra" }] });
  });
  assert.equal((await api.events({ region: "mainland" }))[0]?.name, "Serra");
  assert.equal((await api.event("serra")).name, "Serra");
  assert.deepEqual(await api.enrollments(), []);
  assert.equal((await api.createTracked("key", "Ana")).id, "1");
  const failing = createApi("http://127.0.0.1:8000", async () => jsonResponse({ code: "no" }, 500));
  await assert.rejects(() => failing.events({}));
  await assert.rejects(() => failing.event("x"));
  await assert.rejects(() => failing.enrollments());
  await assert.rejects(() => failing.createTracked("k", "n"));
});
