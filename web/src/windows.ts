import type { EnrollmentRow } from "./api/client.ts";

const DAY = 24 * 60 * 60 * 1000;

interface Deadlines {
  opening: EnrollmentRow[];
  closing: EnrollmentRow[];
  /** Open now, with more than a week left. */
  open: EnrollmentRow[];
}

/** Put each registration phase in one list, by what its next date is. */
export function partitionEnrollments(rows: EnrollmentRow[], now = Date.now()): Deadlines {
  const groups: Deadlines = { opening: [], closing: [], open: [] };
  for (const row of rows) {
    const opens = row.opens_at ? Date.parse(row.opens_at) : Number.NEGATIVE_INFINITY;
    const closes = Date.parse(row.closes_at);
    if (opens > now) {
      if (opens - now <= 14 * DAY) {
        groups.opening.push(row);
      }
    } else if (closes >= now) {
      groups[closes - now <= 7 * DAY ? "closing" : "open"].push(row);
    }
  }
  groups.opening.sort((left, right) => (left.opens_at ?? "").localeCompare(right.opens_at ?? ""));
  return groups;
}

/** A race lists each phase once per distance. Keep one row for phases that differ only in that. */
export function mergeDistances(rows: readonly EnrollmentRow[]): EnrollmentRow[] {
  const merged = new Map<string, EnrollmentRow>();
  for (const row of rows) {
    const key = [row.event_id, row.phase_name, row.opens_at, row.closes_at, row.price_eur].join(
      "|",
    );
    const known = merged.get(key);
    const names = new Set([known?.distance_name, row.distance_name].filter(Boolean));
    merged.set(key, { ...(known ?? row), distance_name: [...names].join(", ") });
  }
  return [...merged.values()];
}
