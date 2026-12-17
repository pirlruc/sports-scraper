import { QueryClient, QueryClientProvider, useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link, Route, Routes, useParams, useSearchParams } from "react-router";

import type { Api, EventDetail, EventSummary, ResultRow, TrackedSummary } from "../api/client.ts";
import { readFavorites } from "../favorites.ts";
import { fromSearchParams, icsHref, monthBounds, toEventQuery, toSearchParams, type Filters } from "../filters.ts";
import { formatDate, formatEur } from "../format.ts";
import { shareUrl } from "../share.ts";
import { elevationSamples, previewPath } from "../gpx.ts";
import { distanceLabel, enrollmentLabel, foundLabel, regionLabel, showingLabel, t, viewLabel } from "../i18n/catalog.ts";
import { partitionEnrollments } from "../windows.ts";
import { placedEvents, regionBounds } from "../map/bounds.ts";
import { mountLeaflet } from "../map/leaflet.ts";
import { readApiKey, writeApiKey } from "../session.ts";
import { LoadMore, QueryControls } from "./explorer/QueryControls.tsx";

function favoriteCount(): number {
  if (typeof localStorage === "undefined") {
    return 0;
  }
  return readFavorites(localStorage).length;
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
        <span data-testid="agenda-count">{favoriteCount()}</span>
        <button type="button" data-testid="share-search" onClick={() => { void shareUrl(window.location.href, navigator); }}>{t("subscribe")}</button>
      </header>
      <Routes>
        <Route path="/" element={<Explorer api={api} baseUrl={baseUrl} />} />
        <Route path="/events/:id" element={<Detail api={api} />} />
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
    queryFn: ({ pageParam }) => api.events(toEventQuery(filters, pageParam)),
    getNextPageParam: (page) => page.nextCursor ?? undefined,
  });
  const events = query.data?.pages.flatMap((page) => page.items) ?? [];
  const total = query.data?.pages[0]?.total ?? 0;
  return (
    <main>
      <QueryControls filters={filters} onChange={(patch) => setFilters(setParams, filters, patch)} />
      <Chips filters={filters} onChange={(patch) => setFilters(setParams, filters, patch)} />
      <Views filters={filters} onChange={(view) => setFilters(setParams, filters, { view })} />
      <p data-testid="result-count" aria-live="polite">{foundLabel(total)}</p>
      <p data-testid="result-window">{showingLabel(events.length, total)}</p>
      {events.length === 0 ? <p data-testid="empty">{t("empty")}</p> : null}
      {filters.view === "map" ? <MapView events={events} region={filters.region} /> : <EventList events={events} view={filters.view} />}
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
      <input data-testid="slider-min-km" type="range" min="0" max="200" value={filters.minDistanceKm || "0"} onChange={(event) => onChange({ minDistanceKm: event.target.value })} />
      <input data-testid="min-km" value={filters.minDistanceKm} onChange={(event) => onChange({ minDistanceKm: event.target.value })} />
      <input data-testid="slider-max-km" type="range" min="0" max="200" value={filters.maxDistanceKm || "0"} onChange={(event) => onChange({ maxDistanceKm: event.target.value })} />
      <input data-testid="max-km" value={filters.maxDistanceKm} onChange={(event) => onChange({ maxDistanceKm: event.target.value })} />
      <input data-testid="slider-min-elev" type="range" min="0" max="5000" value={filters.minElevationM || "0"} onChange={(event) => onChange({ minElevationM: event.target.value })} />
      <input data-testid="min-elev" value={filters.minElevationM} onChange={(event) => onChange({ minElevationM: event.target.value })} />
      <input data-testid="district" value={filters.district} placeholder={t("district")} onChange={(event) => onChange({ district: event.target.value })} />
      <input data-testid="month" type="month" onChange={(event) => onChange(monthBounds(event.target.value))} />
      <select data-testid="enrollment" value={filters.enrollmentStatus} onChange={(event) => onChange({ enrollmentStatus: event.target.value })}>
        <option value="">{t("enrollment")}</option>
        {["open", "opening_soon", "closing_soon", "sold_out"].map((status) => (
          <option key={status} value={status}>{enrollmentLabel(status)}</option>
        ))}
      </select>
      <select data-testid="certification" value={filters.certification} onChange={(event) => onChange({ certification: event.target.value })}>
        <option value="">{t("certification")}</option>
        {["ATRP", "FPA_certified", "World_Athletics", "UTMB_Index", "ITRA"].map((name) => (
          <option key={name} value={name}>{name}</option>
        ))}
      </select>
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

function MapView({ events, region }: { events: EventSummary[]; region: string }) {
  const { placed, missing } = placedEvents(events);
  return (
    <section>
      <p data-testid="map-missing">{t("missingCoords")}: {missing}</p>
      <div
        data-testid="map"
        ref={(node) => {
          const stop = mountLeaflet(node, placed, regionBounds(region));
          return () => stop();
        }}
      />
    </section>
  );
}

function Detail({ api }: { api: Api }) {
  const params = useParams();
  const [picked, setPicked] = useState("");
  const [tab, setTab] = useState("info");
  const query = useQuery({
    queryKey: ["event", params.id],
    queryFn: () => api.event(params.id ?? ""),
  });
  const event = query.data;
  const results = useQuery({
    queryKey: ["results", params.id, tab],
    queryFn: () => api.results(params.id ?? ""),
    enabled: tab === "results",
  });
  if (!event) {
    return <p data-testid="detail-empty">{t("empty")}</p>;
  }
  const distance = event.distances.find((row) => row.id === picked) ?? event.distances[0];
  return (
    <article data-testid="detail">
      <h1>{event.name}</h1>
      <select data-testid="distance-select" value={distance?.id ?? ""} onChange={(item) => setPicked(item.target.value)}>
        {event.distances.map((row) => (
          <option key={row.id} value={row.id}>{row.name}</option>
        ))}
      </select>
      {distance ? <DistanceFacts distance={distance} /> : null}
      <ul data-testid="timeline">
        {event.enrollment_windows.map((row) => (
          <li key={row.phase_name}>{row.phase_name} {formatEur(row.price_eur)} {row.opens_at}</li>
        ))}
      </ul>
      <a data-testid="regulamento" href={event.regulamento_url}>{t("logistics")}</a>
      <p data-testid="gear">{event.logistics.mandatory_gear_summary}</p>
      <button type="button" data-testid="tab-results" onClick={() => setTab("results")}>{t("results")}</button>
      {tab === "results" ? <ResultsPanel rows={results.data ?? []} stats={event.historical_stats} /> : null}
    </article>
  );
}

function DistanceFacts({ distance }: { distance: EventDetail["distances"][number] }) {
  return (
    <div>
      <p data-testid="distance">
        {distance.distance_km} {t("km")} / {distance.elevation_gain_m ?? 0} / {distance.elevation_loss_m ?? 0}
      </p>
      <p data-testid="cutoff">{t("cutoff")}: {distance.cutoff_minutes ?? 0} {t("minutes")}</p>
      <p data-testid="aid">{t("aid")}: {distance.aid_stations_count ?? 0}</p>
      <p data-testid="itra">{t("itra")}: {distance.itra_points ?? 0}</p>
      <p data-testid="utmb">{t("utmb")}: {distance.utmb_index_category}</p>
      {distance.gpx_url ? <GpxPreview url={distance.gpx_url} /> : null}
    </div>
  );
}

function GpxPreview({ url }: { url: string }) {
  const query = useQuery({
    queryKey: ["gpx", url],
    queryFn: async () => elevationSamples(await fetch(url).then((response) => response.text())),
  });
  const points = previewPath(query.data ?? []);
  return (
    <div>
      <a data-testid="gpx-link" href={url}>{t("gpx")}</a>
      {points ? <svg data-testid="elevation-preview"><polyline points={points} /></svg> : null}
    </div>
  );
}

function ResultsPanel({
  rows,
  stats,
}: {
  rows: ResultRow[];
  stats: EventDetail["historical_stats"];
}) {
  return (
    <section data-testid="results-panel">
      <p data-testid="stats">{stats[0]?.finisher_count ?? 0}</p>
      <ul>
        {rows.map((row) => <li key={row.athlete_name}>{row.athlete_name}</li>)}
      </ul>
    </section>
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
