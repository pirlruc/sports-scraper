import assert from "node:assert/strict";
import test from "node:test";

import { clearOperatorKey, getOperatorKey, operatorSession, setOperatorKey } from "../session.ts";
import { ApiProblem, CatalogBusyError, NotFoundError, createApi, isRefused } from "./client.ts";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

const BASE = "http://127.0.0.1:8000";

/** What the fake API answers, by the first rule whose test the address passes. */
const ROUTES: readonly [(url: string) => boolean, unknown, number?][] = [
  [
    (url) => url.includes("/events/facets"),
    { total: 1, missing_coordinates: 0, region: [{ key: "mainland", count: 1 }] },
  ],
  [(url) => url.includes("/events/serra"), { name: "Serra", distances: [], logistics: {} }],
  [
    (url) => url.endsWith("/elevation"),
    {
      samples: [
        [0, 10],
        [1, 40],
      ],
    },
  ],
  [(url) => url.includes("/enrollments"), { items: [] }],
  [
    (url) => url.includes("/geo/municipalities"),
    [{ name: "Sintra", district: "Lisboa", latitude: 38.8, longitude: -9.4 }],
  ],
  [
    (url) => url.endsWith("/health"),
    { database: "ok", adapters: {}, events_total: 1, sources: {} },
  ],
  [
    (url) => url.endsWith("/admin/jobs"),
    {
      items: [
        {
          id: "j1",
          kind: "full",
          source_id: "",
          status: "done",
          error: "",
          created_at: "2026-01-01",
        },
      ],
    },
  ],
  [
    (url) => url.endsWith("/admin/runs"),
    {
      items: [
        {
          id: "r1",
          source_id: "atrp",
          started_at: "2026-01-01",
          status: "ok",
          error_summary: "",
          events_seen: 2,
          events_new: 1,
          errors: [],
        },
      ],
    },
  ],
  [(url) => url.endsWith("/admin/discovery-runs"), { items: [{ id: "d1" }] }],
  [(url) => url.endsWith("/admin/sync"), { job_id: "j2" }],
  [
    (url) => url.endsWith("/admin/submissions"),
    { items: [{ id: "s1", name: "Nova", status: "pending" }] },
  ],
  [(url) => url.endsWith("/approve"), { id: "s1", name: "Nova", status: "approved" }],
  [(url) => url.endsWith("/reject"), { id: "s1", name: "Nova", status: "rejected" }],
  [(url) => url.endsWith("/submissions"), { id: "s1", name: "Nova", status: "pending" }, 201],
  [() => true, { items: [{ id: "1", name: "Serra" }], next_cursor: "", total: 2 }],
];

function urlOf(input: RequestInfo | URL): string {
  return input instanceof Request ? input.url : String(input);
}

/** The fake API, and the last address it was asked for. */
function routed() {
  const seen = { url: "" };
  const api = createApi(BASE, async (input) => {
    seen.url = urlOf(input);
    const [, body, status] =
      ROUTES.find(([matches]) => matches(seen.url)) ?? ROUTES[ROUTES.length - 1];
    return jsonResponse(body, status);
  });
  return { api, seen };
}

const SUBMISSION = {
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
} as const;

test("a page of races sends every filter and reads the cursor", async () => {
  const { api, seen } = routed();
  const page = await api.events({
    region: "mainland",
    event_type: ["road", "trail"],
    weekend: true,
  });
  assert.equal(page.items[0]?.name, "Serra");
  assert.equal(page.nextCursor, null);
  assert.equal(page.total, 2);
  assert.match(seen.url, /event_type=road/);
  assert.match(seen.url, /event_type=trail/);
  assert.match(seen.url, /weekend=true/);
});

test("a page without a total counts its races", async () => {
  const counted = createApi(BASE, async () =>
    jsonResponse({ items: [{ id: "1", name: "Serra" }], next_cursor: "n" }),
  );
  const fallback = await counted.events({});
  assert.equal(fallback.total, 1);
  assert.equal(fallback.nextCursor, "n");
});

test("the deadlines follow every cursor", async () => {
  const asked: (string | null)[] = [];
  const paged = createApi(BASE, async (input) => {
    asked.push(new URL(urlOf(input)).searchParams.get("cursor"));
    return jsonResponse({
      items: [{ id: String(asked.length) }],
      next_cursor: asked.length < 3 ? `c${asked.length}` : null,
    });
  });
  assert.deepEqual(
    (await paged.enrollments()).map((row) => row.id),
    ["1", "2", "3"],
  );
  assert.deepEqual(asked, [null, "c1", "c2"]);
});

test("the public reads return what the API answered", async () => {
  const { api } = routed();
  assert.equal((await api.event("serra")).name, "Serra");
  assert.deepEqual(await api.enrollments(), []);
  assert.equal((await api.municipalities("si"))[0]?.name, "Sintra");
  assert.deepEqual(await api.elevation("d"), [
    [0, 10],
    [1, 40],
  ]);
  assert.equal((await api.facets({})).total, 1);
  assert.equal((await api.health()).database, "ok");
  assert.equal((await api.createSubmission(SUBMISSION)).id, "s1");
});

test("the operator reads and actions return what the API answered", async () => {
  const { api } = routed();
  assert.equal((await api.adminJobs("k"))[0]?.id, "j1");
  assert.equal((await api.adminRuns("k"))[0]?.id, "r1");
  assert.equal((await api.discoveryRuns("k"))[0]?.id, "d1");
  assert.equal(await api.triggerSync("k"), "j2");
  assert.equal(await api.triggerSync("k", "atrp"), "j2");
  assert.equal((await api.adminSubmissions("k"))[0]?.id, "s1");
  assert.equal((await api.approveSubmission("k", "s1")).status, "approved");
  assert.equal((await api.rejectSubmission("k", "s1")).status, "rejected");
});

test("a failed public read rejects, and a missing race says so", async () => {
  const failing = createApi(BASE, async () => jsonResponse({ code: "no" }, 500));
  const missing = createApi(BASE, async () => jsonResponse({ code: "not_found" }, 404));
  await assert.rejects(() => missing.event("x"), NotFoundError);
  const calls = [
    () => failing.events({}),
    () => failing.event("x"),
    () => failing.enrollments(),
    () => failing.municipalities("si"),
    () => failing.elevation("d"),
    () => failing.facets({}),
    () => failing.health(),
    () => failing.createSubmission(SUBMISSION),
  ];
  for (const call of calls) {
    await assert.rejects(call);
  }
});

test("a failed operator call rejects with the code and the status", async () => {
  const failing = createApi(BASE, async () => jsonResponse({ code: "no" }, 500));
  const named = (error: unknown) =>
    error instanceof ApiProblem && error.code === "no" && error.status === 500 && !isRefused(error);
  const calls = [
    () => failing.adminJobs("k"),
    () => failing.adminRuns("k"),
    () => failing.discoveryRuns("k"),
    () => failing.triggerSync("k"),
    () => failing.adminSubmissions("k"),
    () => failing.approveSubmission("k", "s1"),
    () => failing.rejectSubmission("k", "s1"),
  ];
  for (const call of calls) {
    await assert.rejects(call, named);
  }
});

test("a 401 to an operator call forgets the key, once, in the client", async () => {
  setOperatorKey("wrong");
  const refused = createApi(BASE, async () => jsonResponse({ code: "unauthorized" }, 401));
  await assert.rejects(
    () => refused.adminJobs("wrong"),
    (error: unknown) => isRefused(error),
  );
  assert.equal(getOperatorKey(), "");
  assert.equal(operatorSession().refused, true);
});

test("a late 401 for a replaced key leaves the new key alone", async () => {
  setOperatorKey("old");
  const late = createApi(BASE, async () => {
    setOperatorKey("new");
    return jsonResponse({ code: "unauthorized" }, 401);
  });
  await assert.rejects(
    () => late.adminJobs("old"),
    (error: unknown) => isRefused(error),
  );
  assert.equal(getOperatorKey(), "new");
  assert.equal(operatorSession().refused, false);
  clearOperatorKey();
});

test("a 403 is refused but keeps the key", async () => {
  setOperatorKey("limited");
  const forbidden = createApi(BASE, async () => jsonResponse({ code: "forbidden" }, 403));
  await assert.rejects(
    () => forbidden.adminJobs("limited"),
    (error: unknown) => isRefused(error),
  );
  assert.equal(getOperatorKey(), "limited");
  clearOperatorKey();
});

test("a 401 to a public call leaves the operator key alone", async () => {
  setOperatorKey("good");
  const odd = createApi(BASE, async () => jsonResponse({ code: "unauthorized" }, 401));
  await assert.rejects(() => odd.health());
  assert.equal(getOperatorKey(), "good");
  clearOperatorKey();
});

test("a merge tells a running crawl from any other refusal", async () => {
  const sent: string[] = [];
  const good = createApi("http://127.0.0.1:8000", async (input) => {
    const request = input instanceof Request ? input : new Request(input);
    sent.push(`${request.method} ${new URL(request.url).pathname} ${await request.text()}`);
    return request.method === "GET"
      ? jsonResponse({ items: [] })
      : request.url.endsWith("dismiss")
        ? new Response(null, { status: 204 })
        : jsonResponse({ event_id: "a" });
  });
  assert.deepEqual(await good.mergeSuggestions("k"), []);
  await good.mergeEvents("k", "a", "b");
  await good.dismissSuggestion("k", "a", "b");
  assert.deepEqual(sent, [
    "GET /api/v1/admin/merge-suggestions ",
    'POST /api/v1/admin/events/merge {"keep_id":"a","duplicate_id":"b"}',
    'POST /api/v1/admin/merge-suggestions/dismiss {"first_id":"a","second_id":"b"}',
  ]);
  const refusing = (code: string) =>
    createApi("http://127.0.0.1:8000", async () => jsonResponse({ code }, 409));
  await assert.rejects(() => refusing("catalog_busy").mergeEvents("k", "a", "b"), CatalogBusyError);
  await assert.rejects(
    () => refusing("duplicate_event").mergeEvents("k", "a", "b"),
    (error) => !(error instanceof CatalogBusyError),
  );
  await assert.rejects(() => refusing("no").mergeSuggestions("k"));
  await assert.rejects(() => refusing("no").dismissSuggestion("k", "a", "b"));
});

test("the review list asks for a long page and fails loudly", async () => {
  const asked: string[] = [];
  const good = createApi("http://127.0.0.1:8000", async (input) => {
    const request = input instanceof Request ? input : new Request(input);
    asked.push(
      `${new URL(request.url).pathname}${new URL(request.url).search} ${request.headers.get("X-API-Key") ?? ""}`,
    );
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
    sent.push(
      `${request.method} ${new URL(request.url).pathname} ${request.headers.get("content-type") ?? ""} ${await request.text()}`,
    );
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
  const refusing = createApi("http://127.0.0.1:8000", async () =>
    jsonResponse({ code: "event_busy" }, 409),
  );
  const busy = (error: unknown) => error instanceof ApiProblem && error.code === "event_busy";
  await assert.rejects(() => refusing.capabilities("k"), busy);
  await assert.rejects(() => refusing.editableEvent("k", "a"), busy);
  await assert.rejects(() => refusing.editEvent("k", "a", {}), busy);
  await assert.rejects(() => refusing.analyseEvent("k", "a", null), busy);
  const odd = createApi("http://127.0.0.1:8000", async () => jsonResponse({ detail: [] }, 422));
  await assert.rejects(
    () => odd.editEvent("k", "a", {}),
    (error) => error instanceof ApiProblem && error.code === "",
  );
});

test("a pre-fill sends the address and passes the refusal code on", async () => {
  const sent: string[] = [];
  const good = createApi("http://127.0.0.1:8000", async (input) => {
    const request = input instanceof Request ? input : new Request(input);
    sent.push(`${request.method} ${new URL(request.url).pathname} ${await request.text()}`);
    return jsonResponse({ name: "Trail", start_date: "2027-03-14", read_by: "rules" });
  });
  assert.equal((await good.prefillSubmission("https://example.invalid/prova")).name, "Trail");
  assert.deepEqual(sent, [
    'POST /api/v1/submissions/prefill {"url":"https://example.invalid/prova"}',
  ]);
  const refused = createApi("http://127.0.0.1:8000", async () =>
    jsonResponse({ code: "no_race" }, 422),
  );
  await assert.rejects(
    () => refused.prefillSubmission("https://example.invalid"),
    (error: unknown) => error instanceof ApiProblem && error.code === "no_race",
  );
});
