/** The filters in use, as labels with the change that removes each one. */

import type { Filters } from "./filters.ts";
import { emptyFilters } from "./filters.ts";
import { periodLabel, periodOf } from "./dateParts.ts";
import { withEventTypes } from "./filterRules.ts";
import { formatDate, formatEur, formatKm, formatMetres } from "./format.ts";
import {
  certificationLabel,
  distanceLabel,
  enrollmentLabel,
  eventTypeLabel,
  regionLabel,
  t,
} from "./i18n/catalog.ts";

export interface ActiveFilter {
  key: string;
  label: string;
  patch: Partial<Filters>;
}

type TextKey = {
  [Key in keyof Filters]: Filters[Key] extends string
    ? string extends Filters[Key]
      ? Key
      : never
    : never;
}[keyof Filters];

const TEXT: readonly [TextKey, (value: string) => string][] = [
  ["q", (value) => `“${value}”`],
  ["distanceBucket", distanceLabel],
  ["region", regionLabel],
  ["district", (value) => value],
  ["minDistanceKm", (value) => `${t("from")} ${formatKm(Number(value))}`],
  ["maxDistanceKm", (value) => `${t("until")} ${formatKm(Number(value))}`],
  ["minElevationM", (value) => `D+ ${t("from")} ${formatMetres(Number(value))}`],
  ["priceMaxEur", (value) => `${t("until")} ${formatEur(value)}`],
  ["enrollmentStatus", enrollmentLabel],
  ["certification", certificationLabel],
  ["circuit", (value) => value],
];

const FLAGS = [
  ["weekend", "weekend"],
  ["youth", "youth"],
  ["hasResultsLink", "hasResults"],
  ["past", "withPast"],
] as const;

function dateLabel(filters: Filters): string {
  const period = periodOf(filters.dateFrom, filters.dateTo);
  if (period !== "") {
    return periodLabel(period);
  }
  if (filters.dateFrom === filters.dateTo) {
    return formatDate(filters.dateFrom);
  }
  const from = filters.dateFrom ? `${t("from")} ${formatDate(filters.dateFrom)}` : "";
  const to = filters.dateTo ? `${t("until")} ${formatDate(filters.dateTo)}` : "";
  return [from, to].filter(Boolean).join(" ");
}

function placeFilter(filters: Filters): ActiveFilter[] {
  const place = filters.municipality || (filters.nearLat ? t("nearMe") : "");
  const radius = filters.radiusKm ? `${filters.radiusKm} ${t("km")}` : "";
  const label = place && radius ? `${place} (${radius})` : place || radius;
  if (label === "") {
    return [];
  }
  return [
    { key: "place", label, patch: { municipality: "", nearLat: "", nearLon: "", radiusKm: "" } },
  ];
}

export function activeFilters(filters: Filters): ActiveFilter[] {
  const types = filters.eventTypes.map((code) => ({
    key: code,
    label: eventTypeLabel(code),
    patch: withEventTypes(
      filters,
      filters.eventTypes.filter((other) => other !== code),
    ),
  }));
  const texts = TEXT.filter(([key]) => filters[key] !== "").map(([key, label]) => ({
    key,
    label: label(filters[key]),
    patch: { [key]: emptyFilters[key] },
  }));
  const flags = FLAGS.filter(([key]) => filters[key]).map(([key, label]) => ({
    key,
    label: t(label),
    patch: { [key]: false },
  }));
  const dates =
    filters.dateFrom || filters.dateTo
      ? [{ key: "dates", label: dateLabel(filters), patch: { dateFrom: "", dateTo: "" } }]
      : [];
  return [...types, ...placeFilter(filters), ...dates, ...texts, ...flags];
}
