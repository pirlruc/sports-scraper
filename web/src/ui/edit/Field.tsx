import type { ReactNode } from "react";
import { t } from "../../i18n/catalog.ts";
import { FIELD, FIELD_LABEL } from "../styles.ts";

type Value = string | number | boolean | readonly string[] | null | undefined;

export interface FieldSpec {
  key: string;
  label: string;
  kind:
    | "text"
    | "url"
    | "date"
    | "time"
    | "number"
    | "decimal"
    | "area"
    | "lines"
    | "flag"
    | "maybe"
    | "choice";
  options?: readonly (readonly [string, string])[];
  required?: boolean;
  min?: number;
  max?: number;
}

const INPUT: Partial<Record<FieldSpec["kind"], string>> = {
  text: "text",
  url: "url",
  date: "date",
  time: "time",
  number: "number",
  decimal: "number",
};
const MAYBE = { "": null, yes: true, no: false } as const;

/** These take several lines, so they get the whole width. */
function isWide(kind: FieldSpec["kind"]): boolean {
  return kind === "area" || kind === "lines";
}

/** Read a typed value. An empty number, date, or time is no value. */
function read(kind: FieldSpec["kind"], text: string): Value {
  if (kind === "lines") {
    return text.split("\n");
  }
  if (kind === "number" || kind === "decimal") {
    return text === "" ? null : Number(text);
  }
  return (kind === "date" || kind === "time") && text === "" ? null : text;
}

/** A value as the control holds it. A list has one line per item. */
function written(value: Value): string {
  return Array.isArray(value) ? value.join("\n") : String(value ?? "");
}

function maybeCode(value: Value): string {
  return value == null ? "" : value ? "yes" : "no";
}

/** One value of the form, drawn by its kind. */
export function Field({
  spec,
  value,
  testId,
  note,
  onChange,
}: {
  spec: FieldSpec;
  value: Value;
  testId: string;
  note?: ReactNode;
  onChange: (value: Value) => void;
}) {
  if (spec.kind === "flag") {
    return (
      <div className="flex flex-wrap items-center gap-2">
        <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
          <input
            type="checkbox"
            data-testid={testId}
            checked={value === true}
            onChange={(event) => onChange(event.target.checked)}
            className="size-5 accent-accent"
          />
          {spec.label}
        </label>
        {note}
      </div>
    );
  }
  return (
    <div className={`min-w-0 ${isWide(spec.kind) ? "sm:col-span-2" : ""}`}>
      <label className={FIELD_LABEL}>
        {spec.label}
        <Control spec={spec} value={value} testId={testId} onChange={onChange} />
      </label>
      {note}
    </div>
  );
}

function Control({
  spec,
  value,
  testId,
  onChange,
}: {
  spec: FieldSpec;
  value: Value;
  testId: string;
  onChange: (value: Value) => void;
}) {
  const text = written(value);
  if (isWide(spec.kind)) {
    return (
      <textarea
        data-testid={testId}
        rows={3}
        maxLength={2000}
        value={text}
        onChange={(event) => onChange(read(spec.kind, event.target.value))}
        className={`${FIELD} py-2`}
      />
    );
  }
  if (spec.kind === "maybe") {
    return (
      <select
        data-testid={testId}
        value={maybeCode(value)}
        onChange={(event) => onChange(MAYBE[event.target.value as keyof typeof MAYBE])}
        className={FIELD}
      >
        <option value="">{t("unknown")}</option>
        <option value="yes">{t("yes")}</option>
        <option value="no">{t("no")}</option>
      </select>
    );
  }
  if (spec.kind === "choice") {
    return (
      <select
        data-testid={testId}
        value={text}
        onChange={(event) => onChange(event.target.value)}
        className={FIELD}
      >
        {spec.options?.map(([code, label]) => (
          <option key={code} value={code}>
            {label}
          </option>
        ))}
      </select>
    );
  }
  return (
    <input
      data-testid={testId}
      type={INPUT[spec.kind]}
      value={spec.kind === "time" ? text.slice(0, 5) : text}
      required={spec.required}
      min={spec.min}
      max={spec.max}
      step={spec.kind === "decimal" ? "any" : undefined}
      onChange={(event) => onChange(read(spec.kind, event.target.value))}
      className={FIELD}
    />
  );
}
