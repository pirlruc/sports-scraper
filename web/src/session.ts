/** In-memory operator API key (never persisted to web storage). */

let operatorKey = "";

export function getOperatorKey(): string {
  return operatorKey;
}

export function setOperatorKey(value: string): void {
  operatorKey = value.trim();
}

export function clearOperatorKey(): void {
  operatorKey = "";
}
