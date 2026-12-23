import assert from "node:assert/strict";
import test from "node:test";

import {
  formatDate,
  formatEur,
  formatInstant,
  formatInstantDay,
  formatKm,
  formatMetres,
  formatRaceDay,
  monthLabel,
} from "./format.ts";

test("dates, kilometres, and euros use Portuguese formatting", () => {
  assert.equal(formatDate("2026-06-14"), "14/06/2026");
  assert.equal(formatRaceDay("2026-06-14"), "dom, 14/06/2026");
  assert.equal(formatRaceDay("2026-06-20"), "sáb, 20/06/2026");
  assert.equal(monthLabel("2026-06-14"), "junho de 2026");
  assert.equal(monthLabel("2026-01-02"), "janeiro de 2026");
  assert.equal(formatKm(10.5), "10,5 km");
  assert.match(formatEur("25"), /25,00/);
});

test("instants show in Lisbon time and a missing one shows a dash", () => {
  assert.equal(formatInstantDay("2026-06-30T23:00:00Z"), "01/07/2026");
  assert.match(formatInstant("2026-12-19T09:05:00Z"), /19\/12\/2026.*09:05/);
  assert.equal(formatInstant(null), "—");
  assert.equal(formatInstantDay("ontem"), "—");
  assert.match(formatMetres(1250), /1.?250 m/);
});
