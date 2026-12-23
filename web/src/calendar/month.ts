/** Monday-first month used by the calendar view. */

import type { EventTypeCode } from "../filters.ts";

interface MonthRace {
  start_date: string;
  event_type: EventTypeCode;
}

interface DayCell {
  date: string;
  count: number;
  /** The types of the races of the day, the most frequent first. */
  types: EventTypeCode[];
}

function typesOf(races: readonly MonthRace[]): EventTypeCode[] {
  const counts = new Map<EventTypeCode, number>();
  for (const race of races) {
    counts.set(race.event_type, (counts.get(race.event_type) ?? 0) + 1);
  }
  return [...counts].sort((left, right) => right[1] - left[1]).map(([code]) => code);
}

export function gridAnchor(
  dateFrom: string,
  dates: readonly string[],
  today = new Date().toISOString().slice(0, 10),
): string {
  if (dateFrom.length >= 7) {
    return dateFrom;
  }
  const sorted = dates.filter((date) => date.length >= 7).sort();
  return sorted[0] ?? today;
}

export function monthGrid(anchor: string, races: readonly MonthRace[]): DayCell[] {
  const [yearText, monthText] = anchor.split("-");
  const year = Number(yearText);
  const month = Number(monthText);
  const prefix = `${yearText}-${monthText}`;
  const days = new Map<string, MonthRace[]>();
  for (const race of races) {
    if (race.start_date.startsWith(prefix)) {
      days.set(race.start_date, [...(days.get(race.start_date) ?? []), race]);
    }
  }
  const first = new Date(Date.UTC(year, month - 1, 1));
  const pad = (first.getUTCDay() + 6) % 7;
  const last = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const cells: DayCell[] = [];
  for (let index = 0; index < pad; index += 1) {
    cells.push({ date: "", count: 0, types: [] });
  }
  for (let day = 1; day <= last; day += 1) {
    const date = `${prefix}-${String(day).padStart(2, "0")}`;
    const found = days.get(date) ?? [];
    cells.push({ date, count: found.length, types: typesOf(found) });
  }
  while (cells.length % 7 !== 0) {
    cells.push({ date: "", count: 0, types: [] });
  }
  return cells;
}

export function shiftMonth(anchor: string, delta: number): string {
  const [yearText, monthText] = anchor.split("-");
  const shifted = new Date(Date.UTC(Number(yearText), Number(monthText) - 1 + delta, 1));
  const y = shifted.getUTCFullYear();
  const m = String(shifted.getUTCMonth() + 1).padStart(2, "0");
  return `${y}-${m}-01`;
}

export function monthRange(anchor: string): { from: string; to: string } {
  const [yearText, monthText] = anchor.split("-");
  const year = Number(yearText);
  const month = Number(monthText);
  const last = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const prefix = `${yearText}-${monthText}`;
  return { from: `${prefix}-01`, to: `${prefix}-${String(last).padStart(2, "0")}` };
}

export function monthHeading(anchor: string): string {
  const [yearText, monthText] = anchor.split("-");
  const date = new Date(Date.UTC(Number(yearText), Number(monthText) - 1, 1));
  return new Intl.DateTimeFormat("pt-PT", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(date);
}
