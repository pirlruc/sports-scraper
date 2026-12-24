import assert from "node:assert/strict";
import test from "node:test";
import * as fc from "fast-check";

import { addFavorite, clearFavorites, readFavorites, removeFavorite } from "./favorites.ts";

function memory(): Storage {
  const data = new Map<string, string>();
  return {
    get length() {
      return data.size;
    },
    clear: () => data.clear(),
    getItem: (key) => data.get(key) ?? null,
    key: () => null,
    removeItem: (key) => {
      data.delete(key);
    },
    setItem: (key, value) => {
      data.set(key, value);
    },
  };
}

test("adding a favourite twice does not duplicate it", () => {
  fc.assert(
    fc.property(fc.uuid(), (id) => {
      const storage = memory();
      const once = addFavorite(storage, id);
      const twice = addFavorite(storage, id);
      assert.deepEqual(twice, once);
      assert.deepEqual(removeFavorite(storage, id), []);
      assert.deepEqual(clearFavorites(storage), []);
    }),
    { numRuns: 20 },
  );
});

test("a broken store reads as an empty list", () => {
  const storage = memory();
  storage.setItem("favoritas.v1", "not-json");
  assert.deepEqual(readFavorites(storage), []);
  storage.setItem("favoritas.v1", '{"no":1}');
  assert.deepEqual(readFavorites(storage), []);
});
