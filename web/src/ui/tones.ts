/** Colours with a meaning. A label or an icon always says the same thing. */
import type { EventSummary } from "../api/client.ts";

const STATUS_DOT: Record<EventSummary["enrollment_status"], string> = {
  open: "bg-green-ink",
  opening_soon: "bg-sky-ink",
  closing_soon: "bg-amber-ink",
  sold_out: "bg-danger",
  cancelled: "bg-danger",
  upcoming: "bg-edge",
  unconfirmed: "bg-edge",
  completed: "bg-edge",
};

/** The class that sets the colour of a type for the element and what is inside it. */
export function typeClass(code: EventSummary["event_type"]): string {
  return `type-${code}`;
}

export function statusDot(code: EventSummary["enrollment_status"]): string {
  return STATUS_DOT[code];
}
