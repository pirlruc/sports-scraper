/** The type and the registration status of a race. Only the type has a colour of its own. */
import {
  Footprints,
  Milestone,
  Mountain,
  Timer,
  Trees,
  TrafficCone,
  type LucideIcon,
} from "lucide-react";

import type { EventSummary } from "../api/client.ts";
import { enrollmentLabel, eventTypeLabel } from "../i18n/catalog.ts";
import { statusDot, typeClass } from "./tones.ts";

type TypeCode = EventSummary["event_type"];

const ICONS: Record<TypeCode, LucideIcon> = {
  road: Milestone,
  trail: Mountain,
  walk: Footprints,
  cross_country: Trees,
  track: Timer,
  ocr: TrafficCone,
};

const BADGE = "inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-medium";

export function TypeIcon({ code }: { code: TypeCode }) {
  const Icon = ICONS[code];
  return <Icon aria-hidden="true" className={`${typeClass(code)} size-4 shrink-0 text-(--type)`} />;
}

export function TypeBadge({ code, testId }: { code: TypeCode; testId?: string }) {
  return (
    <span
      data-testid={testId}
      className={`${BADGE} ${typeClass(code)} bg-[color-mix(in_srgb,var(--type)_12%,var(--surface))] text-ink`}
    >
      <TypeIcon code={code} />
      {eventTypeLabel(code)}
    </span>
  );
}

export function StatusBadge({
  code,
  testId,
}: {
  code: EventSummary["enrollment_status"];
  testId?: string;
}) {
  return (
    <span data-testid={testId} className={`${BADGE} border border-line text-soft`}>
      <span aria-hidden="true" className={`size-2 rounded-full ${statusDot(code)}`} />
      {enrollmentLabel(code)}
    </span>
  );
}
