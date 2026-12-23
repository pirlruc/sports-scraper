import { useState } from "react";
import {
  fromLisbonField,
  toCents,
  toEuros,
  toLisbonField,
  type DistanceCopy,
  type Phase,
} from "../../edit.ts";
import { formatKm } from "../../format.ts";
import { t } from "../../i18n/catalog.ts";
import { FIELD, FIELD_LABEL, QUIET_BUTTON } from "../styles.ts";
import { Field } from "./Field.tsx";
import { DISTANCE_FIELDS } from "./fields.ts";
import { LockNote } from "./LockNote.tsx";

const WEEK = 7 * 86_400_000;

function emptyPhase(): Phase {
  const now = Date.now();
  return {
    phase_name: "",
    opens_at: new Date(now).toISOString(),
    closes_at: new Date(now + WEEK).toISOString(),
    price_cents: 0,
    federated_price_cents: null,
    insurance_cents: null,
  };
}

/** One distance with its phases. It opens on demand, because a race can have twenty. */
export function DistanceEditor({
  copy,
  locked,
  onChange,
  onRemove,
}: {
  copy: DistanceCopy;
  locked: boolean;
  onChange: (copy: DistanceCopy) => void;
  onRemove: () => void;
}) {
  const id = `distance-${copy.key}`;
  function setPhase(index: number, patch: Partial<Phase>) {
    onChange({
      ...copy,
      phases: copy.phases.map((row, at) => (at === index ? { ...row, ...patch } : row)),
    });
  }
  return (
    <details data-testid={id} open={copy.id === null} className="rounded-lg border border-line p-3">
      <summary className="min-h-11 cursor-pointer content-center text-sm font-semibold text-ink">
        {copy.facts.name || t("newDistance")}{" "}
        {copy.facts.distance_km ? ` · ${formatKm(copy.facts.distance_km)}` : ""}
        {copy.facts.is_active ? "" : ` · ${t("hidden")}`}
      </summary>
      <div className="space-y-4 pt-3">
        <LockNote
          testId={`${id}-lock`}
          name={copy.facts.name}
          locked={locked}
          released={copy.unlock}
          onToggle={() => onChange({ ...copy, unlock: !copy.unlock })}
        />
        <div className="grid gap-3 sm:grid-cols-3">
          {DISTANCE_FIELDS.map((spec) => (
            <Field
              key={spec.key}
              spec={spec}
              testId={`${id}-${spec.key}`}
              value={copy.facts[spec.key]}
              onChange={(value) =>
                onChange({ ...copy, facts: { ...copy.facts, [spec.key]: value } })
              }
            />
          ))}
          <label className={FIELD_LABEL}>
            {t("start")}
            <input
              type="datetime-local"
              data-testid={`${id}-start`}
              value={toLisbonField(copy.facts.start_datetime)}
              onChange={(event) =>
                onChange({
                  ...copy,
                  facts: { ...copy.facts, start_datetime: fromLisbonField(event.target.value) },
                })
              }
              className={FIELD}
            />
          </label>
        </div>
        <h4 className="text-sm font-semibold text-ink">{t("timeline")}</h4>
        <ul className="space-y-3">
          {copy.phases.map((phase, index) => (
            <li key={index} className="grid gap-3 rounded-lg bg-muted p-3 sm:grid-cols-3">
              <PhaseFields
                id={`${id}-phase-${index}`}
                phase={phase}
                onChange={(patch) => setPhase(index, patch)}
              />
              <button
                type="button"
                data-testid={`${id}-phase-${index}-remove`}
                aria-label={`${t("remove")}: ${phase.phase_name}`}
                onClick={() =>
                  onChange({ ...copy, phases: copy.phases.filter((_row, at) => at !== index) })
                }
                className={`${QUIET_BUTTON} self-end`}
              >
                {t("remove")}
              </button>
            </li>
          ))}
        </ul>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            data-testid={`${id}-add-phase`}
            onClick={() => onChange({ ...copy, phases: [...copy.phases, emptyPhase()] })}
            className={QUIET_BUTTON}
          >
            {t("addPhase")}
          </button>
          {copy.id === null ? (
            <button
              type="button"
              data-testid={`${id}-remove`}
              onClick={onRemove}
              className={QUIET_BUTTON}
            >
              {t("removeDistance")}
            </button>
          ) : null}
        </div>
      </div>
    </details>
  );
}

function PhaseFields({
  id,
  phase,
  onChange,
}: {
  id: string;
  phase: Phase;
  onChange: (patch: Partial<Phase>) => void;
}) {
  const times = [
    ["opens_at", t("opensOn")],
    ["closes_at", t("closesOn")],
  ] as const;
  const prices = [
    ["price_cents", t("price")],
    ["federated_price_cents", t("federated")],
    ["insurance_cents", t("insurance")],
  ] as const;
  return (
    <>
      <label className={FIELD_LABEL}>
        {t("phaseName")}
        <input
          required
          maxLength={80}
          data-testid={`${id}-name`}
          value={phase.phase_name}
          onChange={(event) => onChange({ phase_name: event.target.value })}
          className={FIELD}
        />
      </label>
      {times.map(([key, label]) => (
        <label key={key} className={FIELD_LABEL}>
          {label}
          <input
            required
            type="datetime-local"
            step="1"
            data-testid={`${id}-${key}`}
            value={toLisbonField(phase[key])}
            onChange={(event) => {
              const instant = fromLisbonField(event.target.value);
              if (instant) {
                onChange({ [key]: instant });
              }
            }}
            className={FIELD}
          />
        </label>
      ))}
      {prices.map(([key, label]) => (
        <PriceField
          key={key}
          testId={`${id}-${key}`}
          label={`${label} (€)`}
          required={key === "price_cents"}
          cents={phase[key]}
          onChange={(cents) => onChange({ [key]: cents ?? (key === "price_cents" ? 0 : null) })}
        />
      ))}
    </>
  );
}

/** Keeps what was typed, such as "12,", while it stands for the stored price. */
function PriceField({
  testId,
  label,
  required,
  cents,
  onChange,
}: {
  testId: string;
  label: string;
  required: boolean;
  cents: number | null;
  onChange: (cents: number | null) => void;
}) {
  const [text, setText] = useState(() => toEuros(cents));
  return (
    <label className={FIELD_LABEL}>
      {label}
      <input
        inputMode="decimal"
        pattern="[0-9]+([.,][0-9]{0,2})?"
        title="12,50"
        data-testid={testId}
        required={required}
        value={toCents(text) === cents ? text : toEuros(cents)}
        onChange={(event) => {
          setText(event.target.value);
          onChange(toCents(event.target.value));
        }}
        className={FIELD}
      />
    </label>
  );
}
