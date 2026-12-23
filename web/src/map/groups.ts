/** Placed races grouped by municipality for the map panel. */
import { EVENT_TYPES, type EventTypeCode } from "../filters.ts";

export interface PlacedRace {
  id: string;
  slug: string;
  name: string;
  event_type: EventTypeCode;
  region: string;
  municipality: string;
  start_date: string;
  latitude?: number | null;
  longitude?: number | null;
}

export interface ConcelhoGroup {
  key: string;
  name: string;
  region: string;
  /** True when two regions have a municipality with this name, as with Lagoa and Calheta. */
  shared: boolean;
  latitude: number;
  longitude: number;
  events: PlacedRace[];
}

export function groupByMunicipality(events: readonly PlacedRace[]): {
  groups: ConcelhoGroup[];
  missing: PlacedRace[];
} {
  const missing: PlacedRace[] = [];
  const buckets = new Map<string, ConcelhoGroup>();
  for (const event of events) {
    if (event.latitude == null || event.longitude == null) {
      missing.push(event);
      continue;
    }
    const name = event.municipality || "—";
    const key = `${name}|${event.region}`;
    const group = buckets.get(key) ?? {
      key,
      name,
      region: event.region,
      shared: false,
      latitude: 0,
      longitude: 0,
      events: [],
    };
    group.events.push(event);
    group.latitude += (event.latitude - group.latitude) / group.events.length;
    group.longitude += (event.longitude - group.longitude) / group.events.length;
    buckets.set(key, group);
  }
  const groups = [...buckets.values()].sort((left, right) =>
    left.name.localeCompare(right.name, "pt"),
  );
  for (const group of groups) {
    group.shared = groups.some((other) => other !== group && other.name === group.name);
  }
  return { groups, missing };
}

/** How many races of each type a place has, always in the same order. */
export function typeCounts(events: readonly PlacedRace[]): [EventTypeCode, number][] {
  return EVENT_TYPES.map((code): [EventTypeCode, number] => [
    code,
    events.filter((event) => event.event_type === code).length,
  ]).filter(([, count]) => count > 0);
}
