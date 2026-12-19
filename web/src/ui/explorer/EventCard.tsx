import { Link } from "react-router";

import type { EventSummary } from "../../api/client.ts";
import type { Filters } from "../../filters.ts";
import { formatDate, formatEur, formatKm } from "../../format.ts";
import { enrollmentLabel, eventTypeLabel, regionLabel, t } from "../../i18n/catalog.ts";
import { safeHref } from "../../urls.ts";

function cardPrice(low: string, high: string | null | undefined): string {
  if (!high || high === low) {
    return formatEur(low);
  }
  return `${formatEur(low)} – ${formatEur(high)}`;
}

export function EventList({ events, view }: { events: EventSummary[]; view: Filters["view"] }) {
  const isCard = view === "card";
  return (
    <ul
      data-testid={isCard ? "cards" : "list"}
      className={isCard ? "grid gap-4 sm:grid-cols-2" : "space-y-3"}
    >
      {events.map((event) => {
        const regHref = safeHref(event.registration_url);
        return (
          <li
            key={event.id}
            className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs transition hover:border-emerald-300"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2 text-xs font-medium text-slate-600">
                  <span className="rounded-md bg-slate-100 px-2 py-0.5 text-slate-800">
                    {formatDate(event.start_date)}
                  </span>
                  {event.start_time ? (
                    <span data-testid={`time-${event.slug}`} className="text-slate-500">
                      {event.start_time}
                    </span>
                  ) : null}
                  <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-emerald-800">
                    {eventTypeLabel(event.event_type)}
                  </span>
                  <span className="rounded-md bg-sky-50 px-2 py-0.5 text-sky-800">
                    {regionLabel(event.region)}
                  </span>
                </div>
                <h2 className="text-base font-semibold text-slate-900">
                  <Link
                    to={`/events/${event.slug}`}
                    data-testid={`event-${event.slug}`}
                    className="hover:text-emerald-700 hover:underline"
                  >
                    {event.name}
                  </Link>
                </h2>
                <p className="text-sm text-slate-600">
                  {event.municipality}
                  {event.district ? ` · ${event.district}` : ""}
                </p>
              </div>
              <div className="flex flex-col items-end gap-1 text-xs">
                <span className="rounded-full bg-amber-50 px-2.5 py-0.5 font-medium text-amber-800">
                  {enrollmentLabel(event.enrollment_status)}
                </span>
                {event.price_min_eur ? (
                  <span data-testid={`price-${event.slug}`} className="font-semibold text-slate-800">
                    {cardPrice(event.price_min_eur, event.price_max_eur)}
                  </span>
                ) : null}
                {event.distance_from_km != null ? (
                  <span data-testid={`away-${event.slug}`} className="text-slate-500">
                    {t("away")} {formatKm(event.distance_from_km)}
                  </span>
                ) : null}
              </div>
            </div>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap gap-1.5">
                {(event.distances ?? []).map((row) => (
                  <span
                    key={row.id}
                    data-testid={`distance-${row.id}`}
                    className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700"
                  >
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
                  className="rounded-lg bg-emerald-800 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-900"
                >
                  {t("register")}
                </a>
              ) : null}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
