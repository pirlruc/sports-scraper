import { ExternalLink, MapPin } from "lucide-react";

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
 * Where the race is, in one line. The regulamento's meeting place comes first, because the
 * start can change with the distance; the town follows. The line opens Google Maps, unless
 * neither the town nor the district is known.
 */
export function MeetingPlace({ event }: { event: EventDetail }) {
  const place = event.logistics.start_place;
  const town = placeText(event);
  const known = event.municipality !== "" || event.district !== "";
  const regulation = safeHref(event.regulamento_url);
  const label = place ? (
    <>
      <span data-testid="start-place" className="font-medium">{place}</span>
      {known ? <span> · {town}</span> : null}
    </>
  ) : (
    town
  );
  return (
    <div data-testid="meeting-place" className="space-y-1 text-sm">
      <p data-testid="detail-where" className="flex items-start gap-1.5">
        <MapPin aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-soft" />
        {known || place ? (
          <a
            data-testid="maps-link"
            href={place ? mapsHref(place, event.municipality, "Portugal") : mapsHref(event.municipality, event.district, "Portugal")}
            target="_blank"
            rel="noopener noreferrer"
            title={t("openMap")}
            className="inline-flex items-start gap-1 text-link underline decoration-link/40 underline-offset-2 hover:decoration-link"
          >
            <span>{label}</span>
            <ExternalLink aria-hidden="true" className="mt-0.5 size-3.5 shrink-0" />
            <span className="sr-only">({t("openMap")})</span>
          </a>
        ) : (
          <span className="text-soft">{town}</span>
        )}
      </p>
      {place ? null : (
        <p data-testid="place-note" className="pl-5.5 text-xs text-soft">
          {t("placeFromRules")}{" "}
          {regulation ? <a href={regulation} target="_blank" rel="noopener noreferrer" className="text-link underline">{t("regulation")}</a> : null}
        </p>
      )}
    </div>
  );
}
