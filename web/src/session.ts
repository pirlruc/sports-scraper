const KEY = "sports-api-key";

export function readApiKey(storage: Storage): string {
  return storage.getItem(KEY) ?? "";
}

export function writeApiKey(storage: Storage, value: string): void {
  storage.setItem(KEY, value);
}
