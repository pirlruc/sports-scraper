/** pt-PT display for dates, distances, and prices. */

const dateFormat = new Intl.DateTimeFormat("pt-PT", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
});

const kmFormat = new Intl.NumberFormat("pt-PT", { maximumFractionDigits: 1 });

const eurFormat = new Intl.NumberFormat("pt-PT", { style: "currency", currency: "EUR" });

export function formatDate(iso: string): string {
  const [year, month, day] = iso.slice(0, 10).split("-").map(Number);
  return dateFormat.format(new Date(Date.UTC(year, month - 1, day)));
}

export function formatKm(value: number): string {
  return `${kmFormat.format(value)} km`;
}

export function formatEur(centsText: string): string {
  return eurFormat.format(Number(centsText));
}
