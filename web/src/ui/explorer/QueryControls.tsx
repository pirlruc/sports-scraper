import { useEffect, useState } from "react";
import type { FacetsOut } from "../../api/client.ts";
import { withEventTypes } from "../../filterRules.ts";
import { EVENT_TYPES, SORTS, isEventType, parseSort, toggleCode, type EventTypeCode, type Filters } from "../../filters.ts";
import { eventTypeLabel, sortLabel, t } from "../../i18n/catalog.ts";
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

function pillClass(active: boolean): string {
  return active
    ? "min-h-11 rounded-lg border border-emerald-800 bg-emerald-800 px-3 text-xs font-semibold text-white"
    : "min-h-11 rounded-lg border border-slate-300 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-50";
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
        <label className="flex min-w-56 flex-1 flex-col gap-1 text-xs font-medium text-slate-700">
          {t("search")}
          <input
            data-testid="search"
            placeholder={t("search")}
            className="min-h-11 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900"
            value={searchText}
            onChange={(event) => {
              setSearchText(event.target.value);
              search.later(event.target.value);
            }}
          />
        </label>
        <label className="flex w-36 flex-col gap-1 text-xs font-medium text-slate-700">
          {t("priceMax")}
          <input
            data-testid="price-max"
            type="number"
            inputMode="decimal"
            min="0"
            step="0.5"
            placeholder={t("noPriceLimit")}
            className="min-h-11 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900"
            value={priceText}
            onChange={(event) => {
              setPriceText(event.target.value);
              price.later(event.target.value);
            }}
          />
        </label>
        <label className="flex w-44 flex-col gap-1 text-xs font-medium text-slate-700">
          {t("sort")}
          <select
            data-testid="sort"
            className="min-h-11 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900"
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

      <nav data-testid="tabs" className="flex flex-wrap gap-1.5">
        {EVENT_TYPES.map((code) => {
          const active = filters.eventTypes.includes(code);
          return (
            <button
              key={code}
              type="button"
              className={pillClass(active)}
              data-testid={TYPE_TEST_ID[code]}
              aria-pressed={active}
              onClick={() => onChange(withEventTypes(filters, toggleCode(filters.eventTypes, code).filter(isEventType)))}
            >
              {eventTypeLabel(code)}
              {facetCount(facets?.event_type, code)}
            </button>
          );
        })}
        <button
          type="button"
          className={pillClass(filters.eventTypes.length === 0)}
          data-testid="tab-all"
          aria-pressed={filters.eventTypes.length === 0}
          onClick={() => onChange({ eventTypes: [] })}
        >
          {t("tabAll")}
        </button>
      </nav>

      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          className={pillClass(filters.weekend)}
          data-testid="weekend"
          aria-pressed={filters.weekend}
          onClick={() => onChange({ weekend: !filters.weekend })}
        >
          {t("weekend")}
        </button>
        <button
          type="button"
          className={pillClass(filters.youth)}
          data-testid="youth"
          aria-pressed={filters.youth}
          onClick={() => onChange({ youth: !filters.youth })}
        >
          {t("youth")}
        </button>
        <button
          type="button"
          className={pillClass(filters.hasResultsLink)}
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
      className="mt-4 min-h-11 w-full rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
    >
      {t("loadMore")}
    </button>
  );
}
