import assert from "node:assert/strict";
import test from "node:test";

import {
  daysIn,
  joinDate,
  MONTHS,
  periodBounds,
  periodLabel,
  periodOf,
  splitDate,
  withYearOf,
  yearsAround,
} from "./dateParts.ts";

test("a date is built year first, and a day stays inside its month", () => {
  assert.equal(joinDate({ year: "", month: "03", day: "14" }), "");
  assert.equal(joinDate({ year: "2027", month: "", day: "14" }), "2027");
  assert.equal(joinDate({ year: "2027", month: "03", day: "" }), "2027-03");
  assert.equal(joinDate({ year: "2027", month: "02", day: "31" }), "2027-02-28");
  assert.deepEqual(splitDate("2027-03-14"), { year: "2027", month: "03", day: "14" });
  assert.deepEqual(splitDate(""), { year: "", month: "", day: "" });
  assert.equal(daysIn("2028", "02"), 29);
  assert.equal(daysIn("", ""), 31);
});

test("months have names and years start around now", () => {
  assert.deepEqual(MONTHS[0], ["01", "Janeiro"]);
  assert.equal(MONTHS.length, 12);
  assert.deepEqual(yearsAround(-1, 3, new Date("2026-12-21T00:00:00Z")), ["2025", "2026", "2027"]);
});

test("a year or a month becomes dates, and dates become a year or a month again", () => {
  assert.deepEqual(periodBounds(""), { dateFrom: "", dateTo: "" });
  assert.deepEqual(periodBounds("2027"), { dateFrom: "2027-01-01", dateTo: "2027-12-31" });
  assert.deepEqual(periodBounds("2026-06"), { dateFrom: "2026-06-01", dateTo: "2026-06-30" });
  assert.equal(periodOf("2026-06-01", "2026-06-30"), "2026-06");
  assert.equal(periodOf("2027-01-01", "2027-12-31"), "2027");
  assert.equal(periodOf("2026-06-10", "2026-07-02"), "");
  assert.equal(periodOf("", ""), "");
});

test("a chosen year outside the offered ones is still offered", () => {
  assert.deepEqual(withYearOf(["2026", "2027"], "2031-05-02"), ["2026", "2027", "2031"]);
  assert.deepEqual(withYearOf(["2026", "2027"], "2027-05"), ["2026", "2027"]);
  assert.deepEqual(withYearOf(["2026"], ""), ["2026"]);
});

test("a period reads year first", () => {
  assert.equal(periodLabel("2027-03"), "2027 · Março");
  assert.equal(periodLabel("2027"), "2027");
});
