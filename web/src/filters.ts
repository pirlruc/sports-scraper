/** Explorer query shared by the list, the map, and the iCalendar link. */
export interface Filters {
  eventType: "" | "road_running" | "trail_running";
  distanceBucket: string;
  minDistanceKm: string;
  maxDistanceKm: string;
  minElevationM: string;
  region: string;
  district: string;
  dateFrom: string;
  dateTo: string;
  enrollmentStatus: string;
  certification: string;
  view: "list" | "card" | "calendar" | "map";
}

export const emptyFilters: Filters = {
  eventType: "",
  distanceBucket: "",
  minDistanceKm: "",
  maxDistanceKm: "",
  minElevationM: "",
  region: "",
  district: "",
  dateFrom: "",
  dateTo: "",
  enrollmentStatus: "",
  certification: "",
  view: "list",
};

const KEYS: Record<keyof Filters, string> = {
  eventType: "event_type",
  distanceBucket: "distance_bucket",
  minDistanceKm: "min_distance_km",
  maxDistanceKm: "max_distance_km",
  minElevationM: "min_elevation_m",
  region: "region",
  district: "district",
  dateFrom: "date_from",
  dateTo: "date_to",
  enrollmentStatus: "enrollment_status",
  certification: "certification",
  view: "view",
};

export function toSearchParams(filters: Filters): URLSearchParams {
  const params = new URLSearchParams();
  for (const key of Object.keys(KEYS) as (keyof Filters)[]) {
    const value = filters[key];
    if (value && !(key === "view" && value === "list")) {
      params.set(KEYS[key], value);
    }
  }
  return params;
}

function writeFilter<K extends keyof Filters>(target: Filters, key: K, value: Filters[K]): void {
  target[key] = value;
}

export function fromSearchParams(params: URLSearchParams): Filters {
  const next = { ...emptyFilters };
  for (const key of Object.keys(KEYS) as (keyof Filters)[]) {
    const value = params.get(KEYS[key]);
    if (value) {
      writeFilter(next, key, value as Filters[typeof key]);
    }
  }
  return next;
}

export function monthBounds(value: string): { dateFrom: string; dateTo: string } {
  if (!value) {
    return { dateFrom: "", dateTo: "" };
  }
  const [yearText, monthText] = value.split("-");
  const year = Number(yearText);
  const month = Number(monthText);
  const last = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const monthPad = String(month).padStart(2, "0");
  return {
    dateFrom: `${year}-${monthPad}-01`,
    dateTo: `${year}-${monthPad}-${String(last).padStart(2, "0")}`,
  };
}

export function icsHref(baseUrl: string, filters: Filters): string {
  const params = toSearchParams({ ...filters, view: "list" });
  const query = params.toString();
  return `${baseUrl}/api/v1/calendar/events.ics${query ? `?${query}` : ""}`;
}
