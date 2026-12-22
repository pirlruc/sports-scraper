import assert from "node:assert/strict";
import test from "node:test";

import { ApiProblem, CatalogBusyError, NotFoundError, createApi } from "./client.ts";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}

test("client reads catalog, ops, and submission endpoints and rejects errors", async () => {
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
    if (url.includes("/enrollments")) {
      return jsonResponse({ items: [] });
    }
    if (url.includes("/geo/municipalities")) {
      return jsonResponse([{ name: "Sintra", district: "Lisboa", latitude: 38.8, longitude: -9.4 }]);
    }
    if (url.endsWith("/health")) {
      return jsonResponse({ database: "ok", adapters: {}, events_total: 1, sources: {} });
    }
    if (url.endsWith("/admin/jobs")) {
      return jsonResponse({ items: [{ id: "j1", kind: "full", source_id: "", status: "done", error: "", created_at: "2026-01-01" }] });
    }
    if (url.endsWith("/admin/runs")) {
      return jsonResponse({ items: [{ id: "r1", source_id: "atrp", started_at: "2026-01-01", status: "ok", error_summary: "", events_seen: 2, events_new: 1, errors: [] }] });
    }
    if (url.endsWith("/admin/discovery-runs")) {
      return jsonResponse({ items: [{ id: "d1" }] });
    }
    if (url.endsWith("/admin/sync")) {
      return jsonResponse({ job_id: "j2" });
    }
    if (url.endsWith("/admin/submissions")) {
      return jsonResponse({ items: [{ id: "s1", name: "Nova", status: "pending" }] });
    }
    if (url.endsWith("/approve")) {
      return jsonResponse({ id: "s1", name: "Nova", status: "approved" });
    }
    if (url.endsWith("/reject")) {
      return jsonResponse({ id: "s1", name: "Nova", status: "rejected" });
    }
    if (url.endsWith("/submissions")) {
      return jsonResponse({ id: "s1", name: "Nova", status: "pending" }, 201);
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
  const asked: (string | null)[] = [];
  const paged = createApi("http://127.0.0.1:8000", async (input) => {
    asked.push(new URL(input instanceof Request ? input.url : String(input)).searchParams.get("cursor"));
    return jsonResponse({ items: [{ id: String(asked.length) }], next_cursor: asked.length < 3 ? `c${asked.length}` : null });
  });
  assert.deepEqual((await paged.enrollments()).map((row) => row.id), ["1", "2", "3"]);
  assert.deepEqual(asked, [null, "c1", "c2"]);
  assert.equal((await api.municipalities("si"))[0]?.name, "Sintra");
  assert.deepEqual(await api.elevation("d"), [[0, 10], [1, 40]]);
  assert.equal((await api.facets({})).total, 1);
  assert.equal((await api.health()).database, "ok");
  assert.equal((await api.adminJobs("k"))[0]?.id, "j1");
  assert.equal((await api.adminRuns("k"))[0]?.id, "r1");
  assert.equal((await api.discoveryRuns("k"))[0]?.id, "d1");
  assert.equal(await api.triggerSync("k"), "j2");
  assert.equal(await api.triggerSync("k", "atrp"), "j2");
  assert.equal((await api.adminSubmissions("k"))[0]?.id, "s1");
  assert.equal((await api.approveSubmission("k", "s1")).status, "approved");
  assert.equal((await api.rejectSubmission("k", "s1")).status, "rejected");
  const subPayload = {
    name: "Nova",
    start_date: "2026-09-20",
    event_type: "trail",
    sub_discipline: "",
    region: "mainland",
    district: "Lisboa",
    municipality: "Sintra",
    official_url: "",
    registration_url: "",
    regulamento_url: "",
    guia_do_atleta_url: "",
    organizer_name: "",
    notes: "",
  };
  assert.equal((await api.createSubmission(subPayload)).id, "s1");

  const failing = createApi("http://127.0.0.1:8000", async () => jsonResponse({ code: "no" }, 500));
  await assert.rejects(() => failing.events({}));
  await assert.rejects(() => failing.event("x"));
  const missing = createApi("http://127.0.0.1:8000", async () => jsonResponse({ code: "not_found" }, 404));
  await assert.rejects(() => missing.event("x"), NotFoundError);
  await assert.rejects(() => failing.enrollments());
  await assert.rejects(() => failing.municipalities("si"));
  await assert.rejects(() => failing.elevation("d"));
  await assert.rejects(() => failing.facets({}));
  await assert.rejects(() => failing.health());
  await assert.rejects(() => failing.adminJobs("k"));
  await assert.rejects(() => failing.adminRuns("k"));
  await assert.rejects(() => failing.discoveryRuns("k"));
  await assert.rejects(() => failing.triggerSync("k"));
  await assert.rejects(() => failing.adminSubmissions("k"));
  await assert.rejects(() => failing.approveSubmission("k", "s1"));
  await assert.rejects(() => failing.rejectSubmission("k", "s1"));
  await assert.rejects(() => failing.createSubmission(subPayload));
});

test("a merge tells a running crawl from any other refusal", async () => {
  const sent: string[] = [];
  const good = createApi("http://127.0.0.1:8000", async (input) => {
    const request = input instanceof Request ? input : new Request(input);
    sent.push(`${request.method} ${new URL(request.url).pathname} ${await request.text()}`);
    return request.method === "GET" ? jsonResponse({ items: [] }) : request.url.endsWith("dismiss") ? new Response(null, { status: 204 }) : jsonResponse({ event_id: "a" });
  });
  assert.deepEqual(await good.mergeSuggestions("k"), []);
  await good.mergeEvents("k", "a", "b");
  await good.dismissSuggestion("k", "a", "b");
  assert.deepEqual(sent, [
    "GET /api/v1/admin/merge-suggestions ",
    'POST /api/v1/admin/events/merge {"keep_id":"a","duplicate_id":"b"}',
    'POST /api/v1/admin/merge-suggestions/dismiss {"first_id":"a","second_id":"b"}',
  ]);
  const refusing = (code: string) => createApi("http://127.0.0.1:8000", async () => jsonResponse({ code }, 409));
  await assert.rejects(() => refusing("catalog_busy").mergeEvents("k", "a", "b"), CatalogBusyError);
  await assert.rejects(() => refusing("duplicate_event").mergeEvents("k", "a", "b"), (error) => !(error instanceof CatalogBusyError));
  await assert.rejects(() => refusing("no").mergeSuggestions("k"));
  await assert.rejects(() => refusing("no").dismissSuggestion("k", "a", "b"));
});

test("the review list asks for a long page and fails loudly", async () => {
  const asked: string[] = [];
  const good = createApi("http://127.0.0.1:8000", async (input) => {
    const request = input instanceof Request ? input : new Request(input);
    asked.push(`${new URL(request.url).pathname}${new URL(request.url).search} ${request.headers.get("X-API-Key") ?? ""}`);
    return jsonResponse({ items: [], total: 0 });
  });
  assert.deepEqual(await good.reviewList("k"), { items: [], total: 0 });
  assert.deepEqual(asked, ["/api/v1/admin/review?limit=200 k"]);
  const failing = createApi("http://127.0.0.1:8000", async () => jsonResponse({ code: "no" }, 401));
  await assert.rejects(() => failing.reviewList("k"));
});

test("edits and analyses send what the operator chose, and name a refusal", async () => {
  const sent: string[] = [];
  const good = createApi("http://127.0.0.1:8000", async (input) => {
    const request = input as Request;
    sent.push(`${request.method} ${new URL(request.url).pathname} ${request.headers.get("content-type") ?? ""} ${await request.text()}`);
    return jsonResponse({ analysis: true });
  });
  assert.deepEqual(await good.capabilities("k"), { analysis: true });
  await good.editableEvent("k", "a");
  await good.editEvent("k", "a", { facts: { name: "Outra" } });
  await good.analyseEvent("k", "a", new File(["%PDF-1"], "r.pdf"));
  await good.analyseEvent("k", "a", null);
  assert.deepEqual(sent, [
    "GET /api/v1/admin/capabilities  ",
    "GET /api/v1/admin/events/a  ",
    'PATCH /api/v1/admin/events/a application/json {"facts":{"name":"Outra"}}',
    "POST /api/v1/admin/events/a/analysis application/pdf %PDF-1",
    "POST /api/v1/admin/events/a/analysis  ",
  ]);
  const refusing = createApi("http://127.0.0.1:8000", async () => jsonResponse({ code: "event_busy" }, 409));
  const busy = (error: unknown) => error instanceof ApiProblem && error.code === "event_busy";
  await assert.rejects(() => refusing.capabilities("k"), busy);
  await assert.rejects(() => refusing.editableEvent("k", "a"), busy);
  await assert.rejects(() => refusing.editEvent("k", "a", {}), busy);
  await assert.rejects(() => refusing.analyseEvent("k", "a", null), busy);
  const odd = createApi("http://127.0.0.1:8000", async () => jsonResponse({ detail: [] }, 422));
  await assert.rejects(() => odd.editEvent("k", "a", {}), (error) => error instanceof ApiProblem && error.code === "");
});

test("a pre-fill sends the address and passes the refusal code on", async () => {
  const sent: string[] = [];
  const good = createApi("http://127.0.0.1:8000", async (input) => {
    const request = input instanceof Request ? input : new Request(input);
    sent.push(`${request.method} ${new URL(request.url).pathname} ${await request.text()}`);
    return jsonResponse({ name: "Trail", start_date: "2027-03-14", read_by: "rules" });
  });
  assert.equal((await good.prefillSubmission("https://example.invalid/prova")).name, "Trail");
  assert.deepEqual(sent, ['POST /api/v1/submissions/prefill {"url":"https://example.invalid/prova"}']);
  const refused = createApi("http://127.0.0.1:8000", async () => jsonResponse({ code: "no_race" }, 422));
  await assert.rejects(() => refused.prefillSubmission("https://example.invalid"), (error: unknown) => error instanceof ApiProblem && error.code === "no_race");
});
