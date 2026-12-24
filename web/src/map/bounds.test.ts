import assert from "node:assert/strict";
import test from "node:test";

import { placedEvents, regionBounds } from "./bounds.ts";

test("region bounds and missing coordinates", () => {
  assert.deepEqual(regionBounds("madeira"), [
    [32.6, -17.3],
    [32.9, -16.6],
  ]);
  assert.deepEqual(regionBounds("azores"), [
    [36.9, -31.3],
    [39.8, -25],
  ]);
  assert.deepEqual(regionBounds("mainland"), [
    [36.9, -9.5],
    [42.2, -6.2],
  ]);
  const split = placedEvents([
    { latitude: 1, longitude: 2 },
    { latitude: null, longitude: null },
    { latitude: 1, longitude: null },
    { latitude: null, longitude: 2 },
  ]);
  assert.equal(split.placed.length, 1);
  assert.equal(split.missing, 3);
});
