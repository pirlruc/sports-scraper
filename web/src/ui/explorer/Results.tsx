import { CalendarDays, LayoutGrid, List, MapPinned } from "lucide-react";

import type { EventSummary } from "../../api/client.ts";
import { EVENT_TYPES, isWide, startsToday, type Filters } from "../../filters.ts";
import { eventTypeLabel, foundLabel, showingLabel, t, viewLabel } from "../../i18n/catalog.ts";
import { TypeIcon } from "../Badges.tsx";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "../States.tsx";
import { choiceClass, QUIET_BUTTON } from "../styles.ts";
import { CalendarView } from "./CalendarView.tsx";
import { EventList } from "./EventCard.tsx";
import { MapView } from "./MapView.tsx";

const VIEWS = [
  ["list", List],
  ["card", LayoutGrid],
  ["calendar", CalendarDays],
  ["map", MapPinned],
] as const;

type Change = (patch: Partial<Filters>) => void;

function isListView(view: Filters["view"]): boolean {
  return view === "list" || view === "card";
}

interface HeaderProps {
  filters: Filters;
  /** The number of races, once the first page came. */
  total: number | null;
  shown: number;
  isError: boolean;
  isFetching: boolean;
  onChange: Change;
}

/** How many races there are, how many are shown, and how to see them. */
export function ResultsHeader({
  filters,
  total,
  shown,
  isError,
  isFetching,
  onChange,
}: HeaderProps) {
  return (
    <div className="relative flex flex-wrap items-center justify-between gap-3 pb-2">
      <div className="flex flex-wrap items-baseline gap-x-3 text-sm text-soft tabular-nums">
        <p data-testid="result-count" aria-live="polite" className="font-semibold text-ink">
          {total === null ? t(isError ? "noAnswer" : "loading") : foundLabel(total)}
        </p>
        {total !== null && shown < total ? (
          <p data-testid="result-window">{showingLabel(shown, total)}</p>
        ) : null}
      </div>
      <div role="group" aria-label={t("viewAs")} className="flex flex-wrap gap-1.5">
        {VIEWS.map(([view, Icon]) => (
          <button
            key={view}
            type="button"
            data-testid={`view-${view}`}
            aria-pressed={filters.view === view}
            onClick={() => onChange({ view })}
            className={choiceClass(filters.view === view, "tab")}
          >
            <Icon aria-hidden="true" className="size-4 max-sm:hidden" />
            {viewLabel(view)}
          </button>
        ))}
      </div>
      {total !== null && isFetching ? (
        <div
          data-testid="refreshing"
          role="status"
          aria-label={t("refreshing")}
          className="absolute inset-x-0 bottom-0 h-0.5 animate-pulse rounded-full bg-accent"
        />
      ) : null}
    </div>
  );
}

interface StateProps {
  filters: Filters;
  isLoading: boolean;
  isError: boolean;
  /** The first page came and held no race. */
  empty: boolean;
  onRetry: () => void;
  onChange: Change;
}

/** Loading, failed, or nothing found. */
export function ResultsState({
  filters,
  isLoading,
  isError,
  empty,
  onRetry,
  onChange,
}: StateProps) {
  return (
    <>
      {isLoading && isListView(filters.view) ? (
        <LoadingPanel testId="loading-skeletons" rows={4} />
      ) : null}
      {isError ? <ErrorPanel testId="error-state" text={t("errorLoad")} onRetry={onRetry} /> : null}
      {empty && !isError ? <EmptyResults filters={filters} onChange={onChange} /> : null}
    </>
  );
}

function EmptyResults({ filters, onChange }: { filters: Filters; onChange: Change }) {
  return (
    <EmptyPanel testId="empty">
      <p>{t("empty")}</p>
      {startsToday(filters) ? (
        <button
          type="button"
          data-testid="show-past"
          onClick={() => onChange({ past: true })}
          className={QUIET_BUTTON}
        >
          {t("showPast")}
        </button>
      ) : null}
    </EmptyPanel>
  );
}

interface ViewProps {
  filters: Filters;
  events: EventSummary[];
  isLoading: boolean;
  isError: boolean;
  onChange: Change;
}

/** The colours of the map and of the month, where the filters that also show them are closed. */
function TypeLegend() {
  return (
    <ul
      data-testid="type-legend"
      aria-label={t("modality")}
      className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-soft lg:hidden"
    >
      {EVENT_TYPES.map((code) => (
        <li key={code} className="inline-flex items-center gap-1.5">
          <TypeIcon code={code} />
          {eventTypeLabel(code)}
        </li>
      ))}
    </ul>
  );
}

/** The races as a list, cards, a month, or a map. */
export function ResultsView({ filters, events, isLoading, isError, onChange }: ViewProps) {
  return (
    <>
      {isWide(filters.view) ? <TypeLegend /> : null}
      {filters.view === "map" ? <MapView events={events} region={filters.region} /> : null}
      {filters.view === "calendar" && !isError ? (
        <CalendarView
          loading={isLoading}
          events={events}
          dateFrom={filters.dateFrom}
          onMonth={(dateFrom, dateTo) => onChange({ dateFrom, dateTo })}
        />
      ) : null}
      {isListView(filters.view) ? <EventList events={events} view={filters.view} /> : null}
    </>
  );
}
