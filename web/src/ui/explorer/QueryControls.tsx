import { useEffect, useState } from "react";
import type { FacetsOut } from "../../api/client.ts";
import { hasOrigin } from "../../filterRules.ts";
import { SORTS, parseSort, type Filters } from "../../filters.ts";
import { sortLabel, t } from "../../i18n/catalog.ts";
import { isQuickDate, QUICK_DATES, toggleQuickDate } from "../../quickDates.ts";
import { choiceClass, FIELD, QUIET_BUTTON, SCROLL_ROW } from "../styles.ts";
import { useDebounced } from "../useDebounced.ts";
import { TypeFilter } from "./TypeFilter.tsx";

const TOGGLES = [
  ["youth", "youth", "youth"],
  ["hasResultsLink", "has-results", "hasResults"],
  ["past", "include-past", "withPast"],
] as const;

/** A negative price means nothing, so it sets no limit. */
function cleanPrice(text: string): string {
  return Number(text) >= 0 ? text : "";
}

export function QueryControls({
  filters,
  facets,
  onChange,
}: {
  filters: Filters;
  facets?: FacetsOut;
  onChange: (patch: Partial<Filters>) => void;
}) {
  const [searchText, setSearchText] = useState(filters.q);
  const [priceText, setPriceText] = useState(filters.priceMaxEur);
  const search = useDebounced((q) => onChange({ q }));
  const price = useDebounced((text) => onChange({ priceMaxEur: cleanPrice(text) }));

  useEffect(() => {
    setSearchText(filters.q);
  }, [filters.q]);

  useEffect(() => {
    setPriceText(filters.priceMaxEur);
  }, [filters.priceMaxEur]);

  return (
    <div data-testid="query-controls" className="space-y-3">
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex min-w-full flex-1 sm:min-w-56 flex-col gap-1 text-xs font-medium text-soft">
          {t("search")}
          <input
            data-testid="search"
            type="search"
            placeholder={t("searchExample")}
            className={FIELD}
            value={searchText}
            onChange={(event) => {
              setSearchText(event.target.value);
              search.later(event.target.value);
            }}
          />
        </label>
        <label className="flex min-w-0 flex-1 flex-col sm:max-w-36 gap-1 text-xs font-medium text-soft">
          {t("priceMax")}
          <input
            data-testid="price-max"
            type="number"
            inputMode="decimal"
            min="0"
            step="0.5"
            placeholder={t("noPriceLimit")}
            className={FIELD}
            value={priceText}
            onChange={(event) => {
              setPriceText(event.target.value);
              price.later(event.target.value);
            }}
          />
        </label>
        <label className="flex min-w-0 flex-1 flex-col sm:max-w-44 gap-1 text-xs font-medium text-soft">
          {t("sort")}
          <select
            data-testid="sort"
            className={FIELD}
            value={filters.sort}
            onChange={(event) => onChange({ sort: parseSort(event.target.value) })}
          >
            {SORTS.filter((code) => code !== "near" || hasOrigin(filters)).map((code) => (
              <option key={code} value={code}>
                {sortLabel(code)}
              </option>
            ))}
          </select>
        </label>
      </div>

      <TypeFilter filters={filters} facets={facets} onChange={onChange} />

      <div className={SCROLL_ROW}>
        {QUICK_DATES.map((code) => (
          <button
            key={code}
            type="button"
            className={choiceClass(isQuickDate(code, filters))}
            data-testid={code}
            aria-pressed={isQuickDate(code, filters)}
            onClick={() => onChange(toggleQuickDate(code, filters))}
          >
            {t(code)}
          </button>
        ))}
        <span aria-hidden="true" className="mx-1 w-px self-stretch bg-line max-sm:hidden" />
        {TOGGLES.map(([key, testId, label]) => (
          <button
            key={key}
            type="button"
            className={choiceClass(filters[key])}
            data-testid={testId}
            aria-pressed={filters[key]}
            onClick={() => onChange({ [key]: !filters[key] })}
          >
            {t(label)}
          </button>
        ))}
      </div>
    </div>
  );
}

export function LoadMore({ visible, onClick }: { visible: boolean; onClick: () => void }) {
  if (!visible) {
    return null;
  }
  return (
    <button
      type="button"
      data-testid="load-more"
      onClick={onClick}
      className={`${QUIET_BUTTON} w-full`}
    >
      {t("loadMore")}
    </button>
  );
}
