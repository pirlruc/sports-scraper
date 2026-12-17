/** Favourites stored only in this browser. */

const KEY = "favoritas.v1";

export function readFavorites(storage: Storage): string[] {
  const raw = storage.getItem(KEY);
  if (!raw) {
    return [];
  }
  return idsFrom(raw);
}

export function addFavorite(storage: Storage, id: string): string[] {
  const current = readFavorites(storage);
  if (current.includes(id)) {
    return current;
  }
  const next = [...current, id];
  storage.setItem(KEY, JSON.stringify(next));
  notify();
  return next;
}

export function removeFavorite(storage: Storage, id: string): string[] {
  const next = readFavorites(storage).filter((item) => item !== id);
  storage.setItem(KEY, JSON.stringify(next));
  notify();
  return next;
}

export function clearFavorites(storage: Storage): string[] {
  storage.setItem(KEY, "[]");
  notify();
  return [];
}

function notify(): void {
  window.dispatchEvent(new window.Event("favoritas"));
}

function idsFrom(raw: string): string[] {
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) {
      return [];
    }
    return parsed.flatMap((item: unknown) => (typeof item === "string" ? [item] : []));
  } catch {
    return [];
  }
}
