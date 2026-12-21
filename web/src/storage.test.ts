import assert from "node:assert/strict";
import test from "node:test";

import { browserStorage, memoryStorage } from "./storage.ts";

test("memory storage behaves like web storage", () => {
  const storage = memoryStorage();
  storage.setItem("a", "1");
  storage.setItem("b", "2");
  assert.equal(storage.length, 2);
  assert.equal(storage.getItem("a"), "1");
  assert.equal(storage.key(1), "b");
  assert.equal(storage.key(5), null);
  storage.removeItem("a");
  assert.equal(storage.getItem("a"), null);
  storage.clear();
  assert.equal(storage.length, 0);
});

test("blocked storage falls back to one memory store", () => {
  const blocked = () => {
    throw new DOMException("blocked", "SecurityError");
  };
  const first = browserStorage(blocked);
  first.setItem("tema.v1", "dark");
  assert.equal(browserStorage(blocked).getItem("tema.v1"), "dark");
  assert.equal(browserStorage(), window.localStorage);
});
