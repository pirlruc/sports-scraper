import assert from "node:assert/strict";
import test from "node:test";

import { elevationSamples, elevationStats, previewPath } from "./gpx.ts";
import { partitionEnrollments } from "./windows.ts";

test("gpx elevations become a preview path and stats", () => {
  const samples = elevationSamples("<trkpt><ele>10</ele></trkpt><trkpt><ele>30</ele></trkpt>");
  assert.deepEqual(samples, [10, 30]);
  assert.match(previewPath(samples), /0,40/);
  assert.equal(previewPath([]), "");
  assert.equal(previewPath([4]), "0,40");
  assert.deepEqual(elevationSamples("no points"), []);
  assert.equal(elevationStats([]), null);
  assert.deepEqual(elevationStats([[0, 100], [5.2, 80], [10.4, 230]]), {
    minM: 80,
    maxM: 230,
    gainM: 150,
    maxKm: 10.4,
  });
});

test("enrollment lists split opening soon and closing this week", () => {
  const now = Date.parse("2026-12-13T00:00:00Z");
  const rows = partitionEnrollments(
    [
      { id: "a", event_id: "1", name: "Abre", phase_name: "A", opens_at: "2026-12-20T00:00:00Z", closes_at: "2027-01-01T00:00:00Z", price_eur: "0.00" },
      { id: "b", event_id: "1", name: "Fecha", phase_name: "B", opens_at: "2026-12-01T00:00:00Z", closes_at: "2026-12-16T00:00:00Z", price_eur: "0.00" },
      { id: "c", event_id: "1", name: "Longe", phase_name: "C", opens_at: "2027-06-01T00:00:00Z", closes_at: "2027-06-02T00:00:00Z", price_eur: "0.00" },
    ],
    now,
  );
  assert.deepEqual(rows.opening.map((row) => row.name), ["Abre"]);
  assert.deepEqual(rows.closing.map((row) => row.name), ["Fecha"]);
  const edges = partitionEnrollments([
    { id: "d", event_id: "1", name: "Passado", phase_name: "D", opens_at: "2026-01-01T00:00:00Z", closes_at: "2026-01-01T00:00:00Z", price_eur: "0.00" },
    { id: "e", event_id: "1", name: "Aberto", phase_name: "E", opens_at: "2026-12-01T00:00:00Z", closes_at: "2026-12-20T00:00:00Z", price_eur: "0.00" },
  ]);
  assert.deepEqual(edges.opening, []);
  assert.equal(edges.closing.length, 1);
});
