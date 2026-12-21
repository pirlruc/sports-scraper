/** Web storage that still works when the browser blocks it. */

/** Storage kept in memory for this tab only. */
export function memoryStorage(): Storage {
  const items = new Map<string, string>();
  return {
    get length() {
      return items.size;
    },
    clear: () => items.clear(),
    getItem: (key) => items.get(key) ?? null,
    key: (index) => [...items.keys()][index] ?? null,
    removeItem: (key) => {
      items.delete(key);
    },
    setItem: (key, value) => {
      items.set(key, String(value));
    },
  };
}

let fallback: Storage | undefined;

/**
 * The browser's local storage, or memory when reading it throws.
 * Blocked site data makes `window.localStorage` throw a SecurityError, which
 * would otherwise leave a blank page.
 */
export function browserStorage(read: () => Storage = () => window.localStorage): Storage {
  try {
    const storage = read();
    storage.getItem("");
    return storage;
  } catch {
    fallback ??= memoryStorage();
    return fallback;
  }
}
