import { useState } from "react";
import type { Api, SubmissionIn } from "../../api/client.ts";
import { EVENT_TYPES } from "../../filters.ts";
import { eventTypeLabel, regionLabel, t } from "../../i18n/catalog.ts";
import { PageTitle } from "../States.tsx";
import { MAIN_BUTTON } from "../styles.ts";

const REGIONS = ["mainland", "madeira", "azores"] as const;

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

export function SubmitPage({ api }: { api: Api }) {
  const [form, setForm] = useState<SubmissionIn>(INITIAL);
  const [status, setStatus] = useState<"idle" | "sending" | "ok" | "error">("idle");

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

  return (
    <main data-testid="submit-page" className="mx-auto max-w-2xl space-y-5 px-4 py-6">
      <PageTitle name={t("submit")} />
      <div>
        <h1 className="text-2xl font-bold text-ink">{t("submitTitle")}</h1>
        <p className="text-sm text-soft">{t("submitIntro")}</p>
      </div>
      <form
        onSubmit={(event) => {
          void onSubmit(event);
        }}
        className="space-y-4 rounded-xl border border-line bg-surface p-5"
      >
        <p className="text-xs text-soft">{t("requiredHelp")}</p>
        <label className="flex flex-col gap-1 text-xs font-medium text-ink">
          {t("raceName")}
          <input required data-testid="sub-name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="min-h-11 rounded-lg border border-edge px-3 text-sm text-ink" />
        </label>
        <div className="grid gap-3 sm:grid-cols-3">
          <label className="flex flex-col gap-1 text-xs font-medium text-ink">
            {t("startDate")}
            <input required type="date" data-testid="sub-date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} className="min-h-11 rounded-lg border border-edge px-3 text-sm text-ink" />
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-ink">
            {t("eventType")}
            <select data-testid="sub-type" value={form.event_type} onChange={(e) => setForm({ ...form, event_type: e.target.value })} className="min-h-11 rounded-lg border border-edge bg-surface px-3 text-sm text-ink">
              {EVENT_TYPES.map((code) => <option key={code} value={code}>{eventTypeLabel(code)}</option>)}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-ink">
            {t("regionLabel")}
            <select data-testid="sub-region" value={form.region} onChange={(e) => setForm({ ...form, region: e.target.value })} className="min-h-11 rounded-lg border border-edge bg-surface px-3 text-sm text-ink">
              {REGIONS.map((code) => <option key={code} value={code}>{regionLabel(code)}</option>)}
            </select>
          </label>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="flex flex-col gap-1 text-xs font-medium text-ink">
            {t("district")}
            <input data-testid="sub-district" value={form.district} onChange={(e) => setForm({ ...form, district: e.target.value })} className="min-h-11 rounded-lg border border-edge px-3 text-sm text-ink" />
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-ink">
            {t("municipality")}
            <input data-testid="sub-municipality" value={form.municipality} onChange={(e) => setForm({ ...form, municipality: e.target.value })} className="min-h-11 rounded-lg border border-edge px-3 text-sm text-ink" />
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-ink">
            {t("officialUrl")}
            <input type="url" data-testid="sub-official" value={form.official_url} onChange={(e) => setForm({ ...form, official_url: e.target.value })} className="min-h-11 rounded-lg border border-edge px-3 text-sm text-ink" />
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-ink">
            {t("registrationUrl")}
            <input type="url" data-testid="sub-registration" value={form.registration_url} onChange={(e) => setForm({ ...form, registration_url: e.target.value })} className="min-h-11 rounded-lg border border-edge px-3 text-sm text-ink" />
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-ink">
            {t("regulamentoUrl")}
            <input type="url" data-testid="sub-regulamento" value={form.regulamento_url} onChange={(e) => setForm({ ...form, regulamento_url: e.target.value })} className="min-h-11 rounded-lg border border-edge px-3 text-sm text-ink" />
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-ink">
            {t("organizer")}
            <input data-testid="sub-organizer" value={form.organizer_name} onChange={(e) => setForm({ ...form, organizer_name: e.target.value })} className="min-h-11 rounded-lg border border-edge px-3 text-sm text-ink" />
          </label>
        </div>
        <button type="submit" data-testid="sub-submit" disabled={status === "sending"} className={`${MAIN_BUTTON} max-sm:w-full disabled:opacity-60`}>
          {t("submitButton")}
        </button>
        {status === "ok" ? <p data-testid="sub-ok" role="status" className="text-sm font-medium text-link">{t("submitOk")}</p> : null}
        {status === "error" ? <p data-testid="sub-error" role="alert" className="text-sm font-medium text-danger-ink">{t("submitError")}</p> : null}
      </form>
    </main>
  );
}
