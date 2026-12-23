import assert from "node:assert/strict";
import test from "node:test";

import type { EnrollmentRow } from "./api/client.ts";
import { mergeDistances, partitionEnrollments } from "./windows.ts";

const NOW = Date.parse("2026-12-13T00:00:00Z");

function phase(name: string, opens: string, closes: string): EnrollmentRow {
  return {
    id: name,
    event_id: "1",
    name,
    event_type: "trail",
    slug: "serra",
    start_date: "2027-01-10",
    municipality: "Sintra",
    distance_name: "",
    phase_name: name,
    opens_at: opens,
    closes_at: closes,
    price_eur: "0.00",
  };
}

test("each phase is in one list, by its next date", () => {
  const groups = partitionEnrollments(
    [
      phase("abre depois", "2026-12-24T00:00:00Z", "2027-01-01T00:00:00Z"),
      phase("abre antes", "2026-12-14T00:00:00Z", "2026-12-15T00:00:00Z"),
      phase("fecha", "2026-12-01T00:00:00Z", "2026-12-20T00:00:00Z"),
      phase("aberta", "", "2026-12-21T00:00:00Z"),
      phase("longe", "2027-06-01T00:00:00Z", "2027-06-02T00:00:00Z"),
      phase("passada", "2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"),
    ],
    NOW,
  );
  const names = (rows: EnrollmentRow[]) => rows.map((row) => row.name);
  assert.deepEqual(names(groups.opening), ["abre antes", "abre depois"]);
  assert.deepEqual(names(groups.closing), ["fecha"]);
  assert.deepEqual(names(groups.open), ["aberta"]);
});

test("phases that differ only in the distance share a row", () => {
  const same = phase("Fase 1", "", "2026-12-20T00:00:00Z");
  const rows = mergeDistances([
    { ...same, distance_name: "5 km" },
    { ...same, id: "x", distance_name: "10 km" },
    { ...same, id: "y", price_eur: "9.00", distance_name: "1 km" },
  ]);
  assert.deepEqual(
    rows.map((row) => row.distance_name),
    ["5 km, 10 km", "1 km"],
  );
});
