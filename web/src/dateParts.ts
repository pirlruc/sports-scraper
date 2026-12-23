/** Dates picked as year, then month, then day. A value is "", "YYYY", "YYYY-MM", or "YYYY-MM-DD". */

const monthName = new Intl.DateTimeFormat("pt-PT", { month: "long", timeZone: "UTC" });

interface DateParts {
  year: string;
  month: string;
  day: string;
}

/** The months, numbered "01" to "12", with their names. */
export const MONTHS: readonly (readonly [string, string])[] = Array.from(
  { length: 12 },
  (_unused, index) => {
    const name = monthName.format(new Date(Date.UTC(2026, index, 1)));
    return [
      String(index + 1).padStart(2, "0"),
      name.charAt(0).toUpperCase() + name.slice(1),
    ] as const;
  },
);

export function splitDate(value: string): DateParts {
  const [year = "", month = "", day = ""] = value.split("-");
  return { year, month, day };
}

export function daysIn(year: string, month: string): number {
  return year && month ? new Date(Date.UTC(Number(year), Number(month), 0)).getUTCDate() : 31;
}

/** Join what is chosen. A later part needs the earlier ones, and a day never passes the month's end. */
export function joinDate({ year, month, day }: DateParts): string {
  if (!year) {
    return "";
  }
  if (!month) {
    return year;
  }
  if (!day) {
    return `${year}-${month}`;
  }
  const kept = Math.min(Number(day), daysIn(year, month));
  return `${year}-${month}-${String(kept).padStart(2, "0")}`;
}

/** The years to offer: from `first` years from now, `count` of them. */
export function yearsAround(first: number, count: number, now = new Date()): string[] {
  const start = now.getUTCFullYear() + first;
  return Array.from({ length: count }, (_unused, index) => String(start + index));
}

/** The first and last day of a year or a month. */
export function periodBounds(value: string): { dateFrom: string; dateTo: string } {
  const { year, month } = splitDate(value);
  if (!year) {
    return { dateFrom: "", dateTo: "" };
  }
  if (!month) {
    return { dateFrom: `${year}-01-01`, dateTo: `${year}-12-31` };
  }
  return {
    dateFrom: `${year}-${month}-01`,
    dateTo: `${year}-${month}-${String(daysIn(year, month)).padStart(2, "0")}`,
  };
}

/** The year or month that the dates cover exactly, or nothing. */
export function periodOf(dateFrom: string, dateTo: string): string {
  const month = dateFrom.slice(0, 7);
  if (
    month.length === 7 &&
    periodBounds(month).dateFrom === dateFrom &&
    periodBounds(month).dateTo === dateTo
  ) {
    return month;
  }
  const year = dateFrom.slice(0, 4);
  return year.length === 4 &&
    periodBounds(year).dateFrom === dateFrom &&
    periodBounds(year).dateTo === dateTo
    ? year
    : "";
}

/** The years offered, plus the year of `value` when it falls outside them, so a chosen date always shows. */
export function withYearOf(years: readonly string[], value: string): readonly string[] {
  const year = value.slice(0, 4);
  return year === "" || years.includes(year) ? years : [...years, year].sort();
}

/** A year or a month as the filter shows it: year first, as in the controls. */
export function periodLabel(value: string): string {
  const { year, month } = splitDate(value);
  const name = MONTHS.find(([code]) => code === month)?.[1];
  return name === undefined ? year : `${year} · ${name}`;
}
