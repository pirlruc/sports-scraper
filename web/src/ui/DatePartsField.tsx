import { daysIn, joinDate, MONTHS, splitDate } from "../dateParts.ts";
import { t } from "../i18n/catalog.ts";
import { FIELD } from "./styles.ts";

const SMALL = "text-xs font-medium text-soft";

/** One date, picked in the order year, month, day. The same look in every form. */
export function DatePartsField({
  testId,
  label,
  value,
  years,
  onChange,
  withDay = false,
  required = false,
}: {
  testId: string;
  label: string;
  value: string;
  years: readonly string[];
  onChange: (value: string) => void;
  withDay?: boolean;
  required?: boolean;
}) {
  const parts = splitDate(value);
  const days = Array.from({ length: daysIn(parts.year, parts.month) }, (_unused, index) =>
    String(index + 1).padStart(2, "0"),
  );
  return (
    <fieldset data-testid={testId} className="flex min-w-0 flex-col gap-1">
      <legend className={`${SMALL} mb-1`}>
        {label}
        {required ? (
          <span aria-hidden="true" className="text-danger-ink">
            {" "}
            *
          </span>
        ) : null}
      </legend>
      <div className="flex gap-2">
        <label className={`${SMALL} flex min-w-0 flex-1 flex-col gap-1`}>
          <span className="sr-only sm:not-sr-only">{t("year")}</span>
          <select
            data-testid={`${testId}-year`}
            aria-label={`${label}: ${t("year")}`}
            required={required}
            value={parts.year}
            onChange={(event) => onChange(joinDate({ ...parts, year: event.target.value }))}
            className={FIELD}
          >
            <option value="">{required ? t("choose") : t("anyYear")}</option>
            {years.map((year) => (
              <option key={year} value={year}>
                {year}
              </option>
            ))}
          </select>
        </label>
        <label className={`${SMALL} flex min-w-0 flex-[1.4] flex-col gap-1`}>
          <span className="sr-only sm:not-sr-only">{t("month")}</span>
          <select
            data-testid={`${testId}-month`}
            aria-label={`${label}: ${t("month")}`}
            required={required}
            disabled={!parts.year}
            value={parts.month}
            onChange={(event) => onChange(joinDate({ ...parts, month: event.target.value }))}
            className={`${FIELD} disabled:opacity-60`}
          >
            <option value="">{required ? t("choose") : t("anyMonth")}</option>
            {MONTHS.map(([code, name]) => (
              <option key={code} value={code}>
                {name}
              </option>
            ))}
          </select>
        </label>
        {withDay ? (
          <label className={`${SMALL} flex min-w-0 flex-1 flex-col gap-1`}>
            <span className="sr-only sm:not-sr-only">{t("day")}</span>
            <select
              data-testid={`${testId}-day`}
              aria-label={`${label}: ${t("day")}`}
              required={required}
              disabled={!parts.month}
              value={parts.day}
              onChange={(event) => onChange(joinDate({ ...parts, day: event.target.value }))}
              className={`${FIELD} disabled:opacity-60`}
            >
              <option value="">{t("choose")}</option>
              {days.map((day) => (
                <option key={day} value={day}>
                  {Number(day)}
                </option>
              ))}
            </select>
          </label>
        ) : null}
      </div>
    </fieldset>
  );
}
