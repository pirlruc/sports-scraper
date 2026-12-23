import assert from "node:assert/strict";
import test from "node:test";

import { agendaIcs, groupByMonth } from "./agenda.ts";

test("saved events group by month and the calendar link lists their ids", () => {
  const groups = groupByMonth([
    { id: "b", start_date: "2026-07-02" },
    { id: "a", start_date: "2026-06-14" },
    { id: "c", start_date: "2026-06-20" },
  ]);
  assert.deepEqual(
    groups.map((group) => group.label),
    ["junho de 2026", "julho de 2026"],
  );
  assert.deepEqual(
    groups[0]?.items.map((item) => item.id),
    ["a", "c"],
  );
  assert.equal(groupByMonth([]).length, 0);
  assert.equal(agendaIcs("http://127.0.0.1:8000", []), "");
  assert.equal(
    agendaIcs("http://127.0.0.1:8000", ["a", "b c"]),
    "http://127.0.0.1:8000/api/v1/calendar/events.ics?ids=a,b%20c",
  );
});
