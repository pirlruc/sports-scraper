import assert from "node:assert/strict";
import { readdirSync } from "node:fs";
import { test } from "node:test";

import { photoCredits, placePhoto, placeSlug } from "./photos.ts";

test("a municipality has one file name", () => {
  assert.equal(placeSlug("Lagoa (Açores)"), "lagoa-acores");
  assert.equal(placePhoto("Mafra"), "/places/mafra.webp");
  assert.equal(placePhoto("Vários"), null);
  assert.equal(placePhoto(""), null);
});

test("every photo has an author, a free licence, and a source", async () => {
  const credits = await photoCredits();
  const files = readdirSync(new URL("../../public/places", import.meta.url));
  assert.deepEqual(
    files.sort(),
    credits.map((row) => `${placeSlug(row.municipality)}.webp`).sort(),
  );
  for (const row of credits) {
    assert.notEqual(row.author, "", row.municipality);
    assert.match(row.licence, /^(CC0|CC BY(-SA)? \d\.\d|Public domain)/, row.municipality);
    assert.match(row.source, /^https:\/\/commons\.wikimedia\.org\/wiki\/File:/, row.municipality);
    assert.notEqual(placePhoto(row.municipality), null, row.municipality);
  }
});
