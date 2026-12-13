import assert from "node:assert/strict";
import test from "node:test";

import { placedEvents, regionBounds } from "./bounds.ts";
import { mountLeaflet } from "./leaflet.ts";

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

test("leaflet mount survives a detached element and a real div", () => {
  mountLeaflet(null, [], regionBounds("mainland"))();
  const host = document.createElement("div");
  document.body.append(host);
  const stop = mountLeaflet(host, [{ latitude: 38, longitude: -9 } as never], regionBounds("mainland"));
  const again = mountLeaflet(
    host,
    [{ latitude: null, longitude: -9 } as never],
    regionBounds("azores"),
  );
  again();
  stop();
  const broken = document.createElement("div");
  document.body.append(broken);
  mountLeaflet(broken, [], [[Number.NaN, Number.NaN], [Number.NaN, Number.NaN]])();
  broken.remove();
  host.remove();
});
