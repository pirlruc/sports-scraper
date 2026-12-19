import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router";
import type { Api, EventDetail } from "../../api/client.ts";
import { addFavorite, readFavorites, removeFavorite } from "../../favorites.ts";
import { formatDate, formatEur, formatInstant, formatInstantDay, formatKm, formatMetres } from "../../format.ts";
import { elevationStats, previewPath } from "../../gpx.ts";
import { certificationLabel, competitionLabel, enrollmentLabel, eventTypeLabel, regionLabel, sourceLabel, surfaceLabel, t } from "../../i18n/catalog.ts";
import { shareUrl } from "../../share.ts";
import { safeHref } from "../../urls.ts";

export function Detail({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const params = useParams();
  const [picked, setPicked] = useState("");
  const [saved, setSaved] = useState<boolean | null>(null);

  useEffect(() => {
    setPicked("");
    setSaved(null);
  }, [params.id]);

  const query = useQuery({
    queryKey: ["event", params.id],
    queryFn: () => api.event(params.id ?? ""),
  });
  const event = query.data;
  if (!event) {
    return <p data-testid="detail-empty" className="mx-auto max-w-4xl px-4 py-8 text-sm text-slate-600">{t("empty")}</p>;
  }
  const distance = event.distances.find((row) => row.id === picked) ?? event.distances[0];
  const pressed = saved === null ? readFavorites(window.localStorage).includes(event.id) : saved;
  return (
    <article data-testid="detail" className="mx-auto max-w-4xl space-y-6 px-4 py-6">
      <header className="space-y-2 rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
          <span data-testid="modality" className="rounded-full bg-slate-100 px-2.5 py-1 text-slate-800">{eventTypeLabel(event.event_type)}</span>
          <span data-testid="enrollment-badge" className="rounded-full bg-emerald-50 px-2.5 py-1 text-emerald-900">{enrollmentLabel(event.enrollment_status)}</span>
        </div>
        <h1 className="text-2xl font-bold text-slate-900">{event.name}</h1>
        <p data-testid="detail-when" className="text-sm text-slate-700">
          {formatDate(event.start_date)}
          {event.start_time ? <span data-testid="detail-time"> {event.start_time}</span> : null}
        </p>
        <p data-testid="detail-where" className="text-sm text-slate-600">{[event.municipality, event.district].filter(Boolean).join(" · ") || regionLabel(event.region)}</p>
        <ActionBar
          event={event}
          baseUrl={baseUrl}
          saved={pressed}
          onToggle={() => {
            if (pressed) {
              removeFavorite(window.localStorage, event.id);
              setSaved(false);
            } else {
              addFavorite(window.localStorage, event.id);
              setSaved(true);
            }
          }}
        />
      </header>

      <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
        <select
          data-testid="distance-select"
          aria-label={t("detail")}
          value={distance?.id ?? ""}
          onChange={(item) => setPicked(item.target.value)}
          className="min-h-11 rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900"
        >
          {event.distances.map((row) => (
            <option key={row.id} value={row.id}>{row.name}</option>
          ))}
        </select>
        {distance ? <DistanceFacts api={api} distance={distance} /> : null}
      </section>

      <RaceFacts event={event} />
      <Editions labels={event.series ?? []} />
      <LogisticsPanel logistics={event.logistics} />

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="mb-3 text-base font-semibold text-slate-900">{t("timeline")}</h2>
        <ul data-testid="timeline" className="space-y-2 text-sm text-slate-700">
          {event.enrollment_windows.map((row) => (
            <li key={row.id} className="flex flex-wrap gap-3 rounded-lg bg-slate-50 px-3 py-2">
              <span className="font-medium text-slate-900">{row.phase_name}</span>
              <span>{formatEur(row.price_eur)}</span>
              {row.federated_price_cents != null ? <span>{t("federated")}: {formatEur((row.federated_price_cents / 100).toFixed(2))}</span> : null}
              {row.insurance_cents != null ? <span>{t("insurance")}: {formatEur((row.insurance_cents / 100).toFixed(2))}</span> : null}
              <span className="text-slate-600">{formatInstantDay(row.opens_at)} {t("until")} {formatInstantDay(row.closes_at)}</span>
            </li>
          ))}
        </ul>
      </section>
      <p data-testid="disclaimer" className="text-xs text-slate-600">{t("disclaimer")}</p>
    </article>
  );
}

function ActionBar({ event, baseUrl, saved, onToggle }: { event: EventDetail; baseUrl: string; saved: boolean; onToggle: () => void }) {
  const [copied, setCopied] = useState(false);
  const regHref = safeHref(event.registration_url);
  const officialHref = safeHref(event.official_url);
  const regulamentoHref = safeHref(event.regulamento_url);
  const guiaHref = safeHref(event.guia_do_atleta_url);
  const newsHref = safeHref(event.news_url);
  const resultsHref = safeHref(event.results_url);
  return (
    <nav data-testid="detail-actions" className="flex flex-wrap gap-2 pt-2 text-sm">
      {regHref ? <a data-testid="register-detail" href={regHref} target="_blank" rel="noopener noreferrer" className="rounded-lg bg-emerald-800 px-3 py-2 font-semibold text-white hover:bg-emerald-900">{t("register")}</a> : null}
      {officialHref ? <a data-testid="official" href={officialHref} target="_blank" rel="noopener noreferrer" className="rounded-lg border border-slate-300 px-3 py-2 text-slate-800 hover:bg-slate-50">{t("official")}</a> : null}
      {regulamentoHref ? <a data-testid="regulamento" href={regulamentoHref} target="_blank" rel="noopener noreferrer" className="rounded-lg border border-slate-300 px-3 py-2 text-slate-800 hover:bg-slate-50">{t("regulation")}</a> : null}
      {guiaHref ? <a data-testid="guia-atleta" href={guiaHref} target="_blank" rel="noopener noreferrer" className="rounded-lg border border-slate-300 px-3 py-2 text-slate-800 hover:bg-slate-50">{t("guide")}</a> : null}
      {newsHref ? <a data-testid="news-link" href={newsHref} target="_blank" rel="noopener noreferrer" className="rounded-lg border border-slate-300 px-3 py-2 text-slate-800 hover:bg-slate-50">{t("news")}</a> : null}
      {resultsHref ? <a data-testid="results-link" href={resultsHref} target="_blank" rel="noopener noreferrer" className="rounded-lg border border-slate-300 px-3 py-2 text-slate-800 hover:bg-slate-50">{t("results")}</a> : null}
      <a data-testid="event-ics" href={calendarHref(baseUrl, event)} className="rounded-lg border border-slate-300 px-3 py-2 text-slate-800 hover:bg-slate-50">{t("addCalendar")}</a>
      <button
        type="button"
        data-testid="share-event"
        onClick={() => {
          void shareUrl(window.location.href, navigator).then(() => setCopied(true));
        }}
        className="rounded-lg border border-slate-300 px-3 py-2 text-slate-800 hover:bg-slate-50"
      >
        {copied ? t("copied") : t("share")}
      </button>
      <button
        type="button"
        data-testid="favourite"
        aria-pressed={saved}
        onClick={onToggle}
        className={saved ? "rounded-lg bg-emerald-800 px-3 py-2 font-semibold text-white" : "rounded-lg border border-slate-300 px-3 py-2 text-slate-800 hover:bg-slate-50"}
      >
        {t("favourite")}
      </button>
    </nav>
  );
}

type Distance = EventDetail["distances"][number];

interface Fact {
  id: string;
  label: string;
  value: string;
}

function FactList({ facts }: { facts: readonly Fact[] }) {
  return (
    <dl className="grid gap-x-6 gap-y-1 text-sm text-slate-700 sm:grid-cols-2">
      {facts.map((fact) => (
        <div key={fact.id} data-testid={fact.id} className="flex gap-1.5">
          <dt>{fact.label}:</dt>
          <dd className="font-semibold text-slate-900">{fact.value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** Keep what the source says. What it does not say is left out. */
function stated(rows: readonly [string, string, string | null][]): Fact[] {
  return rows.flatMap(([id, label, value]) => (value ? [{ id, label, value }] : []));
}

function yesNo(value: boolean | null | undefined): string | null {
  return known(value, (answer) => t(answer ? "yes" : "no"));
}

function raceFacts(event: EventDetail): Fact[] {
  return stated([
    ["edition", t("edition"), known(event.edition_number, (number) => `${number}.ª`)],
    ["competitions", t("countsFor"), (event.competitions ?? []).map(competitionLabel).join(", ")],
    ["certifications", t("certification"), (event.certifications ?? []).map(certificationLabel).join(", ")],
    ["timing", t("timing"), known(event.timing_provider, sourceLabel)],
    ["chip", t("chipTiming"), yesNo(event.has_chip_timing)],
    ["pacers", t("pacers"), yesNo(event.has_pacers)],
  ]);
}

function RaceFacts({ event }: { event: EventDetail }) {
  const facts = raceFacts(event);
  if (facts.length === 0) {
    return null;
  }
  return (
    <section data-testid="race-facts" className="rounded-xl border border-slate-200 bg-white p-5">
      <h2 className="mb-3 text-base font-semibold text-slate-900">{t("aboutRace")}</h2>
      <FactList facts={facts} />
    </section>
  );
}

function distanceFacts(row: Distance): Fact[] {
  return stated([
    ["distance", t("raceDistance"), formatKm(row.distance_km)],
    ["climb", t("climb"), known(row.elevation_gain_m, formatMetres)],
    ["descent", t("descent"), known(row.elevation_loss_m, formatMetres)],
    ["max-altitude", t("maxAltitude"), known(row.max_altitude_m, formatMetres)],
    ["distance-start", t("start"), known(row.start_datetime, formatInstant)],
    ["cutoff", t("cutoff"), known(row.cutoff_minutes, (minutes) => `${minutes} ${t("minutes")}`)],
    ["aid", t("aid"), known(row.aid_stations_count, String)],
    ["itra", t("itra"), known(row.itra_points, String)],
    ["utmb", t("utmb"), row.utmb_index_category],
    ["surface", t("surface"), surfaceLabel(row.surface_type)],
    ["max-participants", t("maxParticipants"), known(row.max_participants, String)],
    ["youth", t("youth"), row.is_youth ? t("yes") : null],
    ["min-age", t("minAge"), known(row.min_age, (age) => `${age} ${t("years")}`)],
  ]);
}

function known<T>(value: T | null | undefined, show: (value: T) => string): string | null {
  return value == null ? null : show(value);
}

function DistanceFacts({ api, distance }: { api: Api; distance: Distance }) {
  const gpxHref = safeHref(distance.gpx_url);
  const mapHref = safeHref(distance.course_map_url);
  return (
    <div className="space-y-2 text-sm text-slate-700">
      <FactList facts={distanceFacts(distance)} />
      <div className="flex flex-wrap gap-3 pt-1">
        {mapHref ? <a data-testid="course-map-link" href={mapHref} target="_blank" rel="noopener noreferrer" className="font-medium text-emerald-800 hover:underline">{t("courseMap")}</a> : null}
        {gpxHref ? <a data-testid="gpx-link" href={gpxHref} target="_blank" rel="noopener noreferrer" className="font-medium text-emerald-800 hover:underline">{t("gpx")}</a> : null}
      </div>
      {gpxHref ? <ElevationChart api={api} distanceId={distance.id} /> : null}
    </div>
  );
}

function ElevationChart({ api, distanceId }: { api: Api; distanceId: string }) {
  const query = useQuery({
    queryKey: ["elevation", distanceId],
    queryFn: () => api.elevation(distanceId),
  });
  const samples = query.data ?? [];
  const points = previewPath(samples.map((pair) => pair[1]));
  const stats = elevationStats(samples);
  if (!points || !stats) {
    return null;
  }
  return (
    <figure className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
      <svg data-testid="elevation-preview" viewBox="0 0 100 40" preserveAspectRatio="none" className="h-24 w-full" role="img" aria-label={t("elevation")}>
        <polyline points={points} fill="none" stroke="#065f46" strokeWidth="1.5" />
      </svg>
      <figcaption data-testid="elevation-stats" className="flex flex-wrap justify-between gap-2 text-xs text-slate-700">
        <span>0 {t("km")} – {stats.maxKm} {t("km")}</span>
        <span>Min {stats.minM} m · Máx {stats.maxM} m · D+ {stats.gainM} m</span>
      </figcaption>
    </figure>
  );
}

function Editions({ labels }: { labels: string[] }) {
  if (labels.length === 0) {
    return null;
  }
  return (
    <section data-testid="editions" className="rounded-xl border border-slate-200 bg-white p-5">
      <h2 className="mb-2 text-base font-semibold text-slate-900">{t("editions")}</h2>
      <div className="flex flex-wrap gap-2">
        {labels.map((label) => {
          const [year, slug] = label.split("|");
          return (
            <Link key={label} to={`/events/${slug || label}`} data-testid={`edition-${slug || label}`} className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-emerald-900 hover:bg-emerald-50">
              {year || label}
            </Link>
          );
        })}
      </div>
    </section>
  );
}

function LogisticsPanel({ logistics }: { logistics: EventDetail["logistics"] }) {
  return (
    <section data-testid="logistics" className="space-y-2 rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-700">
      <h2 className="text-base font-semibold text-slate-900">{t("logistics")}</h2>
      <div className="flex flex-wrap gap-2 text-xs">
        {logistics.has_bag_drop ? <span className="rounded-full bg-slate-100 px-2.5 py-1">{t("bagDrop")}</span> : null}
        {logistics.has_showers ? <span className="rounded-full bg-slate-100 px-2.5 py-1">{t("showers")}</span> : null}
        {logistics.has_shuttle ? <span className="rounded-full bg-slate-100 px-2.5 py-1">{t("shuttle")}</span> : null}
        {logistics.includes_post_race_meal ? <span className="rounded-full bg-slate-100 px-2.5 py-1">{t("meal")}</span> : null}
        {logistics.includes_tshirt ? <span className="rounded-full bg-slate-100 px-2.5 py-1">{t("tshirt")}</span> : null}
        {logistics.includes_medal ? <span className="rounded-full bg-slate-100 px-2.5 py-1">{t("medal")}</span> : null}
      </div>
      {logistics.bib_pickup_info ? <p data-testid="bib-pickup">{logistics.bib_pickup_info}</p> : null}
      <p data-testid="gear">{logistics.mandatory_gear_summary}</p>
      {logistics.refund_transfer_policy ? <p data-testid="refund">{logistics.refund_transfer_policy}</p> : null}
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
