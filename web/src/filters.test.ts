import assert from "node:assert/strict";
import test from "node:test";
import * as fc from "fast-check";

import {
  emptyFilters,
  fromSearchParams,
  icsHref,
  pageLimit,
  parseSort,
  subscribeHref,
  toEventQuery,
  toSearchParams,
  toggleCode,
  type Filters,
} from "./filters.ts";

test("filter serializer keeps the fields the API understands", async () => {
  const arbitrary = fc.record({
    eventTypes: fc.uniqueArray(
      fc.constantFrom("road", "trail", "walk", "cross_country", "track", "ocr"),
      { maxLength: 4 },
    ),
    distanceBucket: fc.constantFrom("", "10k", "short_trail"),
    minDistanceKm: fc.constantFrom("", "5"),
    maxDistanceKm: fc.constantFrom("", "42"),
    minElevationM: fc.constantFrom("", "100"),
    region: fc.constantFrom("", "mainland", "madeira", "azores"),
    district: fc.constantFrom("", "Lisboa"),
    municipality: fc.constantFrom("", "Sintra"),
    nearLat: fc.constantFrom("", "38.8"),
    nearLon: fc.constantFrom("", "-9.4"),
    radiusKm: fc.constantFrom("", "25"),
    q: fc.constantFrom("", "serra"),
    dateFrom: fc.constantFrom("", "2026-01-01"),
    dateTo: fc.constantFrom("", "2026-12-31"),
    enrollmentStatus: fc.constantFrom("", "open"),
    certification: fc.constantFrom("", "ATRP"),
    circuit: fc.constantFrom("", "Best Trail Series"),
    weekend: fc.boolean(),
    youth: fc.boolean(),
    priceMaxEur: fc.constantFrom("", "15", "0"),
    hasResultsLink: fc.boolean(),
    past: fc.boolean(),
    sort: fc.constantFrom("date", "-date", "distance_km", "price", "name"),
    view: fc.constantFrom("list", "card", "calendar", "map"),
  }) as fc.Arbitrary<Filters>;
  await fc.assert(
    fc.property(arbitrary, (filters) => {
      const parsed = fromSearchParams(toSearchParams(filters));
      assert.deepEqual(
        { ...parsed, eventTypes: [...parsed.eventTypes] },
        { ...filters, eventTypes: [...filters.eventTypes] },
      );
    }),
    { numRuns: 40 },
  );
});

test("ics link keeps the filters and drops the default view", () => {
  const href = icsHref("http://127.0.0.1:8000", { ...emptyFilters, region: "madeira" });
  assert.equal(href, "http://127.0.0.1:8000/api/v1/calendar/events.ics?region=madeira");
  assert.equal(
    icsHref("http://127.0.0.1:8000", emptyFilters),
    "http://127.0.0.1:8000/api/v1/calendar/events.ics",
  );
  const selected = icsHref("http://127.0.0.1:8000", {
    ...emptyFilters,
    eventTypes: ["road", "trail"],
    weekend: true,
    view: "map",
  });
  assert.match(selected, /event_type=road/);
  assert.match(selected, /event_type=trail/);
  assert.match(selected, /weekend=true/);
  assert.doesNotMatch(selected, /view=/);
});

test("event query repeats modalities and omits defaults", () => {
  assert.deepEqual(toEventQuery({ ...emptyFilters, past: true }), {});
  assert.equal(toEventQuery({ ...emptyFilters, eventTypes: ["walk"] }).event_type, "walk");
  assert.deepEqual(toEventQuery({ ...emptyFilters, eventTypes: ["road", "ocr"] }).event_type, [
    "road",
    "ocr",
  ]);
  const query = toEventQuery({
    ...emptyFilters,
    weekend: true,
    youth: true,
    hasResultsLink: true,
    priceMaxEur: "12.5",
    sort: "name",
    minDistanceKm: "0",
    maxDistanceKm: "40",
    minElevationM: "80",
    district: "Lisboa",
    region: "azores",
    dateFrom: "2026-01-01",
    dateTo: "2026-01-31",
    enrollmentStatus: "open",
    certification: "ATRP",
    circuit: "Best Trail Series",
    distanceBucket: "10k",
  });
  assert.equal(query.weekend, true);
  assert.equal(query.youth, true);
  assert.equal(query.has_results_link, true);
  assert.equal(query.price_max_eur, 12.5);
  assert.equal(query.sort, "name");
  assert.equal(query.min_distance_km, 0);
  assert.equal(query.max_distance_km, 40);
  assert.equal(query.min_elevation_m, 80);
  assert.equal(query.district, "Lisboa");
  assert.equal(query.region, "azores");
  assert.equal(query.date_from, "2026-01-01");
  assert.equal(query.date_to, "2026-01-31");
  assert.equal(query.enrollment_status, "open");
  assert.equal(query.certification, "ATRP");
  assert.equal(query.circuit, "Best Trail Series");
  assert.equal(query.distance_bucket, "10k");
  const near = toEventQuery({
    ...emptyFilters,
    nearLat: "38.8",
    nearLon: "-9.4",
    radiusKm: "25",
    municipality: "Sintra",
  });
  assert.equal(near.near_lat, 38.8);
  assert.equal(near.near_lon, -9.4);
  assert.equal(near.radius_km, 25);
  assert.equal(near.municipality, undefined);
  assert.equal(toEventQuery({ ...emptyFilters, municipality: "Sintra" }).municipality, "Sintra");
  assert.equal(toEventQuery({ ...emptyFilters, nearLat: "38.8" }).near_lat, undefined);
  assert.equal(toEventQuery({ ...emptyFilters, maxDistanceKm: "nope" }).max_distance_km, undefined);
  assert.equal(parseSort("nope"), "date");
  assert.equal(parseSort(null), "date");
  assert.deepEqual(toggleCode(["road"], "road"), []);
  assert.deepEqual(toggleCode(["road"], "trail"), ["road", "trail"]);
  const parsed = fromSearchParams(
    new URLSearchParams("event_type=road&event_type=cycling&sort=nope&weekend=1&youth=false"),
  );
  assert.deepEqual(parsed.eventTypes, ["road"]);
  assert.equal(parsed.sort, "date");
  assert.equal(parsed.weekend, true);
  assert.equal(parsed.youth, false);
  assert.equal(fromSearchParams(new URLSearchParams("view=map")).view, "map");
  assert.deepEqual(pageLimit(new URLSearchParams("limit=2")), { limit: 2 });
  assert.deepEqual(pageLimit(new URLSearchParams("limit=0")), {});
  assert.deepEqual(pageLimit(new URLSearchParams("limit=nope")), {});
  assert.deepEqual(pageLimit(new URLSearchParams()), {});
  assert.equal(fromSearchParams(new URLSearchParams("view=nope")).view, "list");
  assert.equal(
    toEventQuery({ ...emptyFilters, municipality: "Sintra", radiusKm: "50" }).radius_km,
    50,
  );
});

test("the list starts today unless the visitor asks for other days", () => {
  const from = (patch: Partial<Filters>) =>
    toEventQuery({ ...emptyFilters, ...patch }, "2026-12-19").date_from;
  assert.equal(from({}), "2026-12-19");
  assert.equal(from({ past: true }), undefined);
  assert.equal(from({ hasResultsLink: true }), undefined);
  assert.equal(from({ dateFrom: "2026-01-01" }), "2026-01-01");
  assert.equal(from({ dateTo: "2026-01-31" }), undefined);
});

test("a feed has no fixed start, and a calendar app can follow it", () => {
  const href = icsHref(
    "https://provas.example",
    { ...emptyFilters, past: true, sort: "name", region: "madeira" },
    "enrollments",
  );
  assert.equal(href, "https://provas.example/api/v1/calendar/enrollments.ics?region=madeira");
  assert.equal(
    subscribeHref(href),
    "webcal://provas.example/api/v1/calendar/enrollments.ics?region=madeira",
  );
});
