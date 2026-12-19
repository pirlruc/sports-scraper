import { CalendarDays, Clock, MapPin } from "lucide-react";
import { Link } from "react-router";

import type { EventSummary } from "../../api/client.ts";
import type { Filters } from "../../filters.ts";
import { formatDate, formatEur, formatKm } from "../../format.ts";
import { enrollmentLabel, eventTypeLabel, regionLabel, t } from "../../i18n/catalog.ts";
import { safeHref } from "../../urls.ts";
import { modalityTone, statusTone } from "../tones.ts";

const BADGE = "inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium";

function cardPrice(low: string, high: string | null | undefined): string {
  if (!high || high === low) {
    return formatEur(low);
  }
  return `${formatEur(low)} – ${formatEur(high)}`;
}

/** Join the known parts of a place. An island race always names its region. */
function placeText(event: EventSummary): string {
  const region = event.region === "mainland" ? "" : regionLabel(event.region);
  const parts = [event.municipality, event.district, region].filter(Boolean);
  return [...new Set(parts)].join(" · ") || t("placeUnknown");
}

function Facts({ event }: { event: EventSummary }) {
  return (
    <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-soft">
      <span className="inline-flex items-center gap-1.5 font-medium text-ink tabular-nums">
        <CalendarDays aria-hidden="true" className="size-4 text-soft" />
        {formatDate(event.start_date)}
      </span>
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
          {t("away")} {formatKm(event.distance_from_km)}
        </span>
      ) : null}
    </p>
  );
}

function EventCard({ event }: { event: EventSummary }) {
  const regHref = safeHref(event.registration_url);
  const distances = event.distances ?? [];
  return (
    <li className="flex flex-col gap-3 rounded-xl border border-line bg-surface p-4 hover:border-accent">
      <div className="flex flex-wrap items-center gap-2">
        <span className={`${BADGE} ${modalityTone(event.event_type)}`}>{eventTypeLabel(event.event_type)}</span>
        <span className={`${BADGE} ${statusTone(event.enrollment_status)}`}>{enrollmentLabel(event.enrollment_status)}</span>
        {event.price_min_eur ? (
          <span data-testid={`price-${event.slug}`} className="ml-auto text-sm font-semibold text-ink tabular-nums">
            {cardPrice(event.price_min_eur, event.price_max_eur)}
          </span>
        ) : null}
      </div>
      <h2 className="text-base font-semibold break-words text-ink">
        <Link to={`/events/${event.slug}`} data-testid={`event-${event.slug}`} className="hover:text-link hover:underline">
          {event.name}
        </Link>
      </h2>
      <Facts event={event} />
      {distances.length > 0 || regHref ? (
        <div className="mt-auto flex flex-wrap items-center justify-between gap-2">
          <div className="flex min-w-0 flex-wrap gap-1.5">
            {distances.map((row) => (
              <span key={row.id} data-testid={`distance-${row.id}`} className={`${BADGE} bg-strong text-soft`}>
                {row.name}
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
    </li>
  );
}

export function EventList({ events, view }: { events: EventSummary[]; view: Filters["view"] }) {
  const isCard = view === "card";
  return (
    <ul data-testid={isCard ? "cards" : "list"} className={isCard ? "grid gap-4 sm:grid-cols-2" : "space-y-3"}>
      {events.map((event) => (
        <EventCard key={event.id} event={event} />
      ))}
    </ul>
  );
}
