import assert from "node:assert/strict";
import test from "node:test";

import { formatDate, formatEur, formatKm, monthLabel } from "./format.ts";

test("dates, kilometres, and euros use Portuguese formatting", () => {
  assert.equal(formatDate("2026-06-14"), "14/06/2026");
  assert.equal(monthLabel("2026-06-14"), "junho de 2026");
  assert.equal(monthLabel("2026-01-02"), "janeiro de 2026");
  assert.equal(formatKm(10.5), "10,5 km");
  assert.match(formatEur("25"), /25,00/);
});
