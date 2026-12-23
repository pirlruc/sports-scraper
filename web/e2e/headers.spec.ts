import type { APIResponse } from "@playwright/test";

import { expect, test } from "./fixtures.ts";

// What every answer of the web image carries (WEB-SEC-001). The tests read the built nginx image.
const HEADERS: Record<string, string> = {
  "content-security-policy":
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: https://tile.openstreetmap.org; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'",
  "x-content-type-options": "nosniff",
  "referrer-policy": "strict-origin-when-cross-origin",
  "permissions-policy": "geolocation=(self), microphone=(), camera=()",
  "cross-origin-opener-policy": "same-origin",
  "cross-origin-resource-policy": "same-origin",
};

// What every /api/ answer carries, the API's own and nginx's own errors alike (web/api-headers.conf).
const API_HEADERS: Record<string, string> = {
  ...HEADERS,
  "content-security-policy": "default-src 'none'; frame-ancestors 'none'",
  "permissions-policy": "geolocation=(), microphone=(), camera=()",
};

function expectHardened(
  response: APIResponse,
  where: string,
  expected: Record<string, string> = HEADERS,
): void {
  const headers = response.headers();
  for (const [name, wanted] of Object.entries(expected)) {
    expect(headers[name], `${name} on ${where}`).toBe(wanted);
    // The API and nginx both set these, so a joined value would show as a comma or a second line.
    const lines = response.headersArray().filter((line) => line.name.toLowerCase() === name);
    expect(lines.length, `one ${name} line on ${where}`).toBe(1);
  }
  expect(headers["server"] ?? "", `the server names no version on ${where}`).not.toMatch(/\d/);
}

test("the page, a hashed asset, the API, and an unknown address carry the security headers", async ({
  request,
}) => {
  const home = await request.get("/");
  expect(home.status()).toBe(200);
  expectHardened(home, "/");
  expect(home.headers()["cache-control"]).toBe("no-cache");

  const asset = (await home.text()).match(/\/assets\/[\w.-]+\.js/)?.[0] ?? "";
  expect(asset, "the page names a hashed script").not.toBe("");
  const script = await request.get(asset);
  expect(script.status()).toBe(200);
  expectHardened(script, asset);
  expect(script.headers()["cache-control"]).toBe("public, max-age=31536000, immutable");

  const health = await request.get("/api/v1/health");
  expect(health.status()).toBe(200);
  expectHardened(health, "/api/v1/health", API_HEADERS);

  const unknown = await request.get("/no-such-page");
  expect(unknown.status()).toBe(200);
  expectHardened(unknown, "/no-such-page");
});

test("a missing asset is a 404 that is not kept and names no version", async ({ request }) => {
  const missing = await request.get("/assets/no-such-file.js");
  expect(missing.status()).toBe(404);
  expectHardened(missing, "/assets/no-such-file.js");
  expect(missing.headers()["cache-control"] ?? "").not.toContain("immutable");
  expect(await missing.text()).not.toMatch(/nginx\/\d/);
});

test("an error of nginx on an API path carries the one strict set", async ({ request }) => {
  // 2 MB is over the 1 MB body limit of the proxy, so nginx answers and the API never sees it.
  const tooBig = await request.post("/api/v1/submissions", { data: "x".repeat(2 * 1024 * 1024) });
  expect(tooBig.status()).toBe(413);
  expectHardened(tooBig, "a 413 of nginx on /api/", API_HEADERS);

  const unknown = await request.get("/api/v1/no-such-path");
  expect(unknown.status()).toBe(404);
  expectHardened(unknown, "a 404 of the API", API_HEADERS);
});
