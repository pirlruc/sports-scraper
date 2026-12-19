import { keepPreviousData, useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import type { Api } from "../../api/client.ts";
import { emptyFilters, fromSearchParams, hasActiveFilters, icsHref, isWide, pageLimit, toEventQuery, toSearchParams, type Filters } from "../../filters.ts";
import { foundLabel, showingLabel, t, viewLabel } from "../../i18n/catalog.ts";
import { EventList } from "./EventCard.tsx";
import { FilterChips } from "./FilterChips.tsx";
import { MapView } from "./MapView.tsx";
import { MonthGrid } from "./MonthGrid.tsx";
import { NearMe } from "./NearMe.tsx";
import { LoadMore, QueryControls } from "./QueryControls.tsx";

// A page has 200 races, so this is more than the catalog holds in a year.
const WIDE_PAGES = 8;

export function Explorer({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const [params, setParams] = useSearchParams();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const filters = fromSearchParams(params);
  const latest = useRef(filters);
  useEffect(() => {
    latest.current = fromSearchParams(params);
  }, [params]);

  // Two changes can come before the next render. The second must build on the first.
  function change(patch: Partial<Filters>) {
    latest.current = { ...latest.current, ...patch };
    setParams(toSearchParams(latest.current));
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
  const active = hasActiveFilters(filters);

  return (
    <main className="mx-auto max-w-7xl px-4 py-6">
      <div className="grid gap-6 lg:grid-cols-[280px_1fr]">
        <aside className="space-y-4">
          <div className="flex items-center justify-between lg:hidden">
            <button
              type="button"
              data-testid="toggle-filters"
              aria-expanded={drawerOpen}
              onClick={() => setDrawerOpen((prev) => !prev)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-800"
            >
              {t("filters")}
            </button>
          </div>
          <div className={`${drawerOpen ? "block" : "hidden"} space-y-4 rounded-xl border border-slate-200 bg-white p-4 lg:block`}>
            <NearMe api={api} filters={filters} onChange={change} />
            <FilterChips
              filters={filters}
              facets={facets.data}
              onChange={change}
            />
          </div>
        </aside>

        <section className="space-y-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <QueryControls
              filters={filters}
              facets={facets.data}
              onChange={change}
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3 text-sm text-slate-700">
              <p data-testid="result-count" aria-live="polite" className="font-semibold text-slate-900">
                {foundLabel(total)}
              </p>
              <p data-testid="result-window" className="text-slate-500">
                {showingLabel(events.length, total)}
              </p>
              {active ? (
                <button
                  type="button"
                  data-testid="clear-filters"
                  onClick={() => change({ ...emptyFilters, view: filters.view, sort: filters.sort })}
                  className="rounded-full border border-rose-200 bg-rose-50 px-3 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                >
                  {t("clearFilters")}
                </button>
              ) : null}
            </div>
            <div className="flex flex-wrap gap-1.5">
              {(["list", "card", "calendar", "map"] as const).map((view) => (
                <button
                  key={view}
                  type="button"
                  data-testid={`view-${view}`}
                  aria-pressed={filters.view === view}
                  onClick={() => change({ view })}
                  className={
                    filters.view === view
                      ? "rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white"
                      : "rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  }
                >
                  {viewLabel(view)}
                </button>
              ))}
            </div>
          </div>

          {query.isLoading ? (
            <div data-testid="loading-skeletons" className="space-y-3" aria-busy="true">
              <p className="text-sm text-slate-500">{t("loading")}</p>
              <div className="h-24 animate-pulse rounded-xl bg-slate-200" />
              <div className="h-24 animate-pulse rounded-xl bg-slate-200" />
            </div>
          ) : null}

          {query.isError ? (
            <div data-testid="error-state" role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
              <p>{t("errorLoad")}</p>
              <button
                type="button"
                data-testid="retry-button"
                onClick={() => {
                  void query.refetch();
                }}
                className="mt-2 rounded-lg bg-rose-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-800"
              >
                {t("retry")}
              </button>
            </div>
          ) : null}

          {!query.isLoading && !query.isError && events.length === 0 ? (
            <p data-testid="empty" className="rounded-xl border border-slate-200 bg-white p-6 text-center text-sm text-slate-600">
              {t("empty")}
            </p>
          ) : null}

          {filters.view === "map" ? (
            <MapView
              events={events}
              region={filters.region}
            />
          ) : null}

          {filters.view === "calendar" ? (
            <MonthGrid
              events={events}
              dateFrom={filters.dateFrom}
              onPick={(date) => change({ dateFrom: date, dateTo: date })}
              onMonth={(from, to) => change({ dateFrom: from, dateTo: to })}
            />
          ) : null}

          {filters.view === "map" ? null : <EventList events={events} view={filters.view} />}

          <LoadMore
            visible={hasNextPage && !wantsMore}
            onClick={() => {
              void query.fetchNextPage();
            }}
          />

          <div className="pt-2">
            <a
              data-testid="ics-link"
              href={icsHref(baseUrl, filters)}
              className="text-sm font-medium text-emerald-800 hover:underline"
            >
              {t("subscribe")}
            </a>
          </div>
        </section>
      </div>
    </main>
  );
}
