import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";

import type { EventSummary } from "../../api/client.ts";
import { regionLabel, t } from "../../i18n/catalog.ts";
import { regionBounds } from "../../map/bounds.ts";
import { groupByMunicipality, type ConcelhoGroup } from "../../map/groups.ts";
import { createRaceMap, type RaceMap } from "../../map/leaflet.ts";

function groupLabel(group: ConcelhoGroup): string {
  return group.shared ? `${group.name} (${regionLabel(group.region)})` : group.name;
}

export function MapView({ events, region }: { events: EventSummary[]; region: string }) {
  const elementRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<RaceMap | null>(null);
  const navigate = useNavigate();
  const openRef = useRef(navigate);
  const { groups, missing } = useMemo(() => groupByMunicipality(events), [events]);
  const [selected, setSelected] = useState("");
  const chosen = groups.find((group) => group.key === selected);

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
  }, []);

  // The view moves only when the region changes. New races keep the place the user panned to.
  useEffect(() => {
    mapRef.current?.fit(regionBounds(region));
  }, [region]);

  useEffect(() => {
    mapRef.current?.show(groups);
  }, [groups]);

  return (
    <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <button
          type="button"
          data-testid="whole-region"
          onClick={() => mapRef.current?.fit(regionBounds(region))}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50"
        >
          {t("wholeRegion")}
        </button>
        <p data-testid="map-missing" className="text-xs text-slate-600">
          {t("missingCoords")}: {missing.length}
        </p>
      </div>
      <div ref={elementRef} data-testid="map" className="isolate h-96 w-full overflow-hidden rounded-lg border border-slate-200" />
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
            className="rounded-full border border-slate-300 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-800 hover:bg-emerald-50 aria-pressed:border-emerald-800 aria-pressed:bg-emerald-50"
          >
            {groupLabel(group)} {group.events.length}
          </button>
        ))}
      </div>
      {chosen ? <RaceLinks testId="concelho-panel" races={chosen.events} className="rounded-lg bg-slate-50 p-3 text-sm" /> : null}
      <RaceLinks testId="map-missing-list" races={missing} className="text-xs" />
    </section>
  );
}

function RaceLinks({ testId, races, className }: { testId: string; races: ConcelhoGroup["events"]; className: string }) {
  return (
    <ul data-testid={testId} className={`max-h-64 space-y-1 overflow-y-auto ${className}`}>
      {races.map((race) => (
        <li key={race.id}>
          <Link to={`/events/${race.slug}`} className="font-medium text-emerald-800 hover:underline">
            {race.name}
          </Link>
        </li>
      ))}
    </ul>
  );
}
