/** Shortcuts for the dates people ask for most. */
import { lisbonToday } from "./format.ts";
import { monthRange } from "./calendar/month.ts";
import type { Filters } from "./filters.ts";

type Dates = Pick<Filters, "weekend" | "dateFrom" | "dateTo">;

export const QUICK_DATES = ["weekend", "next30", "thisMonth"] as const;
type QuickDate = (typeof QUICK_DATES)[number];

const NO_DATES: Dates = { weekend: false, dateFrom: "", dateTo: "" };

function later(day: string, days: number): string {
  const moment = new Date(`${day}T00:00:00Z`);
  moment.setUTCDate(moment.getUTCDate() + days);
  return moment.toISOString().slice(0, 10);
}

/** The dates of a shortcut. They replace each other, because two of them rarely share a day. */
export function quickDates(code: QuickDate, today = lisbonToday()): Dates {
  if (code === "weekend") {
    return { ...NO_DATES, weekend: true };
  }
  return {
    ...NO_DATES,
    dateFrom: today,
    dateTo: code === "next30" ? later(today, 30) : monthRange(today).to,
  };
}

export function isQuickDate(code: QuickDate, filters: Filters, today = lisbonToday()): boolean {
  const wanted = quickDates(code, today);
  return (
    filters.weekend === wanted.weekend &&
    filters.dateFrom === wanted.dateFrom &&
    filters.dateTo === wanted.dateTo
  );
}

/** Choose a shortcut, or clear it when it is already on. */
export function toggleQuickDate(code: QuickDate, filters: Filters, today = lisbonToday()): Dates {
  return isQuickDate(code, filters, today) ? NO_DATES : quickDates(code, today);
}
