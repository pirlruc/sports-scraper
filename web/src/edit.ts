/** The edit form keeps a working copy. Only what differs from the stored event is sent. */
import type { components } from "./api/schema.d.ts";

type Schemas = components["schemas"];
export type EditableEvent = Schemas["EventEditOut"];
export type EventEdit = Schemas["EventEdit"];
export type Facts = Schemas["EventFacts"];
type EditableDistance = Schemas["DistanceEditOut"];
export type DistanceFacts = Schemas["DistanceFacts"];
export type Phase = Schemas["PhaseFacts"];
type DistanceEdit = Schemas["DistanceEdit"];
export type LockCode = NonNullable<EventEdit["unlock"]>[number];

export interface DistanceCopy {
  /** Stable in the form, also for a distance that has no id yet. */
  key: string;
  id: string | null;
  facts: DistanceFacts;
  phases: Phase[];
  unlock: boolean;
}

export interface WorkingCopy {
  facts: Facts;
  unlock: LockCode[];
  distances: DistanceCopy[];
}

const TOGETHER: Partial<Record<keyof Facts, LockCode>> = {
  sub_discipline: "event_type",
  municipality: "place",
  district: "place",
  region: "place",
  start_date: "dates",
  end_date: "dates",
};

/** Fields that only make sense together have one lock. */
export function lockOf(field: keyof Facts): LockCode {
  return TOGETHER[field] ?? (field as LockCode);
}

export function copyOf(event: EditableEvent): WorkingCopy {
  return {
    facts: event.facts,
    unlock: [],
    distances: event.distances.map((row) => ({
      key: row.id,
      id: row.id,
      facts: row.facts,
      phases: row.phases,
      unlock: false,
    })),
  };
}

let added = 0;

/** A distance that is not stored yet. It has the type of the race until told otherwise. */
export function newDistance(race: Facts, facts: Partial<DistanceFacts>): DistanceCopy {
  added += 1;
  return {
    key: `new-${added}`,
    id: null,
    phases: [],
    unlock: false,
    facts: {
      name: "",
      distance_km: 10,
      sub_discipline: race.event_type,
      is_active: true,
      is_youth: false,
      min_age: null,
      start_datetime: null,
      elevation_gain_m: null,
      elevation_loss_m: null,
      cutoff_minutes: null,
      aid_stations_count: null,
      itra_points: null,
      max_participants: null,
      gpx_url: "",
      ...facts,
    },
  };
}

/** One name per line, as typed. A blank line is no name. */
function withoutBlanks(facts: Facts): Facts {
  return { ...facts, circuits: facts.circuits.map((name) => name.trim()).filter(Boolean) };
}

/** Lists are equal when their values are. */
function differs(before: unknown, after: unknown): boolean {
  return Array.isArray(after) ? JSON.stringify(before) !== JSON.stringify(after) : before !== after;
}

/** The values that differ. */
function changed<Row extends object>(stored: Row, copy: Row): Partial<Row> {
  const keys = Object.keys(copy) as (keyof Row)[];
  return Object.fromEntries(
    keys.filter((key) => differs(stored[key], copy[key])).map((key) => [key, copy[key]]),
  ) as Partial<Row>;
}

/** The phases, when they differ from the stored ones. */
function phasesEdit(
  stored: EditableDistance | undefined,
  copy: DistanceCopy,
): DistanceCopy["phases"] | undefined {
  return JSON.stringify(stored?.phases ?? []) === JSON.stringify(copy.phases)
    ? undefined
    : copy.phases;
}

function distanceEdit(
  stored: EditableDistance | undefined,
  copy: DistanceCopy,
): DistanceEdit | null {
  const facts = stored ? changed(stored.facts, copy.facts) : copy.facts;
  const phases = phasesEdit(stored, copy);
  if (stored && !phases && !copy.unlock && Object.keys(facts).length === 0) {
    return null;
  }
  const edit = { id: copy.id, facts, unlock: copy.unlock };
  return (phases ? { ...edit, phases } : edit) as DistanceEdit;
}

/** What to send, or null when nothing changed. */
export function editBody(event: EditableEvent, copy: WorkingCopy): EventEdit | null {
  const facts = changed(event.facts, withoutBlanks(copy.facts)) as EventEdit["facts"];
  const stored = new Map(event.distances.map((row) => [row.id, row]));
  const distances = copy.distances.flatMap(
    (row) => distanceEdit(stored.get(row.id ?? ""), row) ?? [],
  );
  if (Object.keys(facts ?? {}).length === 0 && distances.length === 0 && copy.unlock.length === 0) {
    return null;
  }
  return { facts, distances, unlock: copy.unlock };
}

/** Take one proposed distance into the form. */
export function acceptDistance(copy: WorkingCopy, item: DistanceEdit): WorkingCopy {
  const facts = (item.facts ?? {}) as Partial<DistanceFacts>;
  const phases = item.phases?.map(phaseOf);
  if (!item.id) {
    return {
      ...copy,
      distances: [...copy.distances, { ...newDistance(copy.facts, facts), phases: phases ?? [] }],
    };
  }
  const distances = copy.distances.map((row) =>
    row.id === item.id
      ? { ...row, facts: { ...row.facts, ...facts }, phases: phases ?? row.phases }
      : row,
  );
  return { ...copy, distances };
}

function phaseOf(item: Schemas["PhaseEdit"]): Phase {
  return {
    phase_name: item.phase_name,
    opens_at:
      item.opens_at ??
      new Date(Math.min(Date.now(), Date.parse(item.closes_at) - 1000)).toISOString(),
    closes_at: item.closes_at,
    price_cents: item.price_cents,
    federated_price_cents: item.federated_price_cents ?? null,
    insurance_cents: item.insurance_cents ?? null,
  };
}

const LISBON = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Europe/Lisbon",
  dateStyle: "short",
  timeStyle: "medium",
});

/** An instant as Lisbon time, in the form that a date and time field takes. */
export function toLisbonField(iso: string | null | undefined): string {
  return iso ? LISBON.format(new Date(iso)).replace(" ", "T") : "";
}

/** A date and time field, read as Lisbon time. */
export function fromLisbonField(value: string): string | null {
  const wall = Date.parse(`${value}Z`);
  if (!Number.isFinite(wall)) {
    return null;
  }
  const shift = Date.parse(`${toLisbonField(new Date(wall).toISOString())}Z`) - wall;
  return new Date(wall - shift).toISOString();
}

/** Euros as typed. An empty field is no price. */
export function toCents(value: string): number | null {
  const euros = Number(value.replace(",", "."));
  return value.trim() && Number.isFinite(euros) ? Math.round(euros * 100) : null;
}

export function toEuros(cents: number | null | undefined): string {
  return cents == null ? "" : String(cents / 100);
}
