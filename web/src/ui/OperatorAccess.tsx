import { LogOut } from "lucide-react";

import { t } from "../i18n/catalog.ts";
import { clearOperatorKey, type OperatorSession } from "../session.ts";
import { KeyForm } from "./KeyForm.tsx";
import { QUIET_BUTTON } from "./styles.ts";

interface Props {
  operator: OperatorSession;
  /** The page's own call was refused, with a 401 or a 403. */
  refused: boolean;
  testId: string;
}

/** The key form, or, with a key, the way out. A refused key brings the form back with a note. */
export function OperatorAccess({ operator, refused, testId }: Props) {
  const denied = refused || operator.refused;
  return (
    <>
      {operator.key ? <SignOut /> : <KeyForm />}
      {denied ? (
        <p data-testid={testId} role="alert" className="text-sm text-danger-ink">
          {t("keyRefused")}
        </p>
      ) : null}
    </>
  );
}

function SignOut() {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <p data-testid="signed-in" className="text-sm text-soft">
        {t("signedIn")}
      </p>
      <button
        type="button"
        data-testid="sign-out"
        onClick={clearOperatorKey}
        className={QUIET_BUTTON}
      >
        <LogOut aria-hidden="true" className="size-4" />
        {t("signOut")}
      </button>
    </div>
  );
}
