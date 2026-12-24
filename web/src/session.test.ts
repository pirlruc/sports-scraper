import assert from "node:assert/strict";
import test from "node:test";

import {
  clearOperatorKey,
  getOperatorKey,
  operatorKey,
  operatorSession,
  refuseOperatorKey,
  setOperatorKey,
  subscribeOperator,
} from "./session.ts";

test("a new page has no key and no refusal", () => {
  assert.deepEqual(operatorSession(), { key: "", session: 0, refused: false });
});

test("operator key lives in memory only and can be cleared", () => {
  clearOperatorKey();
  assert.equal(getOperatorKey(), "");
  setOperatorKey("  secret-key  ");
  assert.equal(getOperatorKey(), "secret-key");
  assert.equal(sessionStorage.length, 0);
  clearOperatorKey();
  assert.equal(getOperatorKey(), "");
});

test("every change starts a new session and tells the listeners", () => {
  let heard = 0;
  const stop = subscribeOperator(() => {
    heard += 1;
  });
  const before = operatorSession().session;
  setOperatorKey("k");
  assert.deepEqual(operatorSession(), { key: "k", session: before + 1, refused: false });
  refuseOperatorKey();
  assert.deepEqual(operatorSession(), { key: "", session: before + 2, refused: true });
  clearOperatorKey();
  assert.equal(operatorSession().refused, false);
  assert.equal(heard, 3);
  stop();
  clearOperatorKey();
  assert.equal(heard, 3);
});

test("a query key holds the session and never the key", () => {
  assert.deepEqual(operatorKey(4, "jobs", 1), ["operator", 4, "jobs", 1]);
});
