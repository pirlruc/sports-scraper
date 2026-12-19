/** Badge colours. The label always says the same thing, so colour is never the only sign. */
import type { EventSummary } from "../api/client.ts";

const MODALITY: Record<EventSummary["event_type"], string> = {
  trail: "bg-emerald-soft text-emerald-ink",
  road: "bg-sky-soft text-sky-ink",
  walk: "bg-amber-soft text-amber-ink",
  cross_country: "bg-violet-soft text-violet-ink",
  track: "bg-orange-soft text-orange-ink",
  ocr: "bg-violet-soft text-violet-ink",
};

const STATUS: Record<EventSummary["enrollment_status"], string> = {
  open: "bg-green-soft text-green-ink",
  opening_soon: "bg-sky-soft text-sky-ink",
  closing_soon: "bg-amber-soft text-amber-ink",
  sold_out: "bg-danger-soft text-danger-ink",
  cancelled: "bg-danger-soft text-danger-ink",
  upcoming: "bg-strong text-soft",
  unconfirmed: "bg-strong text-soft",
  completed: "bg-strong text-soft",
};

export function modalityTone(code: EventSummary["event_type"]): string {
  return MODALITY[code];
}

export function statusTone(code: EventSummary["enrollment_status"]): string {
  return STATUS[code];
}
