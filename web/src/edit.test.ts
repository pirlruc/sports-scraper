import assert from "node:assert/strict";
import test from "node:test";

import {
  acceptDistance,
  copyOf,
  editBody,
  fromLisbonField,
  lockOf,
  newDistance,
  toCents,
  toEuros,
  toLisbonField,
} from "./edit.ts";
import { editable } from "./test/app.ts";

test("nothing is sent when nothing changed", () => {
  assert.equal(editBody(editable, copyOf(editable)), null);
});

test("only the values that differ are sent", () => {
  const copy = copyOf(editable);
  const [first] = copy.distances;
  assert.ok(first);
  copy.facts = { ...copy.facts, name: "Outra", end_date: null };
  copy.distances = [{ ...first, facts: { ...first.facts, distance_km: 19 } }];
  assert.deepEqual(editBody(editable, copy), {
    facts: { name: "Outra", end_date: null },
    unlock: [],
    distances: [{ id: "d", facts: { distance_km: 19 }, unlock: false }],
  });
});

test("the circuits are sent without blank lines, and only when they differ", () => {
  const copy = copyOf(editable);
  const typed = (circuits: string[]) =>
    editBody(editable, { ...copy, facts: { ...copy.facts, circuits } })?.facts;
  assert.equal(typed(["Circuito A", ""]), undefined);
  assert.deepEqual(typed([" Circuito B ", " "]), { circuits: ["Circuito B"] });
  assert.deepEqual(typed([""]), { circuits: [] });
});

test("a release alone is an edit", () => {
  const copy = copyOf(editable);
  assert.deepEqual(editBody(editable, { ...copy, unlock: ["place"] })?.unlock, ["place"]);
  const distances = copy.distances.map((row) => ({ ...row, unlock: true }));
  assert.deepEqual(editBody(editable, { ...copy, distances })?.distances, [
    { id: "d", facts: {}, unlock: true },
  ]);
});

test("removed phases are sent as an empty list", () => {
  const copy = copyOf(editable);
  const distances = copy.distances.map((row) => ({ ...row, phases: [] }));
  assert.deepEqual(editBody(editable, { ...copy, distances })?.distances?.[0]?.phases, []);
});

test("a proposal completes a known distance and adds an unknown one", () => {
  const phases = [{ phase_name: "Única", closes_at: "2020-05-01T22:59:59Z", price_cents: 500 }];
  let copy = acceptDistance(copyOf(editable), { id: "d", facts: { cutoff_minutes: 240 } });
  copy = acceptDistance(copy, { facts: { name: "Caminhada", distance_km: 5 }, phases });
  const [known, walk] = copy.distances;
  assert.equal(known?.facts.cutoff_minutes, 240);
  assert.equal(known?.phases.length, 2);
  assert.equal(walk?.id, null);
  // A phase that closed opened before it closed.
  assert.ok(Date.parse(walk?.phases[0]?.opens_at ?? "") < Date.parse("2020-05-01T22:59:59Z"));
  copy = acceptDistance(copy, { id: "d", phases });
  assert.equal(copy.distances[0]?.phases.length, 1);
  assert.equal(acceptDistance(copy, {}).distances.length, 3);
});

test("new distances can be told apart and take the type of the race", () => {
  const copy = copyOf(editable);
  assert.notEqual(newDistance(copy.facts, {}).key, newDistance(copy.facts, {}).key);
  const trail = { ...copy, facts: { ...copy.facts, event_type: "trail" as const } };
  const types = [{}, { sub_discipline: "walk" as const }].map(
    (facts) => acceptDistance(trail, { facts }).distances.at(-1)?.facts.sub_discipline,
  );
  assert.deepEqual(types, ["trail", "walk"]);
});

test("fields that belong together share a lock", () => {
  assert.deepEqual(
    [lockOf("district"), lockOf("end_date"), lockOf("name")],
    ["place", "dates", "name"],
  );
});

test("times are typed and shown in Lisbon time", () => {
  assert.equal(toLisbonField("2027-04-30T22:59:59Z"), "2027-04-30T23:59:59");
  assert.equal(fromLisbonField("2027-04-30T23:59:59"), "2027-04-30T22:59:59.000Z");
  assert.equal(fromLisbonField("2027-01-10T09:30"), "2027-01-10T09:30:00.000Z");
  assert.equal(fromLisbonField(""), null);
  assert.equal(toLisbonField(null), "");
});

test("prices are typed in euros, with a comma or a point", () => {
  assert.deepEqual(
    [toCents("12,50"), toCents("12.5"), toCents("12,"), toCents(""), toCents("x")],
    [1250, 1250, 1200, null, null],
  );
  assert.deepEqual([toEuros(1250), toEuros(0), toEuros(null)], ["12.5", "0", ""]);
});
