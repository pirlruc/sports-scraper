import assert from "node:assert/strict";
import test from "node:test";

import { calendarFile, eventPath, safeHref } from "./urls.ts";

test("safeHref permits http and https and rejects unsafe schemes", () => {
  assert.equal(safeHref("https://example.test/race"), "https://example.test/race");
  assert.equal(safeHref(" http://example.test/r "), "http://example.test/r");
  assert.equal(safeHref("javascript:alert(1)"), null);
  assert.equal(safeHref("JavaScript:alert(1)"), null);
  assert.equal(safeHref("data:text/html,hi"), null);
  assert.equal(safeHref("vbscript:msgbox(1)"), null);
  assert.equal(safeHref("not a url"), null);
  assert.equal(safeHref("   "), null);
  assert.equal(safeHref(null), null);
  assert.equal(safeHref(undefined), null);
});

test("a race address encodes the slug from the API", () => {
  assert.equal(eventPath("serra"), "/events/serra");
  assert.equal(eventPath("a/b?c#d"), "/events/a%2Fb%3Fc%23d");
  assert.equal(eventPath("../ops", "editar"), "/events/..%2Fops/editar");
});

test("a calendar file is an http(s) address or a path on the API", () => {
  const base = "http://127.0.0.1:8000";
  assert.equal(
    calendarFile(base, "https://example.test/a.ics", "/x.ics"),
    "https://example.test/a.ics",
  );
  assert.equal(calendarFile(base, "/api/v1/events/a.ics", "/x.ics"), `${base}/api/v1/events/a.ics`);
  assert.equal(calendarFile(base, "javascript:alert(1)", "/x.ics"), `${base}/x.ics`);
  assert.equal(calendarFile(base, "//evil.example/a.ics", "/x.ics"), `${base}/x.ics`);
  assert.equal(calendarFile(base, "", "/x.ics"), `${base}/x.ics`);
  assert.equal(calendarFile(base, null, "/x.ics"), `${base}/x.ics`);
});
