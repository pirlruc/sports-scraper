import assert from "node:assert/strict";
import test from "node:test";

import { emptyFilters } from "./filters.ts";
import { isQuickDate, quickDates, toggleQuickDate } from "./quickDates.ts";

const TODAY = "2026-12-21";

test("each shortcut starts today and replaces the one before", () => {
  assert.deepEqual(quickDates("next30", TODAY), {
    weekend: false,
    dateFrom: TODAY,
    dateTo: "2027-01-20",
  });
  assert.deepEqual(quickDates("thisMonth", TODAY), {
    weekend: false,
    dateFrom: TODAY,
    dateTo: "2026-12-31",
  });
  const weekend = {
    ...emptyFilters,
    ...toggleQuickDate("weekend", { ...emptyFilters, dateFrom: TODAY }, TODAY),
  };
  assert.ok(isQuickDate("weekend", weekend, TODAY));
  assert.equal(weekend.dateFrom, "");
  const month = { ...weekend, ...toggleQuickDate("thisMonth", weekend, TODAY) };
  assert.equal(month.weekend, false);
  assert.ok(isQuickDate("thisMonth", month, TODAY));
  assert.equal(isQuickDate("next30", month, TODAY), false);
});

test("a second click clears the dates", () => {
  const month = { ...emptyFilters, ...quickDates("thisMonth", TODAY) };
  assert.deepEqual(toggleQuickDate("thisMonth", month, TODAY), {
    weekend: false,
    dateFrom: "",
    dateTo: "",
  });
});
