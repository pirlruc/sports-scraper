import { useEffect, useState } from "react";

import { hasOrigin } from "../../filterRules.ts";
import { SORTS, parseSort, type Filters } from "../../filters.ts";
import { sortLabel, t } from "../../i18n/catalog.ts";
import { FIELD, FIELD_LABEL, QUIET_BUTTON } from "../styles.ts";
import { useDebounced } from "../useDebounced.ts";

/** The search and the order. They change what is on the screen, so they stay above it. */
export function QueryControls({
  filters,
  onChange,
}: {
  filters: Filters;
  onChange: (patch: Partial<Filters>) => void;
}) {
  const [searchText, setSearchText] = useState(filters.q);
  const search = useDebounced((q) => onChange({ q }));

  useEffect(() => {
    setSearchText(filters.q);
  }, [filters.q]);

  return (
    <div data-testid="query-controls" className="flex flex-wrap items-end gap-3">
      <label className={`${FIELD_LABEL} min-w-full flex-1 sm:min-w-56`}>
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
      <label className={`${FIELD_LABEL} min-w-0 flex-1 sm:max-w-44`}>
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
