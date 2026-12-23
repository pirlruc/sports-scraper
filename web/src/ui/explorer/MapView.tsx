import { Map as MapIcon } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type RefObject } from "react";
import { Link, useNavigate } from "react-router";

import type { EventSummary } from "../../api/client.ts";
import { eventTypeLabel, regionLabel, t } from "../../i18n/catalog.ts";
import { regionBounds } from "../../map/bounds.ts";
import { allowMap, mapAllowed } from "../../map/consent.ts";
import { groupByMunicipality, type ConcelhoGroup } from "../../map/groups.ts";
import { createRaceMap, type RaceMap } from "../../map/leaflet.ts";
import { eventPath } from "../../urls.ts";
import { TypeIcon } from "../Badges.tsx";
import { choiceClass, MAIN_BUTTON, PANEL, QUIET_BUTTON } from "../styles.ts";

function groupLabel(group: ConcelhoGroup): string {
  return group.shared ? `${group.name} (${regionLabel(group.region)})` : group.name;
}

export function MapView({ events, region }: { events: EventSummary[]; region: string }) {
  const mapRef = useRef<RaceMap | null>(null);
  const [shown, setShown] = useState(mapAllowed);
  const { groups, missing } = useMemo(() => groupByMunicipality(events), [events]);
  const [selected, setSelected] = useState("");
  const chosen = groups.find((group) => group.key === selected);

  return (
    <section className={`${PANEL} space-y-3 p-4`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        {shown ? (
          <button
            type="button"
            data-testid="whole-region"
            onClick={() => mapRef.current?.fit(regionBounds(region))}
            className={QUIET_BUTTON}
          >
            {t("wholeRegion")}
          </button>
        ) : null}
        <p data-testid="map-missing" className="text-xs text-soft">
          {t("missingCoords")}: {missing.length}
        </p>
      </div>
      {shown ? (
        <LeafletMap mapRef={mapRef} groups={groups} region={region} />
      ) : (
        <MapGate
          onShow={() => {
            allowMap();
            setShown(true);
          }}
        />
      )}
      <div className="flex max-h-40 flex-wrap gap-1.5 overflow-y-auto">
        {groups.map((group) => (
          <button
            key={group.key}
            type="button"
            data-testid={`concelho-${groupLabel(group)}`}
            aria-pressed={group.key === selected}
            onClick={() => {
              setSelected(group.key);
              mapRef.current?.focus(group.key);
            }}
            className={choiceClass(group.key === selected)}
          >
            {groupLabel(group)} {group.events.length}
          </button>
        ))}
      </div>
      {chosen ? (
        <RaceLinks
          testId="concelho-panel"
          races={chosen.events}
          className="rounded-lg bg-muted p-3 text-sm"
        />
      ) : null}
      <RaceLinks testId="map-missing-list" races={missing} className="text-xs" />
    </section>
  );
}

/** No tile is asked for before the reader chooses to see the map. */
function MapGate({ onShow }: { onShow: () => void }) {
  return (
    <div
      data-testid="map-gate"
      className="flex min-h-40 flex-col items-center justify-center gap-3 rounded-lg border border-dashed border-line p-6 text-center text-sm text-soft"
    >
      <p>{t("mapNotice")}</p>
      <button type="button" data-testid="show-map" onClick={onShow} className={MAIN_BUTTON}>
        <MapIcon aria-hidden="true" className="size-4" />
        {t("showMap")}
      </button>
    </div>
  );
}

function LeafletMap({
  mapRef,
  groups,
  region,
}: {
  mapRef: RefObject<RaceMap | null>;
  groups: readonly ConcelhoGroup[];
  region: string;
}) {
  const elementRef = useRef<HTMLDivElement | null>(null);
  const navigate = useNavigate();
  const openRef = useRef(navigate);

  useEffect(() => {
    openRef.current = navigate;
  }, [navigate]);

  useEffect(() => {
    if (elementRef.current === null) {
      return undefined;
    }
    const map = createRaceMap(elementRef.current, (path) => {
      void openRef.current(path);
    });
    mapRef.current = map;
    return () => {
      mapRef.current = null;
      map.remove();
    };
  }, [mapRef]);

  // The view moves only when the region changes. New races keep the place the user panned to.
  useEffect(() => {
    mapRef.current?.fit(regionBounds(region));
  }, [mapRef, region]);

  useEffect(() => {
    mapRef.current?.show(groups);
  }, [mapRef, groups]);

  return (
    <div
      ref={elementRef}
      data-testid="map"
      className="isolate h-[60dvh] min-h-80 w-full overflow-hidden rounded-lg border border-line"
    />
  );
}

function RaceLinks({
  testId,
  races,
  className,
}: {
  testId: string;
  races: ConcelhoGroup["events"];
  className: string;
}) {
  return (
    <ul data-testid={testId} className={`max-h-64 space-y-1 overflow-y-auto ${className}`}>
      {races.map((race) => (
        <li key={race.id} className="flex items-start gap-1.5">
          <TypeIcon code={race.event_type} />
          <span className="sr-only">{eventTypeLabel(race.event_type)}</span>
          <Link to={eventPath(race.slug)} className="font-medium text-link hover:underline">
            {race.name}
          </Link>
        </li>
      ))}
    </ul>
  );
}
