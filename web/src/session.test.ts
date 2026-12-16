import assert from "node:assert/strict";
import test from "node:test";

import { readApiKey, writeApiKey } from "./session.ts";

test("the operator key stays in session storage", () => {
  assert.equal(readApiKey(sessionStorage), "");
  writeApiKey(sessionStorage, "secret");
  assert.equal(readApiKey(sessionStorage), "secret");
});
