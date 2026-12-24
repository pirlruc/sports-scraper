import { SlidersHorizontal } from "lucide-react";
import { useState } from "react";
import { flushSync } from "react-dom";

import type { Api, FacetsOut } from "../../api/client.ts";
import type { Filters } from "../../filters.ts";
import { raceCount, t } from "../../i18n/catalog.ts";
import { MAIN_BUTTON, PANEL, QUIET_BUTTON } from "../styles.ts";
import { FilterPanel } from "./FilterPanel.tsx";

interface Props {
  api: Api;
  filters: Filters;
  facets: FacetsOut | undefined;
  activeCount: number;
  /** The number of races, once the first page came. */
  total: number | null;
  onChange: (patch: Partial<Filters>) => void;
  onDone: () => void;
}

/** The filters. On a phone they open over the results and close on them. */
export function FilterDrawer({
  api,
  filters,
  facets,
  activeCount,
  total,
  onChange,
  onDone,
}: Props) {
  const [open, setOpen] = useState(false);
  return (
    <aside className="grid grid-cols-[minmax(0,1fr)] gap-3 lg:sticky lg:top-20 lg:max-h-[calc(100dvh-6rem)] lg:self-start lg:overflow-y-auto">
      <button
        type="button"
        data-testid="toggle-filters"
        aria-expanded={open}
        aria-controls="filters"
        onClick={() => setOpen((prev) => !prev)}
        className={`${QUIET_BUTTON} w-full lg:hidden`}
      >
        <SlidersHorizontal aria-hidden="true" className="size-4" />
        {activeCount > 0 ? `${t("filters")} (${activeCount})` : t("filters")}
      </button>
      <div id="filters" className={`${open ? "block" : "hidden"} ${PANEL} p-4 lg:block`}>
        <FilterPanel api={api} filters={filters} facets={facets} onChange={onChange} />
        <div className="sticky bottom-0 -mx-4 -mb-4 rounded-b-xl border-t border-line bg-surface p-3 lg:hidden">
          <button
            type="button"
            data-testid="see-races"
            onClick={() => {
              // The panel must be gone before the page looks for the place of the results.
              flushSync(() => setOpen(false));
              onDone();
            }}
            className={`${MAIN_BUTTON} w-full`}
          >
            {total === null ? t("loading") : `${t("seeRaces")} ${raceCount(total)}`}
          </button>
        </div>
      </div>
    </aside>
  );
}
