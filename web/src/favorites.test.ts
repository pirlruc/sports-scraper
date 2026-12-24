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

test("adding a favourite twice does not duplicate it", async () => {
  await fc.assert(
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

test("every change is stored and announced", () => {
  const storage = memory();
  let heard = 0;
  const listener = () => {
    heard += 1;
  };
  window.addEventListener("favoritas", listener);
  assert.deepEqual(readFavorites(storage), []);
  assert.deepEqual(addFavorite(storage, "a"), ["a"]);
  assert.deepEqual(addFavorite(storage, "b"), ["a", "b"]);
  assert.equal(heard, 2);
  addFavorite(storage, "a");
  assert.equal(heard, 2);
  assert.deepEqual(removeFavorite(storage, "a"), ["b"]);
  assert.deepEqual(readFavorites(storage), ["b"]);
  assert.equal(heard, 3);
  clearFavorites(storage);
  assert.equal(storage.getItem("favoritas.v1"), "[]");
  assert.equal(heard, 4);
  window.removeEventListener("favoritas", listener);
});

test("only text counts as an id", () => {
  const storage = memory();
  storage.setItem("favoritas.v1", '["a",1,null,"b"]');
  assert.deepEqual(readFavorites(storage), ["a", "b"]);
});
