import { Clock, MapPin } from "lucide-react";
import { Link } from "react-router";

import type { EventSummary } from "../../api/client.ts";
import type { Filters } from "../../filters.ts";
import { formatEur, formatKm, formatRaceDay, raceDayParts } from "../../format.ts";
import { t } from "../../i18n/catalog.ts";
import { distanceName, placeText } from "../../place.ts";
import { eventPath, safeHref } from "../../urls.ts";
import { StatusBadge, TypeBadge } from "../Badges.tsx";
import { typeClass } from "../tones.ts";

const BADGE = "inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium";

function cardPrice(low: string, high: string | null | undefined): string {
  if (!high || high === low) {
    return formatEur(low);
  }
  return `${formatEur(low)} – ${formatEur(high)}`;
}

function Facts({ event }: { event: EventSummary }) {
  return (
    <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-soft">
      {event.start_time ? (
        <span className="inline-flex items-center gap-1.5 tabular-nums">
          <Clock aria-hidden="true" className="size-4" />
          <span data-testid={`time-${event.slug}`}>{event.start_time}</span>
        </span>
      ) : null}
      <span className="inline-flex min-w-0 items-center gap-1.5">
        <MapPin aria-hidden="true" className="size-4 shrink-0" />
        <span className="break-words">{placeText(event)}</span>
      </span>
      {event.distance_from_km != null ? (
        <span data-testid={`away-${event.slug}`}>
          {`${t("away")} ${formatKm(event.distance_from_km)}`}
        </span>
      ) : null}
    </p>
  );
}

/** The day, large enough to scan a list by date. */
function DayBlock({ iso }: { iso: string }) {
  const { weekday, day, month, year } = raceDayParts(iso);
  return (
    <time
      dateTime={iso}
      className="flex w-14 shrink-0 flex-col items-center text-soft tabular-nums"
    >
      <span className="sr-only">{formatRaceDay(iso)}</span>
      <span aria-hidden="true" className="text-xs">
        {weekday}
      </span>
      <span aria-hidden="true" className="text-2xl leading-tight font-bold text-ink">
        {day}
      </span>
      <span aria-hidden="true" className="text-xs font-medium">
        {month}
      </span>
      <span aria-hidden="true" className="text-[0.6875rem]">
        {year}
      </span>
    </time>
  );
}

function EventCard({ event }: { event: EventSummary }) {
  const regHref = safeHref(event.registration_url);
  const distances = event.distances ?? [];
  return (
    <li
      className={`${typeClass(event.event_type)} flex gap-3 rounded-xl border border-l-4 border-line border-l-(--type) bg-surface p-4 pl-3 hover:border-y-edge hover:border-r-edge`}
    >
      <DayBlock iso={event.start_date} />
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <h2 className="text-base font-semibold break-words text-ink">
          <Link
            to={eventPath(event.slug)}
            data-testid={`event-${event.slug}`}
            className="hover:text-link hover:underline"
          >
            {event.name}
          </Link>
        </h2>
        <Facts event={event} />
        <div className="flex flex-wrap items-center gap-2">
          <TypeBadge code={event.event_type} />
          <StatusBadge code={event.enrollment_status} />
          {event.price_min_eur ? (
            <span
              data-testid={`price-${event.slug}`}
              className="ml-auto text-sm font-semibold text-ink tabular-nums"
            >
              {cardPrice(event.price_min_eur, event.price_max_eur)}
            </span>
          ) : null}
        </div>
        {distances.length > 0 || regHref ? (
          <div className="mt-auto flex flex-wrap items-center justify-between gap-2">
            <div className="flex min-w-0 flex-wrap gap-1.5">
              {distances.map((row) => (
                <span
                  key={row.id}
                  data-testid={`distance-${row.id}`}
                  className={`${BADGE} bg-strong text-soft`}
                >
                  {distanceName(row.name)}
                </span>
              ))}
            </div>
            {regHref ? (
              <a
                data-testid={`register-${event.slug}`}
                href={regHref}
                target="_blank"
                rel="noopener noreferrer"
                aria-label={`${t("register")}: ${event.name}`}
                className="ml-auto inline-flex min-h-11 items-center rounded-lg border border-accent px-3 text-sm font-semibold text-link hover:bg-accent-soft"
              >
                {t("register")}
              </a>
            ) : null}
          </div>
        ) : null}
      </div>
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
      {events.map((event) => (
        <EventCard key={event.id} event={event} />
      ))}
    </ul>
  );
}
