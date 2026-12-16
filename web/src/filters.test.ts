import assert from "node:assert/strict";
import test from "node:test";
import fc from "fast-check";

import { emptyFilters, fromSearchParams, icsHref, monthBounds, toSearchParams, type Filters } from "./filters.ts";

test("filter serializer keeps the fields the API understands", () => {
  const arbitrary = fc.record({
    eventType: fc.constantFrom("", "road_running", "trail_running"),
    distanceBucket: fc.constantFrom("", "10k", "short_trail"),
    minDistanceKm: fc.constantFrom("", "5"),
    maxDistanceKm: fc.constantFrom("", "42"),
    minElevationM: fc.constantFrom("", "100"),
    region: fc.constantFrom("", "mainland", "madeira", "azores"),
    district: fc.constantFrom("", "Lisboa"),
    dateFrom: fc.constantFrom("", "2026-01-01"),
    dateTo: fc.constantFrom("", "2026-12-31"),
    enrollmentStatus: fc.constantFrom("", "open"),
    certification: fc.constantFrom("", "ATRP"),
    view: fc.constantFrom("list", "card", "calendar", "map"),
  }) as fc.Arbitrary<Filters>;
  fc.assert(
    fc.property(arbitrary, (filters) => {
      const parsed = fromSearchParams(toSearchParams(filters));
      assert.equal(parsed.region, filters.region);
      assert.equal(parsed.distanceBucket, filters.distanceBucket);
      assert.equal(parsed.view, filters.view);
    }),
    { numRuns: 40 },
  );
});

test("ics link keeps the filters and drops the default view", () => {
  const href = icsHref("http://127.0.0.1:8000", { ...emptyFilters, region: "madeira" });
  assert.equal(href, "http://127.0.0.1:8000/api/v1/calendar/events.ics?region=madeira");
  assert.equal(icsHref("http://127.0.0.1:8000", emptyFilters), "http://127.0.0.1:8000/api/v1/calendar/events.ics");
  assert.deepEqual(monthBounds(""), { dateFrom: "", dateTo: "" });
  assert.equal(monthBounds("2026-06").dateFrom, "2026-06-01");
  assert.equal(monthBounds("2026-06").dateTo, "2026-06-30");
});
