import assert from "node:assert/strict";
import test from "node:test";

import { elevationSamples, elevationStats, previewPath } from "./gpx.ts";

test("gpx elevations become a preview path and stats", () => {
  const samples = elevationSamples("<trkpt><ele>10</ele></trkpt><trkpt><ele>30</ele></trkpt>");
  assert.deepEqual(samples, [10, 30]);
  assert.match(previewPath(samples), /0,40/);
  assert.equal(previewPath([]), "");
  assert.equal(previewPath([4]), "0,40");
  assert.deepEqual(elevationSamples("no points"), []);
  assert.equal(elevationStats([]), null);
  assert.deepEqual(
    elevationStats([
      [0, 100],
      [5.2, 80],
      [10.4, 230],
    ]),
    {
      minM: 80,
      maxM: 230,
      gainM: 150,
      maxKm: 10.4,
    },
  );
});
