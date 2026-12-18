import assert from "node:assert/strict";
import test from "node:test";

import { groupByMunicipality } from "./groups.ts";

test("races without coordinates stay out of the concelho groups", () => {
  const split = groupByMunicipality([
    { id: "1", slug: "serra", name: "Serra", municipality: "Sintra", latitude: 38.8, longitude: -9.4 },
    { id: "2", slug: "angra", name: "Angra", municipality: "Angra", latitude: null, longitude: null },
    { id: "3", slug: "outra", name: "Outra", municipality: "", latitude: 38.7, longitude: -9.1 },
  ]);
  assert.equal(split.missing.length, 1);
  assert.equal(split.missing[0]?.slug, "angra");
  assert.deepEqual(split.groups.map((group) => group.name), ["—", "Sintra"]);
  assert.equal(split.groups[1]?.events[0]?.name, "Serra");
});
