import { useSyncExternalStore } from "react";

import { operatorSession, subscribeOperator, type OperatorSession } from "../session.ts";

/** The operator session. A page that reads it renders again when the key changes. */
export function useOperator(): OperatorSession {
  return useSyncExternalStore(subscribeOperator, operatorSession, operatorSession);
}
