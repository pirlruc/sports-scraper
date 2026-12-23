import { X } from "lucide-react";

import type { ActiveFilter } from "../../activeFilters.ts";
import { emptyFilters, type Filters } from "../../filters.ts";
import { t } from "../../i18n/catalog.ts";

/** One removable chip for each filter in use, and a way to clear them all. */
export function ActiveFilters({
  items,
  filters,
  onChange,
}: {
  items: ActiveFilter[];
  filters: Filters;
  onChange: (patch: Partial<Filters>) => void;
}) {
  if (items.length === 0) {
    return null;
  }
  return (
    <ul
      data-testid="active-filters"
      aria-label={t("filters")}
      className="flex flex-wrap items-center gap-1.5"
    >
      {items.map((item) => (
        <li key={item.key} className="max-w-full">
          <button
            type="button"
            data-testid={`active-${item.key}`}
            aria-label={`${t("removeFilter")}: ${item.label}`}
            onClick={() => onChange(item.patch)}
            className="inline-flex min-h-9 max-w-full items-center gap-1.5 rounded-full border border-accent bg-accent-soft pr-2 pl-3 text-xs font-medium text-link hover:bg-strong"
          >
            <span className="truncate">{item.label}</span>
            <X aria-hidden="true" className="size-3.5 shrink-0" />
          </button>
        </li>
      ))}
      <li>
        <button
          type="button"
          data-testid="clear-filters"
          onClick={() => onChange({ ...emptyFilters, view: filters.view, sort: filters.sort })}
          className="min-h-9 rounded-full px-3 text-xs font-semibold text-danger-ink hover:bg-danger-soft"
        >
          {t("clearAll")}
        </button>
      </li>
    </ul>
  );
}
