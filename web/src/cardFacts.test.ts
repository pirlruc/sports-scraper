import assert from "node:assert/strict";
import { test } from "node:test";

import type { EventSummary } from "./api/client.ts";
import { countsFor, raceDays, raceLengths } from "./cardFacts.ts";
import { detail } from "./test/app.ts";

type Distance = NonNullable<EventSummary["distances"]>[number];

function distance(id: string, km: number, name: string, more: Partial<Distance> = {}): Distance {
  return { ...detail.distances[0], elevation_gain_m: null, id, distance_km: km, name, ...more };
}

test("lengths come longest first, with the walk last", () => {
  const lengths = raceLengths([
    distance("walk", 12, "Caminhada"),
    distance("short", 10, "Mini Trail"),
    distance("long", 20, "Trail Curto (Sprint)", { elevation_gain_m: 800 }),
  ]);
  assert.deepEqual(
    lengths.map(({ id, km, name, climb }) => [id, km, name, climb]),
    [
      ["long", "20 km", "Trail Curto (Sprint)", 800],
      ["short", "10 km", "Mini Trail", null],
      ["walk", "12 km", "Caminhada", null],
    ],
  );
});

test("a relay over the same course is not another length", () => {
  const lengths = raceLengths([
    distance("solo", 100, "K100", { elevation_gain_m: 2000 }),
    distance("relay", 100, "K100/4", { elevation_gain_m: 2100 }),
    distance("coded", 30, "LT100 – K30"),
  ]);
  assert.deepEqual(
    lengths.map(({ km, name, climb }) => [km, name, climb]),
    [
      ["100 km", "", 2100],
      ["30 km", "", null],
    ],
  );
});

test("a walk without a useful name still says that it is a walk", () => {
  const [walk] = raceLengths([distance("w", 8, "8 km", { sub_discipline: "walk" })]);
  assert.equal(walk.name, "Caminhada");
});

test("a named circuit replaces the generic one", () => {
  assert.deepEqual(
    countsFor({
      circuits: ["Best Trail Series"],
      competitions: ["regional_circuit", "fpa_national_trail"],
    }),
    ["Best Trail Series", countsFor({ competitions: ["fpa_national_trail"] })[0]],
  );
  assert.equal(countsFor({ competitions: ["regional_circuit"] }).length, 1);
  assert.deepEqual(countsFor({}), []);
});

test("the days of a race of one day, of a weekend, and over two months", () => {
  assert.equal(raceDays("2027-01-09", "2027-01-09").day, "9");
  assert.equal(raceDays("2027-01-09", null).day, "9");
  assert.deepEqual(raceDays("2027-01-29", "2027-01-30"), {
    weekday: "sex–sáb",
    day: "29–30",
    month: "jan",
    year: "2027",
  });
  assert.equal(raceDays("2027-01-31", "2027-02-01").month, "jan–fev");
});
