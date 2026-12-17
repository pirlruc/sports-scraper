/** Group saved events and build the favourites calendar link. */

import { monthLabel } from "./format.ts";

interface DatedEvent {
  id: string;
  start_date: string;
}

interface MonthGroup<T extends DatedEvent> {
  label: string;
  items: T[];
}

export function groupByMonth<T extends DatedEvent>(items: readonly T[]): MonthGroup<T>[] {
  const sorted = [...items].sort((left, right) => left.start_date.localeCompare(right.start_date));
  const groups: MonthGroup<T>[] = [];
  for (const item of sorted) {
    const label = monthLabel(item.start_date);
    const current = groups[groups.length - 1];
    if (current && current.label === label) {
      current.items.push(item);
    } else {
      groups.push({ label, items: [item] });
    }
  }
  return groups;
}

export function agendaIcs(baseUrl: string, ids: readonly string[]): string {
  if (ids.length === 0) {
    return "";
  }
  const query = ids.map((id) => encodeURIComponent(id)).join(",");
  return `${baseUrl}/api/v1/calendar/events.ics?ids=${query}`;
}
