import type { EnrollmentRow } from "./api/client.ts";

const DAY = 24 * 60 * 60 * 1000;

export function partitionEnrollments(rows: EnrollmentRow[], now = Date.now()): {
  opening: EnrollmentRow[];
  closing: EnrollmentRow[];
} {
  const opening: EnrollmentRow[] = [];
  const closing: EnrollmentRow[] = [];
  for (const row of rows) {
    const opens = row.opens_at ? Date.parse(row.opens_at) : Number.NaN;
    const closes = Date.parse(row.closes_at);
    if (opens > now && opens - now <= 14 * DAY) {
      opening.push(row);
    }
    if (closes >= now && closes - now <= 7 * DAY) {
      closing.push(row);
    }
  }
  return { opening, closing };
}
