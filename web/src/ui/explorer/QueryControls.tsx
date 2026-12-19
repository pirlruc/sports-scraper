import { useEffect, useState } from "react";
import type { FacetsOut } from "../../api/client.ts";
import { withEventTypes } from "../../filterRules.ts";
import { EVENT_TYPES, SORTS, isEventType, parseSort, toggleCode, type EventTypeCode, type Filters } from "../../filters.ts";
import { eventTypeLabel, sortLabel, t } from "../../i18n/catalog.ts";
import { choiceClass, FIELD, QUIET_BUTTON } from "../styles.ts";
import { useDebounced } from "../useDebounced.ts";

const TYPE_TEST_ID: Record<EventTypeCode, string> = {
  road: "tab-road",
  trail: "tab-trail",
  walk: "type-walk",
  cross_country: "type-cross",
  track: "type-track",
  ocr: "type-ocr",
};

/** A negative price means nothing, so it sets no limit. */
function cleanPrice(text: string): string {
  return Number(text) >= 0 ? text : "";
}

function facetCount(items: { key: string; count: number }[] | undefined, key: string): string {
  const found = items?.find((item) => item.key === key);
  return found === undefined ? "" : ` (${found.count})`;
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
            {SORTS.map((code) => (
              <option key={code} value={code}>
                {sortLabel(code)}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div role="group" aria-label={t("modality")} data-testid="tabs" className="flex gap-1.5 max-sm:-mx-4 max-sm:overflow-x-auto max-sm:px-4 max-sm:py-1 sm:flex-wrap">
        <button
          type="button"
          className={choiceClass(filters.eventTypes.length === 0, "tab")}
          data-testid="tab-all"
          aria-pressed={filters.eventTypes.length === 0}
          onClick={() => onChange({ eventTypes: [] })}
        >
          {t("tabAll")}
        </button>
        {EVENT_TYPES.map((code) => {
          const active = filters.eventTypes.includes(code);
          return (
            <button
              key={code}
              type="button"
              className={choiceClass(active, "tab")}
              data-testid={TYPE_TEST_ID[code]}
              aria-pressed={active}
              onClick={() => onChange(withEventTypes(filters, toggleCode(filters.eventTypes, code).filter(isEventType)))}
            >
              {eventTypeLabel(code)}
              {facetCount(facets?.event_type, code)}
            </button>
          );
        })}
      </div>

      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          className={choiceClass(filters.weekend, "tab")}
          data-testid="weekend"
          aria-pressed={filters.weekend}
          onClick={() => onChange({ weekend: !filters.weekend })}
        >
          {t("weekend")}
        </button>
        <button
          type="button"
          className={choiceClass(filters.youth, "tab")}
          data-testid="youth"
          aria-pressed={filters.youth}
          onClick={() => onChange({ youth: !filters.youth })}
        >
          {t("youth")}
        </button>
        <button
          type="button"
          className={choiceClass(filters.hasResultsLink, "tab")}
          data-testid="has-results"
          aria-pressed={filters.hasResultsLink}
          onClick={() => onChange({ hasResultsLink: !filters.hasResultsLink })}
        >
          {t("hasResults")}
        </button>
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
