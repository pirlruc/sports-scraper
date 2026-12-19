import assert from "node:assert/strict";
import test from "node:test";

import { activeFilters } from "./activeFilters.ts";
import { emptyFilters, type Filters } from "./filters.ts";

function labels(patch: Partial<Filters>): string[] {
  return activeFilters({ ...emptyFilters, ...patch }).map((item) => item.label.replaceAll(" ", " "));
}

test("every filter has a label and removing them all leaves nothing", () => {
  const full: Filters = {
    ...emptyFilters,
    eventTypes: ["road", "trail"],
    distanceBucket: "10k",
    minDistanceKm: "5",
    maxDistanceKm: "21",
    minElevationM: "300",
    region: "madeira",
    district: "Lisboa",
    municipality: "Sintra",
    radiusKm: "25",
    q: "serra",
    dateFrom: "2026-06-01",
    dateTo: "2026-06-30",
    enrollmentStatus: "open",
    certification: "ATRP",
    weekend: true,
    youth: true,
    priceMaxEur: "20",
    hasResultsLink: true,
  };
  const items = activeFilters(full);
  assert.equal(items.length, 17);
  assert.equal(new Set(items.map((item) => item.key)).size, items.length);
  let left = full;
  while (activeFilters(left).length > 0) {
    left = { ...left, ...activeFilters(left)[0].patch };
  }
  assert.deepEqual(left, emptyFilters);
});

test("places and radius share one label", () => {
  assert.deepEqual(labels({ municipality: "Sintra", radiusKm: "25" }), ["Sintra (25 km)"]);
  assert.deepEqual(labels({ municipality: "Sintra" }), ["Sintra"]);
  assert.deepEqual(labels({ nearLat: "38.8", nearLon: "-9.4" }), ["Perto de mim"]);
  assert.deepEqual(labels({ radiusKm: "50" }), ["50 km"]);
});

test("dates read as a month, a day, or a range", () => {
  assert.deepEqual(labels({ dateFrom: "2026-06-01", dateTo: "2026-06-30" }), ["junho de 2026"]);
  assert.deepEqual(labels({ dateFrom: "2026-06-14", dateTo: "2026-06-14" }), ["14/06/2026"]);
  assert.deepEqual(labels({ dateFrom: "2026-06-14", dateTo: "2026-07-02" }), ["desde 14/06/2026 até 02/07/2026"]);
  assert.deepEqual(labels({ dateTo: "2026-07-02" }), ["até 02/07/2026"]);
});
