import assert from "node:assert/strict";
import test from "node:test";

import { placedEvents, regionBounds } from "./bounds.ts";

test("region bounds and missing coordinates", () => {
  assert.equal(regionBounds("madeira")[0][0], 32.6);
  assert.equal(regionBounds("azores")[0][0], 36.9);
  assert.equal(regionBounds("mainland")[1][0], 42.2);
  const split = placedEvents([
    { latitude: 1, longitude: 2 },
    { latitude: null, longitude: null },
  ]);
  assert.equal(split.placed.length, 1);
  assert.equal(split.missing, 1);
});
