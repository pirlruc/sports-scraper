import { useEffect, useState } from "react";

import type { Filters } from "../../filters.ts";
import { t } from "../../i18n/catalog.ts";
import { FIELD, FIELD_LABEL } from "../styles.ts";
import { useDebounced } from "../useDebounced.ts";

/** A negative price means nothing, so it sets no limit. */
function cleanPrice(text: string): string {
  return Number(text) >= 0 ? text : "";
}

export function PriceFilter({
  value,
  onChange,
}: {
  value: string;
  onChange: (patch: Partial<Filters>) => void;
}) {
  const [draft, setDraft] = useState(value);
  const price = useDebounced((text) => onChange({ priceMaxEur: cleanPrice(text) }));

  useEffect(() => {
    setDraft(value);
  }, [value]);

  return (
    <label className={FIELD_LABEL}>
      {t("priceMax")}
      <input
        data-testid="price-max"
        type="number"
        inputMode="decimal"
        min="0"
        step="0.5"
        placeholder={t("noPriceLimit")}
        className={FIELD}
        value={draft}
        onChange={(event) => {
          setDraft(event.target.value);
          price.later(event.target.value);
        }}
      />
    </label>
  );
}
