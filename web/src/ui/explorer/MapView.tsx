import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import type { EventSummary } from "../../api/client.ts";
import { t } from "../../i18n/catalog.ts";
import { regionBounds } from "../../map/bounds.ts";
import { groupByMunicipality } from "../../map/groups.ts";
import { mountLeaflet } from "../../map/leaflet.ts";

export function MapView({
  events,
  region,
  onWhole,
}: {
  events: EventSummary[];
  region: string;
  onWhole: () => void;
}) {
  const mapRef = useRef<HTMLDivElement | null>(null);
  const { groups, missing } = groupByMunicipality(events);
  const [selected, setSelected] = useState("");
  const chosen = groups.find((group) => group.name === selected);

  useEffect(() => {
    return mountLeaflet(mapRef.current, events, regionBounds(region));
  }, [events, region]);

  return (
    <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <button
          type="button"
          data-testid="whole-region"
          onClick={onWhole}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50"
        >
          {t("wholeRegion")}
        </button>
        <p data-testid="map-missing" className="text-xs text-slate-600">
          {t("missingCoords")}: {missing.length}
        </p>
      </div>
      <div ref={mapRef} data-testid="map" className="h-96 w-full overflow-hidden rounded-lg border border-slate-200" />
      <div className="flex flex-wrap gap-1.5">
        {groups.map((group) => (
          <button
            key={group.name}
            type="button"
            data-testid={`concelho-${group.name}`}
            onClick={() => setSelected(group.name)}
            className="rounded-full border border-slate-300 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-800 hover:bg-emerald-50"
          >
            {group.name} {group.events.length}
          </button>
        ))}
      </div>
      {chosen ? (
        <ul data-testid="concelho-panel" className="space-y-1 rounded-lg bg-slate-50 p-3 text-sm">
          {chosen.events.map((event) => (
            <li key={event.id}>
              <Link to={`/events/${event.slug}`} className="font-medium text-emerald-800 hover:underline">
                {event.name}
              </Link>
            </li>
          ))}
        </ul>
      ) : null}
      <ul data-testid="map-missing-list" className="space-y-1 text-xs text-slate-600">
        {missing.map((event) => (
          <li key={event.id}>
            <Link to={`/events/${event.slug}`} className="hover:underline">
              {event.name}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
