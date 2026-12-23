import {
  keepPreviousData,
  useInfiniteQuery,
  useQuery,
  type InfiniteData,
} from "@tanstack/react-query";
import { useEffect, useMemo, useRef } from "react";
import type { SetURLSearchParams } from "react-router";

import type { Api, EventPage } from "../../api/client.ts";
import {
  fromSearchParams,
  isWide,
  pageLimit,
  toEventQuery,
  toSearchParams,
  type Filters,
} from "../../filters.ts";

// A page has 200 races, so this is more than the catalog holds in a year.
const WIDE_PAGES = 8;

/** Two changes can come before the next render. The second must build on the first. */
export function useFilterChange(
  params: URLSearchParams,
  setParams: SetURLSearchParams,
): (patch: Partial<Filters>) => void {
  const latest = useRef(fromSearchParams(params));
  useEffect(() => {
    latest.current = fromSearchParams(params);
  }, [params]);
  return (patch) => {
    latest.current = { ...latest.current, ...patch };
    setParams(toSearchParams(latest.current));
  };
}

function totalOf(data: InfiniteData<EventPage> | undefined): number {
  return data?.pages[0]?.total ?? 0;
}

/** The map and the month fetch more pages by themselves, up to a limit. */
function wantsMorePages(
  view: Filters["view"],
  hasNextPage: boolean,
  pages: readonly EventPage[] | undefined,
): boolean {
  return isWide(view) && hasNextPage && (pages?.length ?? 0) < WIDE_PAGES;
}

/** The races and the facets for the filters in the address. */
export function useExplorerQuery(api: Api, params: URLSearchParams, filters: Filters) {
  const eventQuery = { ...toEventQuery(filters), ...pageLimit(params) };
  const query = useInfiniteQuery({
    queryKey: ["events", eventQuery],
    placeholderData: keepPreviousData,
    initialPageParam: "",
    queryFn: ({ pageParam }) =>
      api.events(pageParam ? { ...eventQuery, cursor: pageParam } : eventQuery),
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
  const wantsMore = wantsMorePages(filters.view, hasNextPage, pages);
  useEffect(() => {
    if (wantsMore && !isFetching) {
      void fetchNextPage();
    }
  }, [wantsMore, isFetching, fetchNextPage]);

  return {
    query,
    facets: facets.data,
    events,
    total: totalOf(query.data),
    wantsMore,
    loaded: query.data !== undefined,
  };
}
