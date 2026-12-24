import { useQuery } from "@tanstack/react-query";
import { CalendarDays } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router";

import { NotFoundError, type Api, type EventDetail } from "../../api/client.ts";
import {
  formatEur,
  formatInstant,
  formatInstantDay,
  formatKm,
  formatMetres,
  formatRaceDay,
} from "../../format.ts";
import { countsFor } from "../../cardFacts.ts";
import { elevationStats, previewPath } from "../../gpx.ts";
import { certificationLabel, sourceLabel, surfaceLabel, t } from "../../i18n/catalog.ts";
import { distanceName } from "../../place.ts";
import { eventPath, safeHref } from "../../urls.ts";
import { EmptyPanel, ErrorPanel, LoadingPanel, PageTitle } from "../States.tsx";
import { PANEL, QUIET_BUTTON } from "../styles.ts";
import { typeClass } from "../tones.ts";
import { StatusBadge, TypeBadge } from "../Badges.tsx";
import { ActionBar } from "./ActionBar.tsx";
import { DistanceTable } from "./Distances.tsx";
import { MeetingPlace } from "./MeetingPlace.tsx";
import { TownPhoto } from "./TownPhoto.tsx";
import { useOperator } from "../useOperator.ts";

export function Detail({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const { id = "" } = useParams();
  const query = useQuery({ queryKey: ["event", id], queryFn: () => api.event(id) });
  if (query.data) {
    // The key starts the page afresh for another race: its distance, and whether it is saved.
    return <Race key={query.data.id} api={api} baseUrl={baseUrl} event={query.data} />;
  }
  return (
    <main className="mx-auto max-w-4xl space-y-4 px-4 py-6">
      <PageTitle name={t("detail")} />
      {query.isLoading ? <LoadingPanel testId="detail-loading" /> : null}
      {query.isError && query.error instanceof NotFoundError ? (
        <EmptyPanel testId="detail-missing">
          <h1 className="text-lg font-semibold text-ink">{t("raceMissing")}</h1>
          <p>{t("raceMissingHelp")}</p>
          <Link to="/" className={QUIET_BUTTON}>
            {t("backToRaces")}
          </Link>
        </EmptyPanel>
      ) : null}
      {query.isError && !(query.error instanceof NotFoundError) ? (
        <ErrorPanel
          testId="detail-error"
          text={t("errorRace")}
          onRetry={() => {
            void query.refetch();
          }}
        />
      ) : null}
    </main>
  );
}

function Race({ api, baseUrl, event }: { api: Api; baseUrl: string; event: EventDetail }) {
  const [picked, setPicked] = useState("");
  const distance = event.distances.find((row) => row.id === picked) ?? event.distances[0];
  return (
    <main data-testid="detail" className="mx-auto max-w-4xl space-y-6 px-4 py-6">
      <PageTitle name={event.name} />
      <RaceHeader baseUrl={baseUrl} event={event} />
      {distance ? (
        <DistancePanel api={api} event={event} distance={distance} onPick={setPicked} />
      ) : null}
      <RaceFacts event={event} />
      <Timeline event={event} />
      <LogisticsPanel logistics={event.logistics} />
      <Editions labels={event.series ?? []} />
      <p data-testid="disclaimer" className="text-xs text-soft">
        {t("disclaimer")}
      </p>
    </main>
  );
}

function RaceHeader({ baseUrl, event }: { baseUrl: string; event: EventDetail }) {
  return (
    <header
      className={`${typeClass(event.event_type)} ${PANEL} flex flex-col gap-4 border-l-4 border-l-(--type) p-5 sm:flex-row-reverse`}
    >
      <TownPhoto event={event} />
      <div className="min-w-0 flex-1 space-y-3">
        <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
          <TypeBadge testId="modality" code={event.event_type} />
          <StatusBadge testId="enrollment-badge" code={event.enrollment_status} />
          <EditLink slug={event.slug} />
        </div>
        <h1 className="text-2xl font-bold break-words text-ink">{event.name}</h1>
        <p
          data-testid="detail-when"
          className="flex items-center gap-1.5 text-sm font-medium text-ink tabular-nums"
        >
          <CalendarDays aria-hidden="true" className="size-4 text-soft" />
          {formatRaceDay(event.start_date)}
          {event.end_date && event.end_date > event.start_date
            ? ` – ${formatRaceDay(event.end_date)}`
            : null}
          {event.start_time ? <span data-testid="detail-time"> {event.start_time}</span> : null}
        </p>
        <MeetingPlace event={event} />
        <Deadline closes={event.enrollment_closes_at} />
        <ActionBar event={event} baseUrl={baseUrl} />
      </div>
    </header>
  );
}

function Deadline({ closes }: { closes: string | null | undefined }) {
  if (!closes) {
    return null;
  }
  return (
    <p data-testid="detail-deadline" className="text-sm font-medium text-amber-ink tabular-nums">
      {`${t("signUpUntil")} ${formatInstantDay(closes)}`}
    </p>
  );
}

/** Only an operator with a key sees the way to the edit page. It shows as soon as the key is set. */
function EditLink({ slug }: { slug: string }) {
  const operator = useOperator();
  if (!operator.key) {
    return null;
  }
  return (
    <Link
      to={eventPath(slug, "editar")}
      data-testid="edit-race"
      className="ml-auto text-link hover:underline"
    >
      {t("editRace")}
    </Link>
  );
}

function DistancePanel({
  api,
  event,
  distance,
  onPick,
}: {
  api: Api;
  event: EventDetail;
  distance: Distance;
  onPick: (id: string) => void;
}) {
  const several = event.distances.length > 1;
  return (
    <section className={`${PANEL} space-y-4 p-5`}>
      <h2 className="text-base font-semibold text-ink">
        {several ? t("distances") : distanceName(distance.name)}
      </h2>
      {several ? <DistanceTable event={event} picked={distance.id} onPick={onPick} /> : null}
      {several ? (
        <h3 data-testid="picked-distance" className="text-sm font-semibold text-ink">
          {distanceName(distance.name)}
        </h3>
      ) : null}
      <DistanceFacts api={api} distance={distance} />
    </section>
  );
}

function Timeline({ event }: { event: EventDetail }) {
  const windows = event.enrollment_windows;
  const names = new Map(
    event.distances.length > 1
      ? event.distances.map((row) => [row.id, distanceName(row.name)])
      : [],
  );
  if (windows.length === 0) {
    return null;
  }
  return (
    <section className={`${PANEL} p-5`}>
      <h2 className="mb-3 text-base font-semibold text-ink">{t("timeline")}</h2>
      <ul data-testid="timeline" className="space-y-2 text-sm text-soft">
        {windows.map((row) => (
          <li
            key={row.id}
            className="flex flex-wrap gap-x-3 gap-y-1 rounded-lg bg-muted px-3 py-2 tabular-nums"
          >
            {names.has(row.race_distance_id ?? "") ? (
              <span className="font-medium text-link">{names.get(row.race_distance_id ?? "")}</span>
            ) : null}
            <span className="font-medium text-ink">{row.phase_name}</span>
            <span className="font-semibold text-ink">{formatEur(row.price_eur)}</span>
            {row.federated_price_cents != null ? (
              <span>
                {t("federated")}: {formatEur((row.federated_price_cents / 100).toFixed(2))}
              </span>
            ) : null}
            {row.insurance_cents != null ? (
              <span>
                {t("insurance")}: {formatEur((row.insurance_cents / 100).toFixed(2))}
              </span>
            ) : null}
            <span>
              {formatInstantDay(row.opens_at)} {t("until")} {formatInstantDay(row.closes_at)}
            </span>
          </li>
        ))}
      </ul>
    </section>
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
    <dl className="grid gap-x-6 gap-y-1 text-sm text-soft sm:grid-cols-2">
      {facts.map((fact) => (
        <div key={fact.id} data-testid={fact.id} className="flex gap-1.5">
          <dt>{fact.label}:</dt>
          <dd className="font-semibold text-ink">{fact.value}</dd>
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
    ["competitions", t("countsFor"), countsFor(event).join(", ")],
    [
      "certifications",
      t("certification"),
      (event.certifications ?? []).map(certificationLabel).join(", "),
    ],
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
    <section data-testid="race-facts" className={`${PANEL} p-5`}>
      <h2 className="mb-3 text-base font-semibold text-ink">{t("aboutRace")}</h2>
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
    <div className="space-y-2 text-sm text-soft">
      <FactList facts={distanceFacts(distance)} />
      <div className="flex flex-wrap gap-3 pt-1 empty:hidden">
        {mapHref ? (
          <a
            data-testid="course-map-link"
            href={mapHref}
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-link hover:underline"
          >
            {t("courseMap")}
          </a>
        ) : null}
        {gpxHref ? (
          <a
            data-testid="gpx-link"
            href={gpxHref}
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-link hover:underline"
          >
            {t("gpx")}
          </a>
        ) : null}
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
    <figure className="space-y-2 rounded-lg border border-line bg-muted p-3">
      <svg
        data-testid="elevation-preview"
        viewBox="0 0 100 40"
        preserveAspectRatio="none"
        className="h-24 w-full text-link"
        role="img"
        aria-label={t("elevation")}
      >
        <polyline
          points={points}
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
      <figcaption
        data-testid="elevation-stats"
        className="flex flex-wrap justify-between gap-2 text-xs text-soft"
      >
        <span>
          0 {t("km")} – {stats.maxKm} {t("km")}
        </span>
        <span>
          Min {stats.minM} m · Máx {stats.maxM} m · D+ {stats.gainM} m
        </span>
      </figcaption>
    </figure>
  );
}

function Editions({ labels }: { labels: string[] }) {
  if (labels.length === 0) {
    return null;
  }
  return (
    <section data-testid="editions" className={`${PANEL} p-5`}>
      <h2 className="mb-2 text-base font-semibold text-ink">{t("editions")}</h2>
      <div className="flex flex-wrap gap-2">
        {labels.map((label) => {
          const [year, slug] = label.split("|");
          return (
            <Link
              key={label}
              to={eventPath(slug || label)}
              data-testid={`edition-${slug || label}`}
              className="rounded-full bg-strong px-3 py-1 text-xs font-medium text-link hover:bg-accent-soft"
            >
              {year || label}
            </Link>
          );
        })}
      </div>
    </section>
  );
}

const PERKS = [
  ["has_bag_drop", "bagDrop"],
  ["has_showers", "showers"],
  ["has_shuttle", "shuttle"],
  ["includes_post_race_meal", "meal"],
  ["includes_tshirt", "tshirt"],
  ["includes_medal", "medal"],
] as const;

const NOTES = [
  ["bib_pickup_info", "bib-pickup", "bibPickup"],
  ["mandatory_gear_summary", "gear", "gear"],
  ["refund_transfer_policy", "refund", "refund"],
] as const;

function LogisticsPanel({ logistics }: { logistics: EventDetail["logistics"] }) {
  const perks = PERKS.filter(([field]) => logistics[field]);
  const notes = NOTES.filter(([field]) => logistics[field]);
  if (perks.length === 0 && notes.length === 0) {
    return null;
  }
  return (
    <section data-testid="logistics" className={`${PANEL} space-y-3 p-5 text-sm text-soft`}>
      <h2 className="text-base font-semibold text-ink">{t("logistics")}</h2>
      {perks.length > 0 ? (
        <ul className="flex flex-wrap gap-2 text-xs">
          {perks.map(([field, label]) => (
            <li key={field} className="rounded-md bg-strong px-2.5 py-1">
              {t(label)}
            </li>
          ))}
        </ul>
      ) : null}
      {notes.length > 0 ? (
        <dl className="space-y-2">
          {notes.map(([field, testId, label]) => (
            <div key={field}>
              <dt className="text-xs font-semibold text-ink">{t(label)}</dt>
              <dd data-testid={testId} className="break-words">
                {logistics[field]}
              </dd>
            </div>
          ))}
        </dl>
      ) : null}
    </section>
  );
}
