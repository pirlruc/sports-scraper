import { CalendarClock, Clock, MapPin, Pencil, Trophy } from "lucide-react";
import { Link, useLocation } from "react-router";

import type { EventSummary } from "../../api/client.ts";
import { countsFor, raceDays, raceLengths, type Length } from "../../cardFacts.ts";
import type { Filters } from "../../filters.ts";
import {
  formatEur,
  formatInstantDay,
  formatKm,
  formatMetres,
  formatRaceDay,
} from "../../format.ts";
import { t } from "../../i18n/catalog.ts";
import { distanceName, placeText } from "../../place.ts";
import { eventPath, safeHref } from "../../urls.ts";
import { StatusBadge, TypeBadge } from "../Badges.tsx";
import { PlacePhoto } from "../PlacePhoto.tsx";
import { typeClass } from "../tones.ts";
import { useOperator } from "../useOperator.ts";

/** More would push the price and the button off a small screen. */
const MOST_LENGTHS = 6;
const MOST_CIRCUITS = 3;
/** Photos that can be on the first screen load at once. The others wait until they come near. */
const FIRST_SCREEN = 3;

function cardPrice(low: string, high: string | null | undefined): string {
  if (!high || high === low) {
    return formatEur(low);
  }
  return `${formatEur(low)} – ${formatEur(high)}`;
}

function Facts({ event }: { event: EventSummary }) {
  return (
    <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-soft">
      <span className="inline-flex min-w-0 items-center gap-1.5">
        <MapPin aria-hidden="true" className="size-4 shrink-0" />
        <span className="break-words">{placeText(event)}</span>
      </span>
      {event.start_time ? (
        <span className="inline-flex items-center gap-1.5 tabular-nums">
          <Clock aria-hidden="true" className="size-4" />
          <span data-testid={`time-${event.slug}`}>{event.start_time}</span>
        </span>
      ) : null}
      {event.distance_from_km != null ? (
        <span data-testid={`away-${event.slug}`}>
          {`${t("away")} ${formatKm(event.distance_from_km)}`}
        </span>
      ) : null}
    </p>
  );
}

/** The day, large enough to scan a list by date. */
function DayBlock({ start, end }: { start: string; end: string | null | undefined }) {
  const { weekday, day, month, year } = raceDays(start, end);
  const long = end && end > start ? `${formatRaceDay(start)} – ${formatRaceDay(end)}` : null;
  return (
    <time
      dateTime={start}
      className="absolute top-2 left-2 flex min-w-14 flex-col items-center rounded-lg border border-line bg-surface px-2 py-1 text-soft tabular-nums"
    >
      <span className="sr-only">{long ?? formatRaceDay(start)}</span>
      <span aria-hidden="true" className="text-xs">
        {weekday}
      </span>
      <span aria-hidden="true" className="text-2xl leading-tight font-bold text-ink">
        {day}
      </span>
      <span aria-hidden="true" className="text-xs font-medium">
        {`${month} ${year}`}
      </span>
    </time>
  );
}

function LengthChip({ length }: { length: Length }) {
  return (
    <li
      data-testid={`distance-${length.id}`}
      className="inline-flex items-baseline gap-1 rounded-md bg-strong px-2 py-0.5 text-xs text-soft tabular-nums"
    >
      <span className="font-semibold text-ink">{length.km}</span>
      {length.name ? <span>{distanceName(length.name)}</span> : null}
      {length.climb ? (
        <span>
          <abbr title={t("climb")} className="no-underline">
            D+
          </abbr>{" "}
          {formatMetres(length.climb)}
        </span>
      ) : null}
    </li>
  );
}

function Lengths({ event }: { event: EventSummary }) {
  const lengths = raceLengths(event.distances ?? []);
  const more = lengths.length - MOST_LENGTHS;
  if (lengths.length === 0) {
    return null;
  }
  return (
    <ul aria-label={t("distances")} className="flex min-w-0 flex-wrap gap-1.5">
      {lengths.slice(0, MOST_LENGTHS).map((length) => (
        <LengthChip key={length.id} length={length} />
      ))}
      {more > 0 ? <li className="px-1 py-0.5 text-xs text-soft">{`+${more}`}</li> : null}
    </ul>
  );
}

function Deadline({ event }: { event: EventSummary }) {
  if (!event.enrollment_closes_at) {
    return null;
  }
  return (
    <p
      data-testid={`deadline-${event.slug}`}
      className="inline-flex items-center gap-1.5 self-start rounded-md bg-amber-soft px-2 py-1 text-xs font-medium text-amber-ink tabular-nums"
    >
      <CalendarClock aria-hidden="true" className="size-4 shrink-0" />
      {`${t("signUpUntil")} ${formatInstantDay(event.enrollment_closes_at)}`}
    </p>
  );
}

/** A column of its own when the card is wide, and a line under the facts when it is not. */
function Circuits({ event, wide }: { event: EventSummary; wide: boolean }) {
  const names = countsFor(event);
  const more = names.length - MOST_CIRCUITS;
  if (names.length === 0) {
    return null;
  }
  const column = wide
    ? "@3xl:w-52 @3xl:shrink-0 @3xl:border-t-0 @3xl:border-l @3xl:py-0 @3xl:pl-4"
    : "";
  return (
    <div
      data-testid={`circuits-${event.slug}`}
      className={`space-y-1 border-t border-line pt-2 text-sm ${column}`}
    >
      <h3 className="flex items-center gap-1.5 text-xs font-semibold text-soft">
        <Trophy aria-hidden="true" className="size-4" />
        {t(names.length === 1 ? "circuitOne" : "circuitMany")}
      </h3>
      <ul className="space-y-0.5 text-ink">
        {names.slice(0, MOST_CIRCUITS).map((name) => (
          <li key={name}>{name}</li>
        ))}
        {more > 0 ? <li className="text-soft">{`+${more}`}</li> : null}
      </ul>
    </div>
  );
}

function PriceAndButton({ event }: { event: EventSummary }) {
  const href = safeHref(event.registration_url);
  if (!event.price_min_eur && !href) {
    return null;
  }
  return (
    <div className="mt-auto flex flex-wrap items-center justify-end gap-3">
      {event.price_min_eur ? (
        <span
          data-testid={`price-${event.slug}`}
          className="mr-auto text-sm font-semibold text-ink tabular-nums"
        >
          {cardPrice(event.price_min_eur, event.price_max_eur)}
        </span>
      ) : null}
      {href ? (
        <a
          data-testid={`register-${event.slug}`}
          href={href}
          target="_blank"
          rel="noopener noreferrer"
          aria-label={`${t("register")}: ${event.name}`}
          className="inline-flex min-h-11 items-center rounded-lg border border-accent px-3 text-sm font-semibold text-link hover:bg-accent-soft"
        >
          {t("register")}
        </a>
      ) : null}
    </div>
  );
}

/** Only with the operator key. The edit page leads back to this list, with its filters. */
function EditLink({ event }: { event: EventSummary }) {
  const operator = useOperator();
  const { pathname, search } = useLocation();
  if (!operator.key) {
    return null;
  }
  return (
    <Link
      to={eventPath(event.slug, "editar")}
      state={{ from: `${pathname}${search}` }}
      data-testid={`edit-${event.slug}`}
      aria-label={`${t("editShort")}: ${event.name}`}
      className="inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-lg border border-edge px-3 text-sm font-medium text-ink hover:bg-muted"
    >
      <Pencil aria-hidden="true" className="size-4" />
      {t("editShort")}
    </Link>
  );
}

interface CardProps {
  event: EventSummary;
  /** In the list, the photo is at the left as soon as there is room for it. */
  wide: boolean;
  eager: boolean;
}

function EventCard({ event, wide, eager }: CardProps) {
  return (
    <li className={`${typeClass(event.event_type)} @container`}>
      <article
        className={`flex h-full flex-col overflow-hidden rounded-xl border border-line bg-surface hover:border-edge ${wide ? "@xl:flex-row" : ""}`}
      >
        <div
          className={`relative h-40 shrink-0 border-b-4 border-(--type) ${wide ? "@xl:h-auto @xl:min-h-44 @xl:w-56 @xl:border-r-4 @xl:border-b-0" : ""}`}
        >
          <div className="absolute inset-0">
            <PlacePhoto
              event_type={event.event_type}
              municipality={event.municipality}
              eager={eager}
            />
          </div>
          <DayBlock start={event.start_date} end={event.end_date} />
        </div>
        <div
          className={`flex min-w-0 flex-1 flex-col gap-3 p-4 ${wide ? "@3xl:flex-row @3xl:gap-4" : ""}`}
        >
          <div className="flex min-w-0 flex-1 flex-col gap-2">
            <div className="flex items-start justify-between gap-3">
              <h2 className="min-w-0 text-lg leading-snug font-semibold break-words text-ink">
                <Link
                  to={eventPath(event.slug)}
                  data-testid={`event-${event.slug}`}
                  className="hover:text-link hover:underline"
                >
                  {event.name}
                </Link>
              </h2>
              <EditLink event={event} />
            </div>
            <Facts event={event} />
            <div className="flex flex-wrap items-center gap-2">
              <TypeBadge code={event.event_type} />
              <StatusBadge code={event.enrollment_status} />
            </div>
            <Lengths event={event} />
            <Deadline event={event} />
            <PriceAndButton event={event} />
          </div>
          <Circuits event={event} wide={wide} />
        </div>
      </article>
    </li>
  );
}

export function EventList({ events, view }: { events: EventSummary[]; view: Filters["view"] }) {
  const isCard = view === "card";
  return (
    <ul
      data-testid={isCard ? "cards" : "list"}
      className={isCard ? "grid gap-4 sm:grid-cols-2" : "space-y-3"}
    >
      {events.map((event, index) => (
        <EventCard key={event.id} event={event} wide={!isCard} eager={index < FIRST_SCREEN} />
      ))}
    </ul>
  );
}
