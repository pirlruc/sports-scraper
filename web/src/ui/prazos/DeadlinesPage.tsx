import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { CalendarPlus, Download } from "lucide-react";
import { useMemo } from "react";
import { Link, useSearchParams } from "react-router";

import { activeFilters } from "../../activeFilters.ts";
import type { Api, EnrollmentRow } from "../../api/client.ts";
import {
  fromSearchParams,
  icsHref,
  subscribeHref,
  toEventQuery,
  toSearchParams,
  type Filters,
} from "../../filters.ts";
import { formatDate, formatEur, formatInstantDay } from "../../format.ts";
import { t } from "../../i18n/catalog.ts";
import { distanceName } from "../../place.ts";
import { mergeDistances, partitionEnrollments } from "../../windows.ts";
import { ActiveFilters } from "../explorer/ActiveFilters.tsx";
import { TypeFilter } from "../explorer/TypeFilter.tsx";
import { TypeBadge } from "../Badges.tsx";
import { typeClass } from "../tones.ts";
import { EmptyPanel, ErrorPanel, LoadingPanel, PageTitle } from "../States.tsx";
import { MAIN_BUTTON, PANEL, QUIET_BUTTON } from "../styles.ts";
import { eventPath } from "../../urls.ts";

export function DeadlinesPage({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const [params, setParams] = useSearchParams();
  const filters = fromSearchParams(params);
  const eventQuery = toEventQuery(filters);
  const query = useQuery({
    queryKey: ["enrollments", eventQuery],
    queryFn: () => api.enrollments(eventQuery),
    placeholderData: keepPreviousData,
  });
  const groups = useMemo(
    () => partitionEnrollments(mergeDistances(query.data ?? [])),
    [query.data],
  );
  const active = activeFilters(filters);
  const change = (patch: Partial<Filters>) => setParams(toSearchParams({ ...filters, ...patch }));
  const feed = icsHref(baseUrl, filters, "enrollments");

  return (
    <main data-testid="calendar-page" className="mx-auto max-w-4xl space-y-6 px-4 py-6">
      <PageTitle name={t("calendar")} />
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-ink">{t("deadlinesTitle")}</h1>
          <p className="text-sm text-soft">
            {t(active.length > 0 ? "deadlinesFiltered" : "deadlinesIntro")}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a data-testid="calendar-subscribe" href={subscribeHref(feed)} className={MAIN_BUTTON}>
            <CalendarPlus aria-hidden="true" className="size-4" />
            {t("subscribeDeadlines")}
          </a>
          <a data-testid="calendar-ics" href={feed} className={QUIET_BUTTON}>
            <Download aria-hidden="true" className="size-4" />
            {t("downloadIcs")}
          </a>
        </div>
      </div>
      <TypeFilter filters={filters} onChange={change} />
      <ActiveFilters items={active} filters={filters} onChange={change} />
      {query.isLoading ? <LoadingPanel testId="deadlines-loading" /> : null}
      {query.isError ? (
        <ErrorPanel
          testId="deadlines-error"
          text={t("errorDeadlines")}
          onRetry={() => {
            void query.refetch();
          }}
        />
      ) : null}
      {query.data ? (
        <>
          <Group
            testId="closing-week"
            title={t("closingWeek")}
            empty={t("noneClosing")}
            rows={groups.closing}
            urgent
          />
          <Group
            testId="opening-soon"
            title={t("openingSoon")}
            empty={t("noneOpening")}
            rows={groups.opening}
          />
          <Group testId="open-now" title={t("openNow")} empty={t("noneOpen")} rows={groups.open} />
        </>
      ) : null}
    </main>
  );
}

function Group({
  testId,
  title,
  empty,
  rows,
  urgent = false,
}: {
  testId: string;
  title: string;
  empty: string;
  rows: EnrollmentRow[];
  urgent?: boolean;
}) {
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-semibold text-ink">
        {title} <span className="text-sm font-medium text-soft tabular-nums">({rows.length})</span>
      </h2>
      {rows.length === 0 ? (
        <EmptyPanel testId={`${testId}-empty`}>{empty}</EmptyPanel>
      ) : (
        <ul data-testid={testId} className={`${PANEL} divide-y divide-line overflow-hidden`}>
          {rows.map((row) => (
            <Row key={row.id} row={row} urgent={urgent} opens={testId === "opening-soon"} />
          ))}
        </ul>
      )}
    </section>
  );
}

function Row({ row, urgent, opens }: { row: EnrollmentRow; urgent: boolean; opens: boolean }) {
  const about = [
    row.start_date ? formatDate(row.start_date) : "",
    row.municipality,
    distanceName(row.distance_name),
  ]
    .filter(Boolean)
    .join(" · ");
  return (
    <li
      className={`${typeClass(row.event_type)} relative flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-l-4 border-l-(--type) px-4 py-3 hover:bg-muted`}
    >
      <div className="min-w-0">
        <Link
          to={eventPath(row.slug)}
          data-testid={`deadline-${row.id}`}
          className="font-semibold break-words text-ink after:absolute after:inset-0 hover:text-link"
        >
          {row.name}
        </Link>
        <p className="flex flex-wrap items-center gap-2 text-sm text-soft">
          <TypeBadge code={row.event_type} />
          {about}
        </p>
      </div>
      <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-soft tabular-nums">
        <span>{row.phase_name}</span>
        {row.price_eur ? (
          <span className="font-semibold text-ink">{formatEur(row.price_eur)}</span>
        ) : null}
        <span
          className={
            urgent ? "rounded-md bg-amber-soft px-2 py-0.5 font-medium text-amber-ink" : ""
          }
        >
          {opens
            ? `${t("opensOn")} ${formatInstantDay(row.opens_at)}`
            : `${t("closesOn")} ${formatInstantDay(row.closes_at)}`}
        </span>
      </p>
    </li>
  );
}
