import assert from "node:assert/strict";
import test from "node:test";

import { groupByMunicipality, type PlacedRace } from "./groups.ts";

function race(
  id: string,
  municipality: string,
  point: [number, number] | null,
  region = "mainland",
): PlacedRace {
  return {
    id,
    slug: id,
    name: id,
    event_type: "trail",
    region,
    municipality,
    start_date: "2026-06-14",
    latitude: point?.[0] ?? null,
    longitude: point?.[1] ?? null,
  };
}

test("races without coordinates stay out of the concelho groups", () => {
  const split = groupByMunicipality([
    race("serra", "Sintra", [38.8, -9.4]),
    race("angra", "Angra", null),
    race("outra", "", [38.7, -9.1]),
  ]);
  assert.deepEqual(
    split.missing.map((row) => row.slug),
    ["angra"],
  );
  assert.deepEqual(
    split.groups.map((group) => group.name),
    ["—", "Sintra"],
  );
  assert.equal(split.groups[1]?.shared, false);
});

test("a name used in two regions gives two places, each at its own centre", () => {
  const { groups } = groupByMunicipality([
    race("a", "Lagoa", [37, -8]),
    race("b", "Lagoa", [37.2, -8.2]),
    race("c", "Lagoa", [37.7, -25.5], "azores"),
  ]);
  assert.equal(groups.length, 2);
  assert.ok(groups.every((group) => group.shared));
  assert.ok(Math.abs((groups[0]?.latitude ?? 0) - 37.1) < 1e-9);
  assert.equal(groups[1]?.longitude, -25.5);
});
