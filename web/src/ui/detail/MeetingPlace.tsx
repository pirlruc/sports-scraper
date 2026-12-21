import { Navigation } from "lucide-react";

import type { EventDetail } from "../../api/client.ts";
import { t } from "../../i18n/catalog.ts";
import { placeText } from "../../place.ts";
import { safeHref } from "../../urls.ts";

/** A search in Google Maps. It needs no key and opens the app on a phone. */
export function mapsHref(...parts: string[]): string {
  const query = parts.filter((part) => part.trim() !== "").join(", ");
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`;
}

/**
 * Where the runners meet. The start of a race can change with its distance, so the
 * regulamento's meeting place comes first. Without it, the map shows the town.
 */
export function MeetingPlace({ event }: { event: EventDetail }) {
  const place = event.logistics.start_place;
  const town = placeText(event);
  const regulation = safeHref(event.regulamento_url);
  return (
    <div data-testid="meeting-place" className="space-y-1 text-sm">
      <p className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <Navigation aria-hidden="true" className="size-4 shrink-0 text-soft" />
        {place ? <span><span className="text-soft">{t("meetingPlace")}:</span> <span data-testid="start-place" className="font-medium text-ink">{place}</span></span> : null}
        <a data-testid="maps-link" href={place ? mapsHref(place, event.municipality, "Portugal") : mapsHref(event.municipality, event.district, "Portugal")} target="_blank" rel="noopener noreferrer" className="font-medium text-link hover:underline">
          {place ? t("openMap") : `${t("openMap")}: ${town}`}
        </a>
      </p>
      {place ? null : (
        <p data-testid="place-note" className="text-xs text-soft">
          {t("placeFromRules")}{" "}
          {regulation ? <a href={regulation} target="_blank" rel="noopener noreferrer" className="text-link hover:underline">{t("regulation")}</a> : null}
        </p>
      )}
    </div>
  );
}
