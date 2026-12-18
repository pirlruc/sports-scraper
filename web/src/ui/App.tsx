import { QueryClient, QueryClientProvider, useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { Link, Route, Routes, useParams, useSearchParams } from "react-router";

import type { Api, EventSummary, TrackedSummary } from "../api/client.ts";
import { readFavorites } from "../favorites.ts";
import { fromSearchParams, icsHref, monthBounds, pageLimit, toEventQuery, toSearchParams, type Filters } from "../filters.ts";
import { formatDate, formatEur } from "../format.ts";
import { shareUrl } from "../share.ts";
import { distanceLabel, enrollmentLabel, foundLabel, regionLabel, showingLabel, t, viewLabel } from "../i18n/catalog.ts";
import { partitionEnrollments } from "../windows.ts";
import { gridAnchor, monthGrid } from "../calendar/month.ts";
import { regionBounds } from "../map/bounds.ts";
import { groupByMunicipality } from "../map/groups.ts";
import { mountLeaflet } from "../map/leaflet.ts";
import { readApiKey, writeApiKey } from "../session.ts";
import { Agenda } from "./agenda/Agenda.tsx";
import { Detail } from "./detail/Detail.tsx";
import { NearMe } from "./explorer/NearMe.tsx";
import { LoadMore, QueryControls } from "./explorer/QueryControls.tsx";

function AgendaCount() {
  const [count, setCount] = useState(0);
  useEffect(() => {
    const update = () => setCount(storedCount());
    update();
    window.addEventListener("favoritas", update);
    return () => window.removeEventListener("favoritas", update);
  }, []);
  return <Link to="/agenda" data-testid="agenda-count">{count}</Link>;
}

function storedCount(): number {
  return readFavorites(window.localStorage).length;
}

export function App({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const client = useMemo(
    () => new QueryClient({ defaultOptions: { queries: { retry: false } } }),
    [],
  );
  return (
    <QueryClientProvider client={client}>
      <header>
        <Link to="/" data-testid="nav-explorer">{t("title")}</Link>
        <Link to="/calendar" data-testid="nav-calendar">{t("calendar")}</Link>
        <Link to="/tracked" data-testid="nav-tracked">{t("tracked")}</Link>
        <AgendaCount />
        <button type="button" data-testid="share-search" onClick={() => { void shareUrl(window.location.href, navigator); }}>{t("subscribe")}</button>
      </header>
      <Routes>
        <Route path="/" element={<Explorer api={api} baseUrl={baseUrl} />} />
        <Route path="/events/:id" element={<Detail api={api} baseUrl={baseUrl} />} />
        <Route path="/agenda" element={<Agenda api={api} baseUrl={baseUrl} />} />
        <Route path="/calendar" element={<CalendarPage api={api} baseUrl={baseUrl} />} />
        <Route path="/tracked/:id" element={<Tracked api={api} />} />
        <Route path="/tracked" element={<Tracked api={api} />} />
      </Routes>
    </QueryClientProvider>
  );
}

function Explorer({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const [params, setParams] = useSearchParams();
  const filters = fromSearchParams(params);
  const query = useInfiniteQuery({
    queryKey: ["events", params.toString()],
    initialPageParam: "",
    queryFn: ({ pageParam }) => api.events({ ...toEventQuery(filters, pageParam), ...pageLimit(params) }),
    getNextPageParam: (page) => page.nextCursor ?? undefined,
  });
  const events = query.data?.pages.flatMap((page) => page.items) ?? [];
  const total = query.data?.pages[0]?.total ?? 0;
  return (
    <main>
      <QueryControls filters={filters} onChange={(patch) => setFilters(setParams, filters, patch)} />
      <NearMe api={api} filters={filters} onChange={(patch) => setFilters(setParams, filters, patch)} />
      <Chips filters={filters} onChange={(patch) => setFilters(setParams, filters, patch)} />
      <Views filters={filters} onChange={(view) => setFilters(setParams, filters, { view })} />
      <p data-testid="result-count" aria-live="polite">{foundLabel(total)}</p>
      <p data-testid="result-window">{showingLabel(events.length, total)}</p>
      {events.length === 0 ? <p data-testid="empty">{t("empty")}</p> : null}
      {filters.view === "map" ? (
        <MapView events={events} region={filters.region} onWhole={() => setFilters(setParams, filters, { region: "" })} />
      ) : null}
      {filters.view === "calendar" ? (
        <MonthGrid
          events={events}
          dateFrom={filters.dateFrom}
          onPick={(date) => setFilters(setParams, filters, { dateFrom: date, dateTo: date })}
        />
      ) : null}
      {filters.view === "map" ? null : <EventList events={events} view={filters.view} />}
      <LoadMore visible={query.hasNextPage} onClick={() => { void query.fetchNextPage(); }} />
      <a data-testid="ics-link" href={icsHref(baseUrl, filters)}>{t("subscribe")}</a>
    </main>
  );
}

function Chips({ filters, onChange }: { filters: Filters; onChange: (patch: Partial<Filters>) => void }) {
  const roadOnly = filters.eventTypes.length === 1 && filters.eventTypes[0] === "road";
  const buckets = roadOnly
    ? ["5k", "under_10k", "10k", "15k", "half_marathon", "marathon", "other_road"]
    : ["short_trail", "long_trail", "ultra_trail", "100k_plus", "vertical_km"];
  return (
    <div data-testid="chips">
      {buckets.map((bucket) => (
        <button key={bucket} type="button" data-testid={`bucket-${bucket}`} onClick={() => onChange({ distanceBucket: bucket })}>{distanceLabel(bucket)}</button>
      ))}
      {(["mainland", "madeira", "azores"] as const).map((region) => (
        <button key={region} type="button" data-testid={`region-${region}`} onClick={() => onChange({ region })}>{regionLabel(region)}</button>
      ))}
      <label>
        {t("minKm")}
        <input data-testid="slider-min-km" type="range" min="0" max="200" value={filters.minDistanceKm || "0"} onChange={(event) => onChange({ minDistanceKm: event.target.value })} />
      </label>
      <label>
        {t("minKm")}
        <input data-testid="min-km" value={filters.minDistanceKm} onChange={(event) => onChange({ minDistanceKm: event.target.value })} />
      </label>
      <label>
        {t("maxKm")}
        <input data-testid="slider-max-km" type="range" min="0" max="200" value={filters.maxDistanceKm || "0"} onChange={(event) => onChange({ maxDistanceKm: event.target.value })} />
      </label>
      <label>
        {t("maxKm")}
        <input data-testid="max-km" value={filters.maxDistanceKm} onChange={(event) => onChange({ maxDistanceKm: event.target.value })} />
      </label>
      <label>
        {t("minElev")}
        <input data-testid="slider-min-elev" type="range" min="0" max="5000" value={filters.minElevationM || "0"} onChange={(event) => onChange({ minElevationM: event.target.value })} />
      </label>
      <label>
        {t("minElev")}
        <input data-testid="min-elev" value={filters.minElevationM} onChange={(event) => onChange({ minElevationM: event.target.value })} />
      </label>
      <label>
        {t("district")}
        <input data-testid="district" value={filters.district} onChange={(event) => onChange({ district: event.target.value })} />
      </label>
      <label>
        {t("month")}
        <input data-testid="month" type="month" onChange={(event) => onChange(monthBounds(event.target.value))} />
      </label>
      <label>
        {t("enrollment")}
      <select data-testid="enrollment" value={filters.enrollmentStatus} onChange={(event) => onChange({ enrollmentStatus: event.target.value })}>
        <option value="">{t("enrollment")}</option>
        {["open", "opening_soon", "closing_soon", "sold_out"].map((status) => (
          <option key={status} value={status}>{enrollmentLabel(status)}</option>
        ))}
      </select>
      </label>
      <label>
        {t("certification")}
      <select data-testid="certification" value={filters.certification} onChange={(event) => onChange({ certification: event.target.value })}>
        <option value="">{t("certification")}</option>
        {["ATRP", "FPA_certified", "World_Athletics", "UTMB_Index", "ITRA"].map((name) => (
          <option key={name} value={name}>{name}</option>
        ))}
      </select>
      </label>
    </div>
  );
}

function Views({ filters, onChange }: { filters: Filters; onChange: (view: Filters["view"]) => void }) {
  return (
    <div>
      {(["list", "card", "calendar", "map"] as const).map((view) => (
        <button key={view} type="button" data-testid={`view-${view}`} aria-pressed={filters.view === view} onClick={() => onChange(view)}>{viewLabel(view)}</button>
      ))}
    </div>
  );
}

function EventList({ events, view }: { events: EventSummary[]; view: Filters["view"] }) {
  return (
    <ul data-testid={view === "card" ? "cards" : "list"}>
      {events.map((event) => (
        <li key={event.id}>
          <Link to={`/events/${event.slug}`} data-testid={`event-${event.slug}`}>{event.name}</Link>
          <span>{formatDate(event.start_date)}</span>
          {event.start_time ? <span data-testid={`time-${event.slug}`}>{event.start_time}</span> : null}
          {event.price_min_eur ? (
            <span data-testid={`price-${event.slug}`}>{cardPrice(event.price_min_eur, event.price_max_eur)}</span>
          ) : null}
          {event.distances?.map((row) => (
            <span key={row.id} data-testid={`distance-${row.id}`}>{row.name}</span>
          ))}
          {event.registration_url ? (
            <a data-testid={`register-${event.slug}`} href={event.registration_url}>{t("register")}</a>
          ) : null}
          {event.distance_from_km != null ? (
            <span data-testid={`away-${event.slug}`}>{t("away")} {event.distance_from_km} {t("km")}</span>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

function cardPrice(low: string, high: string | null | undefined): string {
  if (!high || high === low) {
    return formatEur(low);
  }
  return `${formatEur(low)} – ${formatEur(high)}`;
}

function MapView({ events, region, onWhole }: { events: EventSummary[]; region: string; onWhole: () => void }) {
  const { groups, missing } = groupByMunicipality(events);
  const [selected, setSelected] = useState("");
  const chosen = groups.find((group) => group.name === selected);
  return (
    <section>
      <button type="button" data-testid="whole-region" onClick={onWhole}>{t("wholeRegion")}</button>
      <p data-testid="map-missing">{t("missingCoords")}: {missing.length}</p>
      <ul data-testid="map-missing-list">
        {missing.map((event) => (
          <li key={event.id}><Link to={`/events/${event.slug}`}>{event.name}</Link></li>
        ))}
      </ul>
      {groups.map((group) => (
        <button key={group.name} type="button" data-testid={`concelho-${group.name}`} onClick={() => setSelected(group.name)}>
          {group.name} {group.events.length}
        </button>
      ))}
      {chosen ? (
        <ul data-testid="concelho-panel">
          {chosen.events.map((event) => (
            <li key={event.id}><Link to={`/events/${event.slug}`}>{event.name}</Link></li>
          ))}
        </ul>
      ) : null}
      <div
        data-testid="map"
        ref={(node) => {
          const stop = mountLeaflet(node, events, regionBounds(region));
          return () => stop();
        }}
      />
    </section>
  );
}

function MonthGrid({
  events,
  dateFrom,
  onPick,
}: {
  events: EventSummary[];
  dateFrom: string;
  onPick: (date: string) => void;
}) {
  const anchor = gridAnchor(dateFrom, events.map((event) => event.start_date));
  const cells = monthGrid(anchor, events.map((event) => event.start_date));
  return (
    <div data-testid="month-grid">
      {cells.map((cell, index) => (
        cell.date ? (
          <button key={cell.date} type="button" data-testid={`day-${cell.date}`} data-count={cell.count} onClick={() => onPick(cell.date)}>
            {cell.date.slice(-2)} {cell.count > 0 ? "•" : ""}
          </button>
        ) : <span key={`pad-${index}`} />
      ))}
    </div>
  );
}

function CalendarPage({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const [params] = useSearchParams();
  const filters = fromSearchParams(params);
  const query = useQuery({ queryKey: ["enrollments"], queryFn: () => api.enrollments() });
  const groups = partitionEnrollments(query.data ?? []);
  return (
    <main data-testid="calendar-page">
      <h2>{t("openingSoon")}</h2>
      <ul data-testid="opening-soon">
        {groups.opening.map((row) => <li key={row.name}>{row.name}</li>)}
      </ul>
      <h2>{t("closingWeek")}</h2>
      <ul data-testid="closing-week">
        {groups.closing.map((row) => <li key={row.name}>{row.name}</li>)}
      </ul>
      <a data-testid="calendar-ics" href={icsHref(baseUrl, filters)}>{t("subscribe")}</a>
    </main>
  );
}

function Tracked({ api }: { api: Api }) {
  const params = useParams();
  const [name, setName] = useState("Ana Ficticia");
  const [key, setKey] = useState(() => readApiKey(sessionStorage));
  const [created, setCreated] = useState("");
  const summary = useQuery({
    queryKey: ["tracked", params.id, key],
    queryFn: () => api.trackedSummary(key, params.id ?? ""),
    enabled: Boolean(params.id && key),
  });
  return (
    <form
      data-testid="tracked-form"
      onSubmit={(event) => {
        event.preventDefault();
        writeApiKey(sessionStorage, key);
        void api.createTracked(key, name).then((row) => setCreated(row.id));
      }}
    >
      <label>
        {t("apiKey")}
        <input data-testid="api-key" value={key} onChange={(event) => setKey(event.target.value)} />
      </label>
      <label>
        {t("addAthlete")}
        <input data-testid="athlete-name" value={name} onChange={(event) => setName(event.target.value)} />
      </label>
      <button type="submit" data-testid="save-athlete">{t("save")}</button>
      <p data-testid="tracked-id">{created}</p>
      {summary.data ? <TrackedDashboard summary={summary.data} /> : null}
    </form>
  );
}

function TrackedDashboard({ summary }: { summary: TrackedSummary }) {
  return (
    <section data-testid="tracked-dashboard">
      <p data-testid="races">{t("races")}: {summary.races_completed}</p>
      <p data-testid="total-km">{t("totalKm")}: {summary.total_km}</p>
      <p data-testid="gain">{t("elevation")}: {summary.total_elevation_gain_m}</p>
      <p data-testid="podiums">{t("podiums")}: {summary.podiums}</p>
      <p data-testid="pace">{t("pace")}: {summary.average_pace_sec_per_km ?? 0}</p>
    </section>
  );
}

function setFilters(
  setParams: (next: URLSearchParams) => void,
  current: Filters,
  patch: Partial<Filters>,
) {
  setParams(toSearchParams({ ...current, ...patch }));
}
