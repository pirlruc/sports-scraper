import assert from "node:assert/strict";
import test from "node:test";

import { gridAnchor, monthGrid, monthHeading, monthRange, shiftMonth } from "./month.ts";

test("the grid starts on Monday and counts races in that month", () => {
  assert.equal(gridAnchor("", ["2026-06-14", "2026-03-01"]), "2026-03-01");
  assert.equal(gridAnchor("2026-06-02", []), "2026-06-02");
  assert.equal(gridAnchor("", [], "2026-12-19"), "2026-12-19");
  assert.equal(shiftMonth("2026-01-15", -1), "2025-12-01");
  assert.equal(shiftMonth("2026-12-01", 1), "2027-01-01");
  assert.deepEqual(monthRange("2026-06-01"), { from: "2026-06-01", to: "2026-06-30" });
  assert.match(monthHeading("2026-06-01"), /2026/);
  const cells = monthGrid("2026-06-01", [
    { start_date: "2026-06-14", event_type: "road" },
    { start_date: "2026-06-14", event_type: "trail" },
    { start_date: "2026-06-14", event_type: "trail" },
    { start_date: "2026-07-01", event_type: "walk" },
  ]);
  assert.equal(cells.length % 7, 0);
  assert.equal(cells[0]?.date, "2026-06-01");
  assert.equal(cells.find((cell) => cell.date === "2026-06-14")?.count, 3);
  assert.deepEqual(cells.find((cell) => cell.date === "2026-06-14")?.types, ["trail", "road"]);
  assert.equal(cells.find((cell) => cell.date === "2026-06-01")?.count, 0);
  const january = monthGrid("2026-01-01", []);
  assert.equal(january[0]?.date, "");
  assert.equal(january.at(-1)?.date, "");
});
