/** What a card says about a race, in the few words that fit. */
import type { EventSummary } from "./api/client.ts";
import { formatKm, raceDayParts } from "./format.ts";
import { competitionLabel, eventTypeLabel } from "./i18n/catalog.ts";

type Distance = NonNullable<EventSummary["distances"]>[number];

export interface Length {
  id: string;
  km: string;
  /** The name that the organizer gave, when it says more than the length. */
  name: string;
  climb: number | null;
}

const LONGEST_NAME = 24;
const WALK = /caminhada|marcha|walk/i;
/** The model and the rules write these for any regional race, so a named circuit says more. */
const UNNAMED = new Set(["regional_championship", "regional_circuit"]);

function isWalk(row: Distance): boolean {
  return row.sub_discipline === "walk" || WALK.test(row.name);
}

function shortName(row: Distance): string {
  return row.name.length <= LONGEST_NAME && !/\d/.test(row.name) ? row.name : "";
}

/**
 * The lengths of a race, longest first and walks last. Solo and relay over one course are one
 * length, so its name is left out.
 */
export function raceLengths(rows: readonly Distance[]): Length[] {
  const groups = new Map<string, Distance[]>();
  const sorted = [...rows].sort(
    (a, b) => Number(isWalk(a)) - Number(isWalk(b)) || b.distance_km - a.distance_km,
  );
  for (const row of sorted) {
    const key = `${isWalk(row)} ${row.distance_km}`;
    groups.set(key, [...(groups.get(key) ?? []), row]);
  }
  return [...groups.values()].map((group) => {
    const [first] = group;
    const climbs = group.flatMap((row) => row.elevation_gain_m ?? []);
    const name = group.length === 1 ? shortName(first) : "";
    return {
      id: first.id,
      km: formatKm(first.distance_km),
      name: name || (isWalk(first) ? eventTypeLabel("walk") : ""),
      climb: climbs.length > 0 ? Math.max(...climbs) : null,
    };
  });
}

/** The circuits by name, then the championships. A generic one shows only when nothing is named. */
export function countsFor(event: Pick<EventSummary, "circuits" | "competitions">): string[] {
  const named = event.circuits ?? [];
  const codes = (event.competitions ?? []).filter(
    (code) => named.length === 0 || !UNNAMED.has(code),
  );
  return [...new Set([...named, ...codes.map(competitionLabel)])];
}

export interface RaceDays {
  weekday: string;
  day: string;
  month: string;
  year: string;
}

/** The days of a race for a small block: "29–30" in one month, or "31–1" with "jan–fev". */
export function raceDays(start: string, end: string | null | undefined): RaceDays {
  const first = raceDayParts(start);
  if (!end || end <= start) {
    return first;
  }
  const last = raceDayParts(end);
  return {
    weekday: `${first.weekday}–${last.weekday}`,
    day: `${first.day}–${last.day}`,
    month: first.month === last.month ? first.month : `${first.month}–${last.month}`,
    year: last.year,
  };
}
