import assert from "node:assert/strict";
import test from "node:test";

import { shareUrl } from "./share.ts";

test("share uses the platform share sheet when it exists", async () => {
  let shared = "";
  const result = await shareUrl("http://example.test/provas", {
    share: async (data) => {
      shared = data.url;
    },
    clipboard: { writeText: async () => undefined },
  });
  assert.equal(result, "shared");
  assert.equal(shared, "http://example.test/provas");
});

test("share copies the url when the platform cannot share", async () => {
  let copied = "";
  const result = await shareUrl("http://example.test/provas", {
    clipboard: {
      writeText: async (text) => {
        copied = text;
      },
    },
  });
  assert.equal(result, "copied");
  assert.equal(copied, "http://example.test/provas");
});

test("share returns unsupported when neither share nor clipboard is available", async () => {
  const result = await shareUrl("http://example.test/provas", {});
  assert.equal(result, "unsupported");
});
