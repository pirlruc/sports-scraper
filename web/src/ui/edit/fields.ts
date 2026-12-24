/** Which facts can be corrected, and how each one is typed. */
import type { DistanceFacts, Facts } from "../../edit.ts";
import { EVENT_TYPES } from "../../filters.ts";
import {
  eventTypeLabel,
  regionLabel,
  sourceLabel,
  statusLabel,
  subDisciplineLabel,
  t,
} from "../../i18n/catalog.ts";
import type { FieldSpec } from "./Field.tsx";

const SUBS = [...EVENT_TYPES, "ultra_trail", "skyrunning", "vertical_km"];
const TIMING = ["lap2go", "stopandgo", "xistarca", "trilhoperdido", "recordepessoal"];

function options(codes: readonly string[], label: (code: string) => string) {
  return codes.map((code) => [code, label(code)] as const);
}

type Spec<Row> = FieldSpec & { key: keyof Row & string };

export const EVENT_GROUPS: { title: string; fields: Spec<Facts>[] }[] = [
  {
    title: t("detail"),
    fields: [
      { key: "name", label: t("raceName"), kind: "text", required: true },
      {
        key: "event_type",
        label: t("eventType"),
        kind: "choice",
        options: options(EVENT_TYPES, eventTypeLabel),
      },
      {
        key: "status",
        label: t("raceStatus"),
        kind: "choice",
        options: options(["upcoming", "unconfirmed", "cancelled", "completed"], statusLabel),
      },
      { key: "start_date", label: t("startDate"), kind: "date", required: true },
      { key: "end_date", label: t("lastDay"), kind: "date" },
      { key: "start_time", label: t("start"), kind: "time" },
      { key: "organizer_name", label: t("organizer"), kind: "text" },
      { key: "edition_number", label: t("edition"), kind: "number", min: 1, max: 999 },
      { key: "is_youth", label: t("youthRace"), kind: "flag" },
      { key: "circuits", label: t("circuitsByLine"), kind: "lines" },
    ],
  },
  {
    title: t("groupPlace"),
    fields: [
      { key: "municipality", label: t("municipality"), kind: "text" },
      { key: "locality", label: t("locality"), kind: "text" },
      { key: "district", label: t("district"), kind: "text" },
      {
        key: "region",
        label: t("regionLabel"),
        kind: "choice",
        options: options(["mainland", "madeira", "azores"], regionLabel),
      },
    ],
  },
  {
    title: t("links"),
    fields: [
      { key: "official_url", label: t("official"), kind: "url" },
      { key: "registration_url", label: t("enrollment"), kind: "url" },
      { key: "regulamento_url", label: t("regulation"), kind: "url" },
      { key: "guia_do_atleta_url", label: t("guide"), kind: "url" },
      { key: "news_url", label: t("news"), kind: "url" },
      { key: "results_url", label: t("results"), kind: "url" },
    ],
  },
  {
    title: t("logistics"),
    fields: [
      { key: "start_place", label: t("meetingPlace"), kind: "text" },
      { key: "bib_pickup_info", label: t("bibPickup"), kind: "area" },
      { key: "mandatory_gear_summary", label: t("gear"), kind: "area" },
      { key: "refund_transfer_policy", label: t("refund"), kind: "area" },
      {
        key: "timing_provider",
        label: t("timing"),
        kind: "choice",
        options: [["", t("unknown")], ...options(TIMING, sourceLabel)],
      },
      { key: "has_chip_timing", label: t("chipTiming"), kind: "maybe" },
      { key: "has_pacers", label: t("pacers"), kind: "maybe" },
      { key: "has_bag_drop", label: t("bagDrop"), kind: "flag" },
      { key: "has_showers", label: t("showers"), kind: "flag" },
      { key: "has_shuttle", label: t("shuttle"), kind: "flag" },
      { key: "includes_post_race_meal", label: t("meal"), kind: "flag" },
      { key: "includes_tshirt", label: t("tshirt"), kind: "flag" },
      { key: "includes_medal", label: t("medal"), kind: "flag" },
    ],
  },
];

export const DISTANCE_FIELDS: Spec<DistanceFacts>[] = [
  { key: "name", label: t("distanceTitle"), kind: "text", required: true },
  {
    key: "distance_km",
    label: `${t("raceDistance")} (km)`,
    kind: "decimal",
    required: true,
    min: 0.01,
    max: 500,
  },
  {
    key: "sub_discipline",
    label: t("eventType"),
    kind: "choice",
    options: options(SUBS, subDisciplineLabel),
  },
  { key: "elevation_gain_m", label: `${t("climb")} (m)`, kind: "number", min: 0, max: 25_000 },
  { key: "elevation_loss_m", label: `${t("descent")} (m)`, kind: "number", min: 0, max: 25_000 },
  { key: "cutoff_minutes", label: `${t("cutoff")} (min)`, kind: "number", min: 1, max: 10_000 },
  { key: "aid_stations_count", label: t("aid"), kind: "number", min: 0, max: 100 },
  { key: "itra_points", label: t("itra"), kind: "number", min: 0, max: 6 },
  { key: "min_age", label: t("minAge"), kind: "number", min: 0, max: 99 },
  { key: "max_participants", label: t("maxParticipants"), kind: "number", min: 0, max: 100_000 },
  { key: "gpx_url", label: t("gpx"), kind: "url" },
  { key: "is_youth", label: t("youthRace"), kind: "flag" },
  { key: "is_active", label: t("shownToReaders"), kind: "flag" },
];

const EVERY: readonly FieldSpec[] = [
  ...EVENT_GROUPS.flatMap((group) => group.fields),
  ...DISTANCE_FIELDS,
  {
    key: "sub_discipline",
    label: t("eventType"),
    kind: "choice",
    options: options(SUBS, subDisciplineLabel),
  },
];

function optionText(key: string, value: unknown): string | undefined {
  return EVERY.find((spec) => spec.key === key)?.options?.find(([code]) => code === value)?.[1];
}

/** A fact as a reader would see it. */
export function shown(key: string, value: unknown): string {
  if (typeof value === "boolean") {
    return t(value ? "yes" : "no");
  }
  if (Array.isArray(value)) {
    return value.join(", ") || "—";
  }
  return optionText(key, value) || String(value ?? "") || "—";
}

export function labelOf(key: string): string {
  return EVERY.find((spec) => spec.key === key)?.label ?? key;
}
