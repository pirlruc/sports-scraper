import assert from "node:assert/strict";
import test from "node:test";

import { safeHref } from "./urls.ts";

test("safeHref permits http and https and rejects unsafe schemes", () => {
  assert.equal(safeHref("https://example.test/race"), "https://example.test/race");
  assert.equal(safeHref(" http://example.test/r "), "http://example.test/r");
  assert.equal(safeHref("javascript:alert(1)"), null);
  assert.equal(safeHref("data:text/html,hi"), null);
  assert.equal(safeHref("not a url"), null);
  assert.equal(safeHref("   "), null);
  assert.equal(safeHref(null), null);
  assert.equal(safeHref(undefined), null);
});
