import type { FacetsOut } from "../../api/client.ts";
import { facetText, isEmptyOption } from "../../facets.ts";
import { withEventTypes } from "../../filterRules.ts";
import {
  EVENT_TYPES,
  isEventType,
  toggleCode,
  type EventTypeCode,
  type Filters,
} from "../../filters.ts";
import { eventTypeLabel, t } from "../../i18n/catalog.ts";
import { TypeIcon } from "../Badges.tsx";
import { choiceClass, SCROLL_ROW, WRAP_ROW } from "../styles.ts";
import { typeClass } from "../tones.ts";

const TEST_ID: Record<EventTypeCode, string> = {
  road: "tab-road",
  trail: "tab-trail",
  walk: "type-walk",
  cross_country: "type-cross",
  track: "type-track",
  ocr: "type-ocr",
};

/** The types of race with their colours. It filters, and it is the legend of the map and the month. */
export function TypeFilter({
  filters,
  facets,
  wrap = false,
  onChange,
}: {
  filters: Filters;
  facets?: FacetsOut;
  /** In a panel, the choices wrap. On a page of its own, a phone scrolls them. */
  wrap?: boolean;
  onChange: (patch: Partial<Filters>) => void;
}) {
  const none = filters.eventTypes.length === 0;
  return (
    <div
      role="group"
      aria-label={t("modality")}
      data-testid="tabs"
      className={wrap ? WRAP_ROW : SCROLL_ROW}
    >
      <button
        type="button"
        className={choiceClass(none, "tab")}
        data-testid="tab-all"
        aria-pressed={none}
        onClick={() => onChange({ eventTypes: [] })}
      >
        {t("tabAll")}
      </button>
      {EVENT_TYPES.map((code) => {
        const active = filters.eventTypes.includes(code);
        const tone = active
          ? "border-(--type) bg-[color-mix(in_srgb,var(--type)_16%,var(--surface))] text-ink inset-ring-1 inset-ring-(--type)"
          : undefined;
        return (
          <button
            key={code}
            type="button"
            className={`${typeClass(code)} ${choiceClass(active, "tab", { tone, empty: none && isEmptyOption(facets?.event_type, code) })}`}
            data-testid={TEST_ID[code]}
            aria-pressed={active}
            onClick={() =>
              onChange(
                withEventTypes(filters, toggleCode(filters.eventTypes, code).filter(isEventType)),
              )
            }
          >
            <TypeIcon code={code} />
            {eventTypeLabel(code)}
            {facetText(facets?.event_type, code)}
          </button>
        );
      })}
    </div>
  );
}
