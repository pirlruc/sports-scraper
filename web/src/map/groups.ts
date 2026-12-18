/** Placed races grouped by municipality for the map panel. */

interface PlacedRace {
  id: string;
  slug: string;
  name: string;
  municipality: string;
  latitude?: number | null;
  longitude?: number | null;
}

interface ConcelhoGroup {
  name: string;
  events: PlacedRace[];
}

export function groupByMunicipality(events: readonly PlacedRace[]): {
  groups: ConcelhoGroup[];
  missing: PlacedRace[];
} {
  const missing: PlacedRace[] = [];
  const buckets = new Map<string, PlacedRace[]>();
  for (const event of events) {
    if (event.latitude == null || event.longitude == null) {
      missing.push(event);
      continue;
    }
    const name = event.municipality || "—";
    const rows = buckets.get(name) ?? [];
    rows.push(event);
    buckets.set(name, rows);
  }
  const groups = [...buckets.entries()]
    .sort(([left], [right]) => left.localeCompare(right, "pt"))
    .map(([name, rows]) => ({ name, events: rows }));
  return { groups, missing };
}
