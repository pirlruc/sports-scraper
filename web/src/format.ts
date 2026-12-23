/** pt-PT display for dates, distances, and prices. */

const WEEKDAYS = ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"] as const;

const dateFormat = new Intl.DateTimeFormat("pt-PT", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  timeZone: "UTC",
});

const monthFormat = new Intl.DateTimeFormat("pt-PT", {
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});

const lisbonDate = new Intl.DateTimeFormat("pt-PT", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  timeZone: "Europe/Lisbon",
});

const lisbonDateTime = new Intl.DateTimeFormat("pt-PT", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "Europe/Lisbon",
});

const wholeFormat = new Intl.NumberFormat("pt-PT", { maximumFractionDigits: 0 });

const kmFormat = new Intl.NumberFormat("pt-PT", { maximumFractionDigits: 1 });

const eurFormat = new Intl.NumberFormat("pt-PT", { style: "currency", currency: "EUR" });

export function formatDate(iso: string): string {
  const [year, month, day] = iso.slice(0, 10).split("-").map(Number);
  return dateFormat.format(new Date(Date.UTC(year, month - 1, day)));
}

/** A race day with its weekday, because most people can race only on some days. */
export function formatRaceDay(iso: string): string {
  const [year, month, day] = iso.slice(0, 10).split("-").map(Number);
  return `${WEEKDAYS[new Date(Date.UTC(year, month - 1, day)).getUTCDay()]}, ${formatDate(iso)}`;
}

const shortMonth = new Intl.DateTimeFormat("pt-PT", { month: "short", timeZone: "UTC" });

/** The pieces of a race day, for a block that shows them one above the other. */
export function raceDayParts(iso: string): {
  weekday: string;
  day: string;
  month: string;
  year: string;
} {
  const [year, month, day] = iso.slice(0, 10).split("-").map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  return {
    weekday: WEEKDAYS[date.getUTCDay()],
    day: String(day),
    month: shortMonth.format(date).replace(".", ""),
    year: String(year),
  };
}

/** The current day in Lisbon, as the API writes dates. */
export function lisbonToday(now = new Date()): string {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Lisbon" }).format(now);
}

export function monthLabel(iso: string): string {
  const [year, month, day] = iso.slice(0, 10).split("-").map(Number);
  return monthFormat.format(new Date(Date.UTC(year, month - 1, day)));
}

export function formatKm(value: number): string {
  return `${kmFormat.format(value)} km`;
}

export function formatEur(centsText: string): string {
  return eurFormat.format(Number(centsText));
}

/** Show the Lisbon day of an instant, or a dash when it is missing. */
export function formatInstantDay(iso: string | null | undefined): string {
  return showInstant(lisbonDate, iso);
}

/** Show the Lisbon day and time of an instant, or a dash when it is missing. */
export function formatInstant(iso: string | null | undefined): string {
  return showInstant(lisbonDateTime, iso);
}

export function formatMetres(value: number): string {
  return `${wholeFormat.format(value)} m`;
}

function showInstant(format: Intl.DateTimeFormat, iso: string | null | undefined): string {
  const instant = iso ? Date.parse(iso) : Number.NaN;
  return Number.isNaN(instant) ? "—" : format.format(instant);
}
