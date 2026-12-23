import assert from "node:assert/strict";
import test from "node:test";

import { distanceName, districtRegion, placeText } from "./place.ts";

test("a place says each part once", () => {
  assert.equal(
    placeText({ municipality: "Sintra", district: "Lisboa", region: "mainland" }),
    "Sintra · Lisboa",
  );
  assert.equal(
    placeText({ municipality: "Lisboa", district: "Lisboa", region: "mainland" }),
    "Lisboa",
  );
  assert.equal(
    placeText({ municipality: "Funchal", district: "Ilha da Madeira", region: "madeira" }),
    "Funchal · Ilha da Madeira",
  );
  assert.equal(
    placeText({ municipality: "Horta", district: "Ilha do Faial", region: "azores" }),
    "Horta · Ilha do Faial · Açores",
  );
  assert.equal(
    placeText({ municipality: "", district: "", region: "mainland" }),
    "Local por confirmar",
  );
});

test("distances use a decimal comma", () => {
  assert.equal(distanceName("0.5 km"), "0,5 km");
  assert.equal(distanceName("Trail 21.1km"), "Trail 21,1km");
  assert.equal(distanceName("Fase 2.1"), "Fase 2.1");
});

test("island districts map to the district list and region", () => {
  assert.deepEqual(districtRegion("Ilha do Porto Santo"), {
    district: "Madeira",
    region: "madeira",
  });
  assert.deepEqual(districtRegion("Ilha Terceira"), { district: "Açores", region: "azores" });
  assert.deepEqual(districtRegion("Açores"), { district: "Açores", region: "azores" });
  assert.deepEqual(districtRegion("Braga"), { district: "Braga", region: "mainland" });
});
