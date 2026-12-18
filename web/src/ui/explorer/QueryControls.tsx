import {
  EVENT_TYPES,
  SORTS,
  isEventType,
  parseSort,
  toggleCode,
  type EventTypeCode,
  type Filters,
} from "../../filters.ts";
import { eventTypeLabel, sortLabel, t } from "../../i18n/catalog.ts";

const TYPE_TEST_ID: Record<EventTypeCode, string> = {
  road: "tab-road",
  trail: "tab-trail",
  walk: "type-walk",
  cross_country: "type-cross",
  track: "type-track",
  ocr: "type-ocr",
};

export function QueryControls({
  filters,
  onChange,
}: {
  filters: Filters;
  onChange: (patch: Partial<Filters>) => void;
}) {
  return (
    <div data-testid="query-controls">
      <label>
        {t("search")}
        <input data-testid="search" value={filters.q} onChange={(event) => onChange({ q: event.target.value })} />
      </label>
      <nav data-testid="tabs">
        {EVENT_TYPES.map((code) => (
          <button
            key={code}
            type="button"
            className="min-h-11 px-3"
            data-testid={TYPE_TEST_ID[code]}
            aria-pressed={filters.eventTypes.includes(code)}
            onClick={() => onChange({ eventTypes: toggleCode(filters.eventTypes, code).filter(isEventType) })}
          >
            {eventTypeLabel(code)}
          </button>
        ))}
        <button
          type="button"
          className="min-h-11 px-3"
          data-testid="tab-all"
          onClick={() => onChange({ eventTypes: [] })}
        >
          {t("tabAll")}
        </button>
      </nav>
      <button
        type="button"
        className="min-h-11 px-3"
        data-testid="weekend"
        aria-pressed={filters.weekend}
        onClick={() => onChange({ weekend: !filters.weekend })}
      >
        {t("weekend")}
      </button>
      <button
        type="button"
        className="min-h-11 px-3"
        data-testid="youth"
        aria-pressed={filters.youth}
        onClick={() => onChange({ youth: !filters.youth })}
      >
        {t("youth")}
      </button>
      <button
        type="button"
        className="min-h-11 px-3"
        data-testid="has-results"
        aria-pressed={filters.hasResultsLink}
        onClick={() => onChange({ hasResultsLink: !filters.hasResultsLink })}
      >
        {t("hasResults")}
      </button>
      <label>
        {t("priceMax")}
        <input
          data-testid="price-max"
          inputMode="decimal"
          value={filters.priceMaxEur}
          onChange={(event) => onChange({ priceMaxEur: event.target.value })}
        />
      </label>
      <label>
        {t("sort")}
        <select
          data-testid="sort"
          value={filters.sort}
          onChange={(event) => onChange({ sort: parseSort(event.target.value) })}
        >
          {SORTS.map((code) => (
            <option key={code} value={code}>{sortLabel(code)}</option>
          ))}
        </select>
      </label>
    </div>
  );
}

export function LoadMore({ visible, onClick }: { visible: boolean; onClick: () => void }) {
  if (!visible) {
    return null;
  }
  return (
    <button type="button" className="min-h-11 px-4" data-testid="load-more" onClick={onClick}>
      {t("loadMore")}
    </button>
  );
}
