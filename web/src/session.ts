/**
 * The operator key, in memory only: never in web storage, so a reload forgets it.
 *
 * Query keys hold `session`, a number that changes with every new key, and never the key itself.
 */

/** Every cached answer that needed the operator key starts with this. */
export const OPERATOR_QUERY = "operator";

export interface OperatorSession {
  key: string;
  session: number;
  /** The API refused the last key, so the key form says so. */
  refused: boolean;
}

let current: OperatorSession = { key: "", session: 0, refused: false };
const listeners = new Set<() => void>();

function replace(key: string, refused: boolean): void {
  current = { key, session: current.session + 1, refused };
  for (const listener of listeners) {
    listener();
  }
}

export function operatorSession(): OperatorSession {
  return current;
}

export function getOperatorKey(): string {
  return current.key;
}

export function setOperatorKey(value: string): void {
  replace(value.trim(), false);
}

/** Sign out. */
export function clearOperatorKey(): void {
  replace("", false);
}

/** The API answered 401: forget the key and ask for it again. */
export function refuseOperatorKey(): void {
  replace("", true);
}

/** Call `listener` after every change. The result stops it. */
export function subscribeOperator(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** The query key of an answer that needed the operator key. */
export function operatorKey(session: number, ...parts: readonly unknown[]): readonly unknown[] {
  return [OPERATOR_QUERY, session, ...parts];
}
