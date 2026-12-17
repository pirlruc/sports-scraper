import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router";

import type { Api, EventDetail, ResultRow } from "../../api/client.ts";
import { addFavorite, readFavorites, removeFavorite } from "../../favorites.ts";
import { formatDate, formatEur } from "../../format.ts";
import { previewPath } from "../../gpx.ts";
import { enrollmentLabel, eventTypeLabel, t } from "../../i18n/catalog.ts";
import { shareUrl } from "../../share.ts";

export function Detail({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const params = useParams();
  const [picked, setPicked] = useState("");
  const [tab, setTab] = useState("info");
  const [saved, setSaved] = useState<boolean | null>(null);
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
  const pressed = saved === null ? isSaved(event.id) : saved;
  return (
    <article data-testid="detail">
      <h1>{event.name}</h1>
      <p data-testid="detail-when">
        {formatDate(event.start_date)}
        {event.start_time ? <span data-testid="detail-time"> {event.start_time}</span> : null}
      </p>
      <p data-testid="detail-where">{event.municipality} · {event.district}</p>
      <p data-testid="modality">{eventTypeLabel(event.event_type)}</p>
      <p data-testid="enrollment-badge">{enrollmentLabel(event.enrollment_status)}</p>
      <ActionBar event={event} baseUrl={baseUrl} saved={pressed} onToggle={() => setSaved(toggleSaved(event.id, pressed))} />
      <select data-testid="distance-select" value={distance?.id ?? ""} onChange={(item) => setPicked(item.target.value)}>
        {event.distances.map((row) => (
          <option key={row.id} value={row.id}>{row.name}</option>
        ))}
      </select>
      {distance ? <DistanceFacts api={api} distance={distance} /> : null}
      <Editions labels={event.series ?? []} />
      <LogisticsPanel logistics={event.logistics} />
      <ul data-testid="timeline">
        {event.enrollment_windows.map((row) => (
          <li key={row.phase_name}>{row.phase_name} {formatEur(row.price_eur)} {row.opens_at}</li>
        ))}
      </ul>
      <button type="button" data-testid="tab-results" onClick={() => setTab("results")}>{t("results")}</button>
      {tab === "results" ? <ResultsPanel rows={results.data ?? []} stats={event.historical_stats} /> : null}
      <p data-testid="disclaimer">{t("disclaimer")}</p>
    </article>
  );
}

function ActionBar({
  event,
  baseUrl,
  saved,
  onToggle,
}: {
  event: EventDetail;
  baseUrl: string;
  saved: boolean;
  onToggle: () => void;
}) {
  return (
    <nav data-testid="detail-actions">
      {event.registration_url ? <a data-testid="register-detail" href={event.registration_url}>{t("register")}</a> : null}
      {event.official_url ? <a data-testid="official" href={event.official_url}>{t("official")}</a> : null}
      <a data-testid="regulamento" href={event.regulamento_url}>{t("regulation")}</a>
      {event.results_url ? <a data-testid="results-link" href={event.results_url}>{t("results")}</a> : null}
      <a data-testid="event-ics" href={calendarHref(baseUrl, event)}>{t("addCalendar")}</a>
      <button type="button" data-testid="share-event" onClick={() => { void shareUrl(window.location.href, navigator); }}>{t("share")}</button>
      <button type="button" data-testid="favourite" aria-pressed={saved} onClick={onToggle}>{t("favourite")}</button>
    </nav>
  );
}

function DistanceFacts({ api, distance }: { api: Api; distance: EventDetail["distances"][number] }) {
  return (
    <div>
      <p data-testid="distance">
        {distance.distance_km} {t("km")} / {distance.elevation_gain_m ?? 0} / {distance.elevation_loss_m ?? 0}
      </p>
      <p data-testid="cutoff">{t("cutoff")}: {distance.cutoff_minutes ?? 0} {t("minutes")}</p>
      <p data-testid="aid">{t("aid")}: {distance.aid_stations_count ?? 0}</p>
      <p data-testid="itra">{t("itra")}: {distance.itra_points ?? 0}</p>
      <p data-testid="utmb">{t("utmb")}: {distance.utmb_index_category}</p>
      {distance.gpx_url ? (
        <>
          <a data-testid="gpx-link" href={distance.gpx_url}>{t("gpx")}</a>
          <ElevationChart api={api} distanceId={distance.id} />
        </>
      ) : null}
    </div>
  );
}

function ElevationChart({ api, distanceId }: { api: Api; distanceId: string }) {
  const query = useQuery({
    queryKey: ["elevation", distanceId],
    queryFn: () => api.elevation(distanceId),
  });
  const points = previewPath((query.data ?? []).map((pair) => pair[1]));
  if (!points) {
    return null;
  }
  return (
    <svg data-testid="elevation-preview" aria-label={t("elevation")}>
      <polyline points={points} />
    </svg>
  );
}

function Editions({ labels }: { labels: string[] }) {
  if (labels.length === 0) {
    return null;
  }
  return (
    <section data-testid="editions">
      <h2>{t("editions")}</h2>
      {labels.map((label) => {
        const [year, slug] = label.split("|");
        return <Link key={label} to={`/events/${slug || label}`} data-testid={`edition-${slug || label}`}>{year || label}</Link>;
      })}
    </section>
  );
}

function LogisticsPanel({ logistics }: { logistics: EventDetail["logistics"] }) {
  return (
    <section data-testid="logistics">
      {logistics.has_bag_drop ? <span>{t("bagDrop")}</span> : null}
      {logistics.has_showers ? <span>{t("showers")}</span> : null}
      {logistics.has_shuttle ? <span>{t("shuttle")}</span> : null}
      {logistics.includes_post_race_meal ? <span>{t("meal")}</span> : null}
      {logistics.includes_tshirt ? <span>{t("tshirt")}</span> : null}
      {logistics.includes_medal ? <span>{t("medal")}</span> : null}
      {logistics.bib_pickup_info ? <p data-testid="bib-pickup">{logistics.bib_pickup_info}</p> : null}
      <p data-testid="gear">{logistics.mandatory_gear_summary}</p>
      {logistics.refund_transfer_policy ? <p data-testid="refund">{logistics.refund_transfer_policy}</p> : null}
    </section>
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

function calendarHref(baseUrl: string, event: EventDetail): string {
  const path = event.ics_url || `/api/v1/events/${event.slug}.ics`;
  if (path.startsWith("http")) {
    return path;
  }
  return `${baseUrl}${path}`;
}

function isSaved(id: string): boolean {
  const store = browserStorage();
  if (!store) {
    return false;
  }
  return readFavorites(store).includes(id);
}

function toggleSaved(id: string, pressed: boolean): boolean {
  const store = browserStorage();
  if (!store) {
    return pressed;
  }
  if (pressed) {
    removeFavorite(store, id);
    return false;
  }
  addFavorite(store, id);
  return true;
}

function browserStorage(): Storage | null {
  if (typeof window === "undefined") {
    return null;
  }
  return window.localStorage;
}
