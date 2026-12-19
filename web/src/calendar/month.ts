/** Monday-first month used by the calendar view. */

interface DayCell {
  date: string;
  count: number;
}

export function gridAnchor(dateFrom: string, dates: readonly string[], today = new Date().toISOString().slice(0, 10)): string {
  if (dateFrom.length >= 7) {
    return dateFrom;
  }
  const sorted = dates.filter((date) => date.length >= 7).sort();
  return sorted[0] ?? today;
}

export function monthGrid(anchor: string, dates: readonly string[]): DayCell[] {
  const [yearText, monthText] = anchor.split("-");
  const year = Number(yearText);
  const month = Number(monthText);
  const prefix = `${yearText}-${monthText}`;
  const counts = new Map<string, number>();
  for (const date of dates) {
    if (date.startsWith(prefix)) {
      counts.set(date, (counts.get(date) ?? 0) + 1);
    }
  }
  const first = new Date(Date.UTC(year, month - 1, 1));
  const pad = (first.getUTCDay() + 6) % 7;
  const last = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const cells: DayCell[] = [];
  for (let index = 0; index < pad; index += 1) {
    cells.push({ date: "", count: 0 });
  }
  for (let day = 1; day <= last; day += 1) {
    const date = `${prefix}-${String(day).padStart(2, "0")}`;
    cells.push({ date, count: counts.get(date) ?? 0 });
  }
  while (cells.length % 7 !== 0) {
    cells.push({ date: "", count: 0 });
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
  return new Intl.DateTimeFormat("pt-PT", { month: "long", year: "numeric", timeZone: "UTC" }).format(date);
}
