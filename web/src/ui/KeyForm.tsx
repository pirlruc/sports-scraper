import { useState } from "react";
import { t } from "../i18n/catalog.ts";
import { getOperatorKey, setOperatorKey } from "../session.ts";
import { FIELD, MAIN_BUTTON } from "./styles.ts";

/** Ask for the operator key. It stays in memory, so a reload forgets it. */
export function KeyForm({ onKey }: { onKey: (key: string) => void }) {
  const [draft, setDraft] = useState(() => getOperatorKey());
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        setOperatorKey(draft);
        onKey(draft.trim());
      }}
      className="flex flex-wrap items-end gap-3"
    >
      <label className="flex min-w-64 flex-1 flex-col gap-1 text-xs font-medium text-ink">
        {t("operatorKey")}
        <input type="password" data-testid="ops-key-input" value={draft} onChange={(event) => setDraft(event.target.value)} className={FIELD} />
      </label>
      <button type="submit" data-testid="ops-unlock" className={MAIN_BUTTON}>
        {t("unlock")}
      </button>
    </form>
  );
}
