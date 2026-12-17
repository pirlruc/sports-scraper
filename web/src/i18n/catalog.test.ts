import assert from "node:assert/strict";
import test from "node:test";

import { catalog, distanceLabel, enrollmentLabel, regionLabel, t, viewLabel } from "./catalog.ts";

test("filter codes render as Portuguese labels", () => {
  assert.equal(distanceLabel("half_marathon"), "Meia maratona");
  assert.equal(distanceLabel("short_trail"), "Trail curto");
  assert.equal(regionLabel("mainland"), "Continente");
  assert.equal(enrollmentLabel("sold_out"), "Esgotado");
  assert.equal(viewLabel("list"), "Lista");
});

test("every catalog key resolves to Portuguese text", () => {
  for (const key of Object.keys(catalog) as (keyof typeof catalog)[]) {
    assert.ok(t(key).length > 0);
  }
});
