/** Explorer query shared by the list, the map, and the iCalendar link. */

import type { paths } from "./api/schema.d.ts";
import { cleanRanges, keepSort } from "./filterRules.ts";
import { lisbonToday } from "./format.ts";

export const EVENT_TYPES = ["road", "trail", "walk", "cross_country", "track", "ocr"] as const;
export const SORTS = ["date", "-date", "distance_km", "price", "name", "near"] as const;

export type EventTypeCode = (typeof EVENT_TYPES)[number];
export type SortCode = (typeof SORTS)[number];
export type EventQuery = NonNullable<paths["/api/v1/events"]["get"]["parameters"]["query"]>;

export interface Filters {
  eventTypes: readonly EventTypeCode[];
  distanceBucket: string;
  minDistanceKm: string;
  maxDistanceKm: string;
  minElevationM: string;
  region: string;
  district: string;
  municipality: string;
  nearLat: string;
  nearLon: string;
  radiusKm: string;
  q: string;
  dateFrom: string;
  dateTo: string;
  enrollmentStatus: string;
  certification: string;
  circuit: string;
  weekend: boolean;
  youth: boolean;
  priceMaxEur: string;
  hasResultsLink: boolean;
  /** Show races that already happened too. */
  past: boolean;
  sort: SortCode;
  view: "list" | "card" | "calendar" | "map";
}

export const emptyFilters: Filters = {
  eventTypes: [],
  distanceBucket: "",
  minDistanceKm: "",
  maxDistanceKm: "",
  minElevationM: "",
  region: "",
  district: "",
  municipality: "",
  nearLat: "",
  nearLon: "",
  radiusKm: "",
  q: "",
  dateFrom: "",
  dateTo: "",
  enrollmentStatus: "",
  certification: "",
  circuit: "",
  weekend: false,
  youth: false,
  priceMaxEur: "",
  hasResultsLink: false,
  past: false,
  sort: "date",
  view: "list",
};

type ScalarKey =
  | "distanceBucket"
  | "minDistanceKm"
  | "maxDistanceKm"
  | "minElevationM"
  | "region"
  | "district"
  | "municipality"
  | "nearLat"
  | "nearLon"
  | "radiusKm"
  | "q"
  | "dateFrom"
  | "dateTo"
  | "enrollmentStatus"
  | "certification"
  | "circuit";

const SCALAR: Record<string, ScalarKey> = {
  distance_bucket: "distanceBucket",
  min_distance_km: "minDistanceKm",
  max_distance_km: "maxDistanceKm",
  min_elevation_m: "minElevationM",
  region: "region",
  district: "district",
  municipality: "municipality",
  near_lat: "nearLat",
  near_lon: "nearLon",
  radius_km: "radiusKm",
  q: "q",
  date_from: "dateFrom",
  date_to: "dateTo",
  enrollment_status: "enrollmentStatus",
  certification: "certification",
  circuit: "circuit",
};

export function isEventType(value: string): value is EventTypeCode {
  return (EVENT_TYPES as readonly string[]).includes(value);
}

export function parseSort(value: string | null): SortCode {
  if (value !== null && (SORTS as readonly string[]).includes(value)) {
    return value as SortCode;
  }
  return "date";
}

function parseView(value: string | null): Filters["view"] {
  if (value === "card" || value === "calendar" || value === "map") {
    return value;
  }
  return "list";
}

export function toggleCode(values: readonly string[], code: string): string[] {
  if (values.includes(code)) {
    return values.filter((item) => item !== code);
  }
  return [...values, code];
}

export function toSearchParams(filters: Filters): URLSearchParams {
  const params = new URLSearchParams();
  for (const code of filters.eventTypes) {
    params.append("event_type", code);
  }
  writeScalars(params, filters);
  if (filters.view !== "list") {
    params.set("view", filters.view);
  }
  writeFlags(params, filters);
  if (filters.sort !== "date") {
    params.set("sort", filters.sort);
  }
  return params;
}

export function fromSearchParams(params: URLSearchParams): Filters {
  const next: Filters = { ...emptyFilters, eventTypes: [] };
  for (const [query, key] of Object.entries(SCALAR)) {
    const value = params.get(query);
    if (value) {
      next[key] = value;
    }
  }
  next.eventTypes = params.getAll("event_type").filter(isEventType);
  next.weekend = flag(params, "weekend");
  next.youth = flag(params, "youth");
  next.hasResultsLink = flag(params, "has_results_link");
  next.past = flag(params, "past");
  next.priceMaxEur = params.get("price_max_eur") ?? "";
  next.sort = parseSort(params.get("sort"));
  next.view = parseView(params.get("view"));
  return keepSort(cleanRanges(next));
}

/** Without dates, the list starts today. Results belong to races of the past, so they lift that. */
export function startsToday(filters: Filters): boolean {
  return (
    !filters.past && !filters.hasResultsLink && filters.dateFrom === "" && filters.dateTo === ""
  );
}

export function toEventQuery(filters: Filters, today = lisbonToday()): EventQuery {
  const query: EventQuery = {};
  writeTypes(query, filters.eventTypes);
  writeQueryText(query, filters);
  writeQueryNumbers(query, filters);
  if (filters.weekend) {
    query.weekend = true;
  }
  if (filters.youth) {
    query.youth = true;
  }
  if (filters.hasResultsLink) {
    query.has_results_link = true;
  }
  const price = optionalNumber(filters.priceMaxEur);
  if (price !== undefined) {
    query.price_max_eur = price;
  }
  if (filters.sort !== "date") {
    query.sort = filters.sort;
  }
  if (startsToday(filters)) {
    query.date_from = today;
  }
  return query;
}

export function icsHref(
  baseUrl: string,
  filters: Filters,
  feed: "events" | "enrollments" = "events",
): string {
  const params = toSearchParams({ ...filters, view: "list", sort: "date", past: false });
  const query = params.toString();
  return `${baseUrl}/api/v1/calendar/${feed}.ics${query ? `?${query}` : ""}`;
}

/** A calendar app follows a webcal link and keeps the feed up to date. */
export function subscribeHref(icsUrl: string): string {
  return icsUrl.replace(/^https?:/, "webcal:");
}

function writeScalars(params: URLSearchParams, filters: Filters): void {
  for (const [query, key] of Object.entries(SCALAR)) {
    const value = filters[key];
    if (value) {
      params.set(query, value);
    }
  }
}

function writeFlags(params: URLSearchParams, filters: Filters): void {
  if (filters.weekend) {
    params.set("weekend", "true");
  }
  if (filters.youth) {
    params.set("youth", "true");
  }
  if (filters.hasResultsLink) {
    params.set("has_results_link", "true");
  }
  if (filters.past) {
    params.set("past", "true");
  }
  if (filters.priceMaxEur !== "") {
    params.set("price_max_eur", filters.priceMaxEur);
  }
}

function writeTypes(query: EventQuery, types: readonly EventTypeCode[]): void {
  if (types.length === 1) {
    query.event_type = types[0];
  } else if (types.length > 1) {
    query.event_type = [...types];
  }
}

// The text filters that go to the API as they are.
const TEXT_PARAMS = [
  ["distanceBucket", "distance_bucket"],
  ["region", "region"],
  ["district", "district"],
  ["dateFrom", "date_from"],
  ["dateTo", "date_to"],
  ["enrollmentStatus", "enrollment_status"],
  ["certification", "certification"],
  ["circuit", "circuit"],
  ["q", "q"],
] as const satisfies readonly (readonly [keyof Filters, keyof EventQuery])[];

function writeQueryText(query: EventQuery, filters: Filters): void {
  const target = query as Record<string, unknown>;
  for (const [field, param] of TEXT_PARAMS) {
    if (filters[field]) {
      target[param] = filters[field];
    }
  }
  if (filters.municipality && !filters.nearLat) {
    query.municipality = filters.municipality;
  }
}

/** The map and the month show every race at once, so they ask for the largest page. */
export function isWide(view: Filters["view"]): boolean {
  return view === "map" || view === "calendar";
}

export function pageLimit(params: URLSearchParams): { limit?: number } {
  const parsed = Number(params.get("limit"));
  if (!Number.isInteger(parsed) || parsed < 1 || parsed > 200) {
    return isWide(parseView(params.get("view"))) ? { limit: 200 } : {};
  }
  return { limit: parsed };
}

const NUMBER_PARAMS = [
  ["minDistanceKm", "min_distance_km"],
  ["maxDistanceKm", "max_distance_km"],
  ["minElevationM", "min_elevation_m"],
] as const satisfies readonly (readonly [keyof Filters, keyof EventQuery])[];

function writeQueryNumbers(query: EventQuery, filters: Filters): void {
  for (const [field, param] of NUMBER_PARAMS) {
    const value = optionalNumber(filters[field]);
    if (value !== undefined) {
      query[param] = value;
    }
  }
  writeNear(query, filters);
}

/** A radius needs a centre: the location, or a town. */
function writeNear(query: EventQuery, filters: Filters): void {
  const latitude = optionalNumber(filters.nearLat);
  const longitude = optionalNumber(filters.nearLon);
  const radius = optionalNumber(filters.radiusKm);
  if (latitude !== undefined && longitude !== undefined) {
    query.near_lat = latitude;
    query.near_lon = longitude;
  }
  const centred =
    (latitude !== undefined && longitude !== undefined) || filters.municipality !== "";
  if (radius !== undefined && centred) {
    query.radius_km = radius;
  }
}

function optionalNumber(value: string): number | undefined {
  if (!value) {
    return undefined;
  }
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}

function flag(params: URLSearchParams, key: string): boolean {
  const value = params.get(key);
  return value === "true" || value === "1";
}
