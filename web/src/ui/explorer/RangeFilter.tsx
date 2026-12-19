import { useEffect, useState } from "react";

import { cleanRange, type RangeLimits } from "../../filterRules.ts";
import { t } from "../../i18n/catalog.ts";
import { FIELD } from "../styles.ts";
import { useDebounced } from "../useDebounced.ts";

/** A slider and a number field for one limit. The open end of the scale means no limit. */
export function RangeFilter({
  id,
  label,
  unit,
  limits,
  value,
  clamp = (text) => cleanRange(text, limits),
  onCommit,
}: {
  id: string;
  label: string;
  unit: string;
  limits: RangeLimits;
  value: string;
  clamp?: (text: string) => string;
  onCommit: (value: string) => void;
}) {
  const [draft, setDraft] = useState(value);
  const commit = useDebounced(onCommit);
  const open = String(limits[limits.open]);

  useEffect(() => {
    setDraft(value);
  }, [value]);

  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id}>{label}</label>
      <input
        data-testid={`slider-${id}`}
        type="range"
        className="h-6"
        aria-label={label}
        aria-valuetext={draft === "" ? t("noLimit") : `${draft} ${unit}`}
        min={limits.min}
        max={limits.max}
        step={limits.step}
        value={draft === "" ? open : draft}
        onChange={(event) => {
          const next = clamp(event.target.value);
          setDraft(next);
          commit.later(next);
        }}
      />
      <input
        id={id}
        data-testid={id}
        type="number"
        inputMode="numeric"
        min={limits.min}
        max={limits.max}
        step={limits.step}
        placeholder={`${open} ${unit}`}
        className={FIELD}
        value={draft}
        onChange={(event) => {
          const text = event.target.value;
          setDraft(text);
          // A number still being typed can cross the other limit. Leaving the field settles it.
          if (clamp(text) === cleanRange(text, limits)) {
            commit.later(clamp(text));
          }
        }}
        onBlur={() => {
          const settled = clamp(draft);
          setDraft(settled);
          if (settled !== value) {
            commit.now(settled);
          }
        }}
      />
    </div>
  );
}
