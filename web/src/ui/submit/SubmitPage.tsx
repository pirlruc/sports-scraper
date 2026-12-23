import { useState } from "react";

import type { Api, SubmissionIn } from "../../api/client.ts";
import { withYearOf, yearsAround } from "../../dateParts.ts";
import { EVENT_TYPES } from "../../filters.ts";
import { eventTypeLabel, regionLabel, t, type MessageKey } from "../../i18n/catalog.ts";
import { DISTRICTS, districtRegion } from "../../place.ts";
import { DatePartsField } from "../DatePartsField.tsx";
import { PlacePicker } from "../explorer/PlacePicker.tsx";
import { PageTitle } from "../States.tsx";
import { FIELD, FIELD_LABEL, MAIN_BUTTON } from "../styles.ts";
import { PrefillBox } from "./PrefillBox.tsx";
import { withPrefill } from "./prefill.ts";

const REGIONS = ["mainland", "madeira", "azores"] as const;
const YEARS = yearsAround(0, 3);

const INITIAL: SubmissionIn = {
  name: "",
  start_date: "",
  event_type: "trail",
  sub_discipline: "",
  region: "mainland",
  district: "",
  municipality: "",
  official_url: "",
  registration_url: "",
  regulamento_url: "",
  guia_do_atleta_url: "",
  organizer_name: "",
  notes: "",
};

type TextKey = "name" | "official_url" | "registration_url" | "regulamento_url" | "organizer_name";

const LINKS: readonly (readonly [TextKey, string, MessageKey])[] = [
  ["official_url", "sub-official", "officialUrl"],
  ["registration_url", "sub-registration", "registrationUrl"],
  ["regulamento_url", "sub-regulamento", "regulamentoUrl"],
];

function Label({ text, required = false }: { text: string; required?: boolean }) {
  return (
    <span>
      {text}
      {required ? (
        <span aria-hidden="true" className="text-danger-ink">
          {" "}
          *
        </span>
      ) : null}
    </span>
  );
}

export function SubmitPage({ api }: { api: Api }) {
  const [form, setForm] = useState<SubmissionIn>(INITIAL);
  const [status, setStatus] = useState<"idle" | "sending" | "ok" | "error">("idle");
  const update = (change: Partial<SubmissionIn>) =>
    setForm((current) => ({ ...current, ...change }));

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setStatus("sending");
    try {
      await api.createSubmission(form);
      setStatus("ok");
      setForm(INITIAL);
    } catch {
      setStatus("error");
    }
  }

  function text(key: TextKey, testId: string, label: MessageKey, kind: "text" | "url" = "text") {
    return (
      <label key={key} className={FIELD_LABEL}>
        <Label text={t(label)} required={key === "name"} />
        <input
          type={kind}
          required={key === "name"}
          data-testid={testId}
          value={form[key]}
          onChange={(e) => update({ [key]: e.target.value })}
          className={FIELD}
        />
      </label>
    );
  }

  return (
    <main data-testid="submit-page" className="mx-auto max-w-2xl space-y-5 px-4 py-6">
      <PageTitle name={t("submit")} />
      <div>
        <h1 className="text-2xl font-bold text-ink">{t("submitTitle")}</h1>
        <p className="text-sm text-soft">{t("submitIntro")}</p>
      </div>
      <PrefillBox
        api={api}
        onFound={(found) => setForm((current) => withPrefill(current, found))}
      />
      <form
        onSubmit={(event) => {
          void onSubmit(event);
        }}
        className="space-y-4 rounded-xl border border-line bg-surface p-5"
      >
        <p className="text-xs text-soft">{t("requiredHelp")}</p>
        {text("name", "sub-name", "raceName")}
        <DatePartsField
          testId="sub-date"
          label={t("startDate")}
          value={form.start_date}
          years={withYearOf(YEARS, form.start_date)}
          withDay
          required
          onChange={(value) => update({ start_date: value })}
        />
        <div className="grid gap-3 sm:grid-cols-2">
          <label className={FIELD_LABEL}>
            <Label text={t("eventType")} required />
            <select
              required
              data-testid="sub-type"
              value={form.event_type}
              onChange={(e) => update({ event_type: e.target.value })}
              className={FIELD}
            >
              {EVENT_TYPES.map((code) => (
                <option key={code} value={code}>
                  {eventTypeLabel(code)}
                </option>
              ))}
            </select>
          </label>
          <label className={FIELD_LABEL}>
            <Label text={t("regionLabel")} required />
            <select
              required
              data-testid="sub-region"
              value={form.region}
              onChange={(e) => update({ region: e.target.value })}
              className={FIELD}
            >
              {REGIONS.map((code) => (
                <option key={code} value={code}>
                  {regionLabel(code)}
                </option>
              ))}
            </select>
          </label>
          <label className={FIELD_LABEL}>
            {t("district")}
            <select
              data-testid="sub-district"
              value={form.district}
              onChange={(e) =>
                update(e.target.value === "" ? { district: "" } : districtRegion(e.target.value))
              }
              className={FIELD}
            >
              <option value="">{t("choose")}</option>
              {DISTRICTS.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <div className={FIELD_LABEL}>
            {t("municipality")}
            <PlacePicker
              api={api}
              testId="sub-municipality"
              value={form.municipality}
              onPick={(name, district) =>
                update({
                  municipality: name,
                  ...(district === undefined ? {} : districtRegion(district)),
                })
              }
            />
          </div>
          {LINKS.map(([key, testId, label]) => text(key, testId, label, "url"))}
          {text("organizer_name", "sub-organizer", "organizer")}
        </div>
        <button
          type="submit"
          data-testid="sub-submit"
          disabled={status === "sending"}
          className={`${MAIN_BUTTON} max-sm:w-full disabled:opacity-60`}
        >
          {t("submitButton")}
        </button>
        {status === "ok" ? (
          <p data-testid="sub-ok" role="status" className="text-sm font-medium text-link">
            {t("submitOk")}
          </p>
        ) : null}
        {status === "error" ? (
          <p data-testid="sub-error" role="alert" className="text-sm font-medium text-danger-ink">
            {t("submitError")}
          </p>
        ) : null}
      </form>
    </main>
  );
}
