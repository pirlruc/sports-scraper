import assert from "node:assert/strict";
import test from "node:test";
import * as fc from "fast-check";

import {
  bucketsFor,
  clampDistance,
  cleanRange,
  hasOrigin,
  keepSort,
  RANGES,
  withEventTypes,
} from "./filterRules.ts";
import { emptyFilters, fromSearchParams, pageLimit } from "./filters.ts";

test("the open end of a scale, and anything that is not a number, sets no limit", () => {
  assert.equal(cleanRange("0", RANGES.minDistanceKm), "");
  assert.equal(cleanRange("-3", RANGES.minDistanceKm), "");
  assert.equal(cleanRange("900", RANGES.minDistanceKm), "200");
  assert.equal(cleanRange("200", RANGES.maxDistanceKm), "");
  assert.equal(cleanRange("-1", RANGES.maxDistanceKm), "");
  assert.equal(cleanRange("42.5", RANGES.maxDistanceKm), "42.5");
  assert.equal(cleanRange("abc", RANGES.minElevationM), "");
  assert.equal(cleanRange(" ", RANGES.maxDistanceKm), "");
});

test("the edited end stops at the other one", () => {
  const filters = { ...emptyFilters, minDistanceKm: "10", maxDistanceKm: "21" };
  assert.equal(clampDistance("30", "minDistanceKm", filters), "21");
  assert.equal(clampDistance("5", "maxDistanceKm", filters), "10");
  assert.equal(clampDistance("15", "maxDistanceKm", filters), "15");
  assert.equal(clampDistance("", "maxDistanceKm", filters), "");
  assert.equal(clampDistance("150", "minDistanceKm", emptyFilters), "150");
});

test("a shared link never gives a smallest distance above the largest", async () => {
  await fc.assert(
    fc.property(
      fc.integer({ min: -50, max: 400 }),
      fc.integer({ min: -50, max: 400 }),
      (low, high) => {
        const filters = fromSearchParams(
          new URLSearchParams({ min_distance_km: String(low), max_distance_km: String(high) }),
        );
        assert.ok(
          filters.minDistanceKm === "" ||
            filters.maxDistanceKm === "" ||
            Number(filters.minDistanceKm) <= Number(filters.maxDistanceKm),
        );
      },
    ),
  );
});

test("a distance group goes away with the modality that has it", () => {
  const trail = { ...emptyFilters, distanceBucket: "ultra_trail" };
  assert.deepEqual(withEventTypes(trail, ["road"]), { eventTypes: ["road"], distanceBucket: "" });
  assert.deepEqual(withEventTypes(trail, ["road", "trail"]), { eventTypes: ["road", "trail"] });
  assert.deepEqual(withEventTypes(emptyFilters, ["road"]), { eventTypes: ["road"] });
  assert.equal(bucketsFor([]).length, 12);
  assert.deepEqual(bucketsFor(["walk"]), []);
});

test("nearest first needs a place to measure from", () => {
  assert.equal(keepSort({ ...emptyFilters, sort: "near" }).sort, "date");
  assert.equal(keepSort({ ...emptyFilters, sort: "near", nearLat: "38.7" }).sort, "near");
  assert.equal(keepSort({ ...emptyFilters, sort: "near", municipality: "Sintra" }).sort, "near");
  assert.equal(fromSearchParams(new URLSearchParams("sort=near")).sort, "date");
  assert.equal(hasOrigin(emptyFilters), false);
});

test("the map and the month ask for the largest page", () => {
  assert.deepEqual(pageLimit(new URLSearchParams("view=map")), { limit: 200 });
  assert.deepEqual(pageLimit(new URLSearchParams("view=calendar&limit=5")), { limit: 5 });
});
