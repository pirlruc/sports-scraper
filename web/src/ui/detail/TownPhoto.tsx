import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import type { EventDetail } from "../../api/client.ts";
import { t } from "../../i18n/catalog.ts";
import { photoCredits, placePhoto } from "../../places/photos.ts";
import { safeHref } from "../../urls.ts";
import { PlacePhoto } from "../PlacePhoto.tsx";

/** The photo of the town, with its author and licence below it. */
export function TownPhoto({ event }: { event: EventDetail }) {
  const shown = placePhoto(event.municipality) !== null;
  const credits = useQuery({
    queryKey: ["photo-credits"],
    queryFn: photoCredits,
    enabled: shown,
    staleTime: Infinity,
  });
  const credit = credits.data?.find((row) => row.municipality === event.municipality);
  return (
    <figure className="shrink-0 space-y-1 sm:w-64">
      <div className="h-44 overflow-hidden rounded-lg">
        <PlacePhoto event_type={event.event_type} municipality={event.municipality} eager />
      </div>
      {credit ? (
        <figcaption data-testid="photo-credit" className="text-xs break-words text-soft">
          {`${t("photoBy")}: `}
          <a
            href={safeHref(credit.source) ?? undefined}
            target="_blank"
            rel="noopener noreferrer"
            className="text-link underline"
          >
            {credit.author}
          </a>
          {`, ${credit.licence}. `}
          <Link to="/creditos" className="text-link underline">
            {t("photoCredits")}
          </Link>
        </figcaption>
      ) : null}
    </figure>
  );
}
