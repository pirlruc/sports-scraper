import assert from "node:assert/strict";
import test from "node:test";

import { clearOperatorKey, getOperatorKey, setOperatorKey } from "./session.ts";

test("operator key lives in memory only and can be cleared", () => {
  clearOperatorKey();
  assert.equal(getOperatorKey(), "");
  setOperatorKey("  secret-key  ");
  assert.equal(getOperatorKey(), "secret-key");
  assert.equal(sessionStorage.length, 0);
  clearOperatorKey();
  assert.equal(getOperatorKey(), "");
});
