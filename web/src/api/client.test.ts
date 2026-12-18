import assert from "node:assert/strict";
import test from "node:test";

import { createApi } from "./client.ts";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}

test("client reads events and rejects an error response", async () => {
  let seen = "";
  const api = createApi("http://127.0.0.1:8000", async (input) => {
    const url = input instanceof Request ? input.url : String(input);
    seen = url;
    if (url.includes("/events/facets")) {
      return jsonResponse({ total: 1, missing_coordinates: 0, region: [{ key: "mainland", count: 1 }] });
    }
    if (url.includes("/events/serra")) {
      return jsonResponse({ name: "Serra", distances: [], logistics: {} });
    }
    if (url.endsWith("/elevation")) {
      return jsonResponse({ samples: [[0, 10], [1, 40]] });
    }
    if (url.endsWith("/enrollments")) {
      return jsonResponse({ items: [] });
    }
    if (url.includes("/geo/municipalities")) {
      return jsonResponse([{ name: "Sintra", district: "Lisboa", latitude: 38.8, longitude: -9.4 }]);
    }
    return jsonResponse({ items: [{ id: "1", name: "Serra" }], next_cursor: "", total: 2 });
  });
  const page = await api.events({ region: "mainland", event_type: ["road", "trail"], weekend: true });
  assert.equal(page.items[0]?.name, "Serra");
  assert.equal(page.nextCursor, null);
  assert.equal(page.total, 2);
  assert.match(seen, /event_type=road/);
  assert.match(seen, /event_type=trail/);
  assert.match(seen, /weekend=true/);
  const counted = createApi("http://127.0.0.1:8000", async () => jsonResponse({
    items: [{ id: "1", name: "Serra" }],
    next_cursor: "n",
  }));
  const fallback = await counted.events({});
  assert.equal(fallback.total, 1);
  assert.equal(fallback.nextCursor, "n");
  assert.equal((await api.event("serra")).name, "Serra");
  assert.deepEqual(await api.enrollments(), []);
  assert.equal((await api.municipalities("si"))[0]?.name, "Sintra");
  assert.deepEqual(await api.elevation("d"), [[0, 10], [1, 40]]);
  assert.equal((await api.facets({})).total, 1);
  const failing = createApi("http://127.0.0.1:8000", async () => jsonResponse({ code: "no" }, 500));
  await assert.rejects(() => failing.events({}));
  await assert.rejects(() => failing.event("x"));
  await assert.rejects(() => failing.enrollments());
  await assert.rejects(() => failing.municipalities("si"));
  await assert.rejects(() => failing.elevation("d"));
  await assert.rejects(() => failing.facets({}));
});
