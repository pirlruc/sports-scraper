/** Limits and dependencies between filters. A value at its boundary means no limit. */

import type { EventTypeCode, Filters } from "./filters.ts";

export interface RangeLimits {
  min: number;
  max: number;
  step: number;
  /** The end of the scale that stands for "no limit". */
  open: "min" | "max";
}

export const RANGES = {
  minDistanceKm: { min: 0, max: 200, step: 1, open: "min" },
  maxDistanceKm: { min: 0, max: 200, step: 1, open: "max" },
  minElevationM: { min: 0, max: 5000, step: 50, open: "min" },
} as const satisfies Record<string, RangeLimits>;

const ROAD_BUCKETS = [
  "5k",
  "under_10k",
  "10k",
  "15k",
  "half_marathon",
  "marathon",
  "other_road",
] as const;
const TRAIL_BUCKETS = [
  "short_trail",
  "long_trail",
  "ultra_trail",
  "100k_plus",
  "vertical_km",
] as const;

/** Return the text to keep: empty at the open end or when it is not a number. */
export function cleanRange(text: string, limits: RangeLimits): string {
  const value = Number(text);
  if (text.trim() === "" || !Number.isFinite(value)) {
    return "";
  }
  if (limits.open === "min") {
    return value <= limits.min ? "" : String(Math.min(value, limits.max));
  }
  return value >= limits.max || value < limits.min ? "" : String(value);
}

/** Keep the smallest distance at or below the largest one. The edited end yields. */
export function clampDistance(
  text: string,
  end: "minDistanceKm" | "maxDistanceKm",
  filters: Filters,
): string {
  const cleaned = cleanRange(text, RANGES[end]);
  const other = end === "minDistanceKm" ? filters.maxDistanceKm : filters.minDistanceKm;
  if (cleaned === "" || other === "") {
    return cleaned;
  }
  const crossed =
    end === "minDistanceKm" ? Number(cleaned) > Number(other) : Number(cleaned) < Number(other);
  return crossed ? other : cleaned;
}

/** Clean the ranges of a shared link, where anything can be written. */
export function cleanRanges(filters: Filters): Filters {
  const low = cleanRange(filters.minDistanceKm, RANGES.minDistanceKm);
  const high = cleanRange(filters.maxDistanceKm, RANGES.maxDistanceKm);
  const swapped = low !== "" && high !== "" && Number(low) > Number(high);
  return {
    ...filters,
    minDistanceKm: swapped ? high : low,
    maxDistanceKm: swapped ? low : high,
    minElevationM: cleanRange(filters.minElevationM, RANGES.minElevationM),
  };
}

/** Return the distance groups that the chosen modalities can have. */
export function bucketsFor(types: readonly EventTypeCode[]): readonly string[] {
  if (types.length === 0) {
    return [...ROAD_BUCKETS, ...TRAIL_BUCKETS];
  }
  const road = types.some((code) => code !== "trail" && code !== "walk");
  return [...(road ? ROAD_BUCKETS : []), ...(types.includes("trail") ? TRAIL_BUCKETS : [])];
}

/** Change the modalities and drop a distance group that they cannot have. */
export function withEventTypes(
  filters: Filters,
  eventTypes: readonly EventTypeCode[],
): Partial<Filters> {
  if (filters.distanceBucket === "" || bucketsFor(eventTypes).includes(filters.distanceBucket)) {
    return { eventTypes };
  }
  return { eventTypes, distanceBucket: "" };
}

/** There is a place to measure distances from: the user's location or a town. */
export function hasOrigin(filters: Filters): boolean {
  return filters.nearLat !== "" || filters.municipality !== "";
}

/** Nearest first needs a place. Without one the list goes back to date order. */
export function keepSort(filters: Filters): Filters {
  return filters.sort === "near" && !hasOrigin(filters) ? { ...filters, sort: "date" } : filters;
}
