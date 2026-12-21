import { keepPreviousData, useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { CalendarDays, CalendarPlus, LayoutGrid, List, MapPinned, SlidersHorizontal } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import { activeFilters } from "../../activeFilters.ts";
import type { Api } from "../../api/client.ts";
import { fromSearchParams, icsHref, isWide, pageLimit, startsToday, toEventQuery, toSearchParams, type Filters } from "../../filters.ts";
import { foundLabel, raceCount, showingLabel, t, viewLabel } from "../../i18n/catalog.ts";
import { EmptyPanel, ErrorPanel, LoadingPanel, PageTitle } from "../States.tsx";
import { choiceClass, MAIN_BUTTON, PANEL, QUIET_BUTTON } from "../styles.ts";
import { EventList } from "./EventCard.tsx";
import { ActiveFilters } from "./ActiveFilters.tsx";
import { CalendarView } from "./CalendarView.tsx";
import { FilterChips } from "./FilterChips.tsx";
import { MapView } from "./MapView.tsx";
import { LoadMore, QueryControls } from "./QueryControls.tsx";

// A page has 200 races, so this is more than the catalog holds in a year.
const WIDE_PAGES = 8;

const VIEWS = [["list", List], ["card", LayoutGrid], ["calendar", CalendarDays], ["map", MapPinned]] as const;

export function Explorer({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const [params, setParams] = useSearchParams();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const filters = fromSearchParams(params);
  const results = useRef<HTMLElement | null>(null);
  const latest = useRef(filters);
  useEffect(() => {
    latest.current = fromSearchParams(params);
  }, [params]);

  // Two changes can come before the next render. The second must build on the first.
  function change(patch: Partial<Filters>) {
    latest.current = { ...latest.current, ...patch };
    setParams(toSearchParams(latest.current));
  }

  function closeDrawer() {
    setDrawerOpen(false);
    results.current?.focus({ preventScroll: true });
    results.current?.scrollIntoView();
  }

  const eventQuery = { ...toEventQuery(filters), ...pageLimit(params) };
  const query = useInfiniteQuery({
    queryKey: ["events", eventQuery],
    placeholderData: keepPreviousData,
    initialPageParam: "",
    queryFn: ({ pageParam }) => api.events(pageParam ? { ...eventQuery, cursor: pageParam } : eventQuery),
    getNextPageParam: (page) => page.nextCursor ?? undefined,
  });
  const facets = useQuery({
    queryKey: ["facets", toEventQuery(filters)],
    queryFn: () => api.facets(toEventQuery(filters)),
    placeholderData: keepPreviousData,
  });

  const pages = query.data?.pages;
  const events = useMemo(() => pages?.flatMap((page) => page.items) ?? [], [pages]);
  const { hasNextPage, isFetching, fetchNextPage } = query;
  const wantsMore = isWide(filters.view) && hasNextPage && (pages?.length ?? 0) < WIDE_PAGES;
  useEffect(() => {
    if (wantsMore && !isFetching) {
      void fetchNextPage();
    }
  }, [wantsMore, isFetching, fetchNextPage]);
  const total = query.data?.pages[0]?.total ?? 0;
  const active = activeFilters(filters);

  const loaded = query.data !== undefined;
  const isList = filters.view === "list" || filters.view === "card";

  return (
    <main className="mx-auto max-w-7xl px-4 py-6">
      <PageTitle name={t("pageTitle")} />
      <h1 className="sr-only">{t("pageTitle")}</h1>
      <div className="grid gap-4 lg:gap-6 lg:grid-cols-[18rem_minmax(0,1fr)]">
        <aside className="grid gap-3 lg:sticky lg:top-20 lg:max-h-[calc(100dvh-6rem)] lg:self-start lg:overflow-y-auto">
          <button
            type="button"
            data-testid="toggle-filters"
            aria-expanded={drawerOpen}
            aria-controls="filters"
            onClick={() => setDrawerOpen((prev) => !prev)}
            className={`${QUIET_BUTTON} w-full lg:hidden`}
          >
            <SlidersHorizontal aria-hidden="true" className="size-4" />
            {active.length > 0 ? `${t("filters")} (${active.length})` : t("filters")}
          </button>
          <div id="filters" className={`${drawerOpen ? "block" : "hidden"} ${PANEL} p-4 lg:block`}>
            <FilterChips api={api} filters={filters} facets={facets.data} onChange={change} />
            <div className="sticky bottom-0 -mx-4 -mb-4 rounded-b-xl border-t border-line bg-surface p-3 lg:hidden">
              <button type="button" data-testid="see-races" onClick={closeDrawer} className={`${MAIN_BUTTON} w-full`}>
                {loaded ? `${t("seeRaces")} ${raceCount(total)}` : t("loading")}
              </button>
            </div>
          </div>
        </aside>

        <section ref={results} tabIndex={-1} className="min-w-0 scroll-mt-32 space-y-4 outline-none">
          <div className={`${PANEL} p-4`}>
            <QueryControls filters={filters} facets={facets.data} onChange={change} />
          </div>

          <ActiveFilters items={active} filters={filters} onChange={change} />

          <div className="relative flex flex-wrap items-center justify-between gap-3 pb-2">
            <div className="flex flex-wrap items-baseline gap-x-3 text-sm text-soft tabular-nums">
              <p data-testid="result-count" aria-live="polite" className="font-semibold text-ink">
                {loaded ? foundLabel(total) : t(query.isError ? "noAnswer" : "loading")}
              </p>
              {loaded && events.length < total ? <p data-testid="result-window">{showingLabel(events.length, total)}</p> : null}
            </div>
            <div role="group" aria-label={t("viewAs")} className="flex flex-wrap gap-1.5">
              {VIEWS.map(([view, Icon]) => (
                <button
                  key={view}
                  type="button"
                  data-testid={`view-${view}`}
                  aria-pressed={filters.view === view}
                  onClick={() => change({ view })}
                  className={choiceClass(filters.view === view, "tab")}
                >
                  <Icon aria-hidden="true" className="size-4 max-sm:hidden" />
                  {viewLabel(view)}
                </button>
              ))}
            </div>
            {loaded && isFetching ? (
              <div data-testid="refreshing" role="status" aria-label={t("refreshing")} className="absolute inset-x-0 bottom-0 h-0.5 animate-pulse rounded-full bg-accent" />
            ) : null}
          </div>

          {query.isLoading && isList ? <LoadingPanel testId="loading-skeletons" rows={4} /> : null}

          {query.isError ? (
            <ErrorPanel
              testId="error-state"
              text={t("errorLoad")}
              onRetry={() => {
                void query.refetch();
              }}
            />
          ) : null}

          {loaded && !query.isError && events.length === 0 ? (
            <EmptyPanel testId="empty">
              <p>{t("empty")}</p>
              {startsToday(filters) ? (
                <button type="button" data-testid="show-past" onClick={() => change({ past: true })} className={QUIET_BUTTON}>
                  {t("showPast")}
                </button>
              ) : null}
            </EmptyPanel>
          ) : null}

          {filters.view === "map" ? <MapView events={events} region={filters.region} /> : null}

          {filters.view === "calendar" && !query.isError ? (
            <CalendarView loading={query.isLoading} events={events} dateFrom={filters.dateFrom} onMonth={(dateFrom, dateTo) => change({ dateFrom, dateTo })} />
          ) : null}

          {isList ? <EventList events={events} view={filters.view} /> : null}

          <LoadMore
            visible={hasNextPage && !wantsMore}
            onClick={() => {
              void query.fetchNextPage();
            }}
          />

          <a data-testid="ics-link" href={icsHref(baseUrl, filters)} className="inline-flex min-h-11 items-center gap-2 text-sm font-medium text-link hover:underline">
            <CalendarPlus aria-hidden="true" className="size-4" />
            {t("subscribe")}
          </a>
        </section>
      </div>
    </main>
  );
}
