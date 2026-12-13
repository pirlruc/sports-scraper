import assert from "node:assert/strict";
import test from "node:test";

import { catalog, t } from "./catalog.ts";

test("every catalog key resolves to Portuguese text", () => {
  for (const key of Object.keys(catalog) as (keyof typeof catalog)[]) {
    assert.ok(t(key).length > 0);
  }
});
