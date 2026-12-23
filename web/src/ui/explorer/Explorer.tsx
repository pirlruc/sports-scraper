import { CalendarPlus } from "lucide-react";
import { useRef } from "react";
import { useSearchParams } from "react-router";
import { activeFilters } from "../../activeFilters.ts";
import type { Api } from "../../api/client.ts";
import { fromSearchParams, icsHref } from "../../filters.ts";
import { t } from "../../i18n/catalog.ts";
import { PageTitle } from "../States.tsx";
import { PANEL } from "../styles.ts";
import { ActiveFilters } from "./ActiveFilters.tsx";
import { FilterDrawer } from "./FilterDrawer.tsx";
import { LoadMore, QueryControls } from "./QueryControls.tsx";
import { ResultsHeader, ResultsState, ResultsView } from "./Results.tsx";
import { useExplorerQuery, useFilterChange } from "./useExplorerQuery.ts";

export function Explorer({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const [params, setParams] = useSearchParams();
  const filters = fromSearchParams(params);
  const results = useRef<HTMLElement | null>(null);
  const change = useFilterChange(params, setParams);
  const { query, facets, events, total, wantsMore, loaded } = useExplorerQuery(
    api,
    params,
    filters,
  );
  const active = activeFilters(filters);
  const known = loaded ? total : null;

  function showResults() {
    results.current?.focus({ preventScroll: true });
    results.current?.scrollIntoView();
  }

  return (
    <main className="mx-auto max-w-7xl px-4 py-6">
      <PageTitle name={t("pageTitle")} />
      <h1 className="sr-only">{t("pageTitle")}</h1>
      <div className="grid gap-4 lg:gap-6 lg:grid-cols-[18rem_minmax(0,1fr)]">
        <FilterDrawer
          api={api}
          filters={filters}
          facets={facets}
          activeCount={active.length}
          total={known}
          onChange={change}
          onDone={showResults}
        />

        <section
          ref={results}
          tabIndex={-1}
          className="min-w-0 scroll-mt-32 space-y-4 outline-none"
        >
          <div className={`${PANEL} p-4`}>
            <QueryControls filters={filters} facets={facets} onChange={change} />
          </div>

          <ActiveFilters items={active} filters={filters} onChange={change} />

          <ResultsHeader
            filters={filters}
            total={known}
            shown={events.length}
            isError={query.isError}
            isFetching={query.isFetching}
            onChange={change}
          />

          <ResultsState
            filters={filters}
            isLoading={query.isLoading}
            isError={query.isError}
            empty={loaded && events.length === 0}
            onRetry={() => {
              void query.refetch();
            }}
            onChange={change}
          />

          <ResultsView
            filters={filters}
            events={events}
            isLoading={query.isLoading}
            isError={query.isError}
            onChange={change}
          />

          <LoadMore
            visible={query.hasNextPage && !wantsMore}
            onClick={() => {
              void query.fetchNextPage();
            }}
          />

          <a
            data-testid="ics-link"
            href={icsHref(baseUrl, filters)}
            className="inline-flex min-h-11 items-center gap-2 text-sm font-medium text-link hover:underline"
          >
            <CalendarPlus aria-hidden="true" className="size-4" />
            {t("subscribe")}
          </a>
        </section>
      </div>
    </main>
  );
}
