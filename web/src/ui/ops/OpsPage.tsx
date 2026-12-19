import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { Api } from "../../api/client.ts";
import { jobKindLabel, jobStatusLabel, runStatusLabel, sourceLabel, submissionStatusLabel, t } from "../../i18n/catalog.ts";
import { formatDate, formatInstant } from "../../format.ts";
import { getOperatorKey, setOperatorKey } from "../../session.ts";

function databaseLabel(state: string | undefined): string {
  if (state === undefined) {
    return "…";
  }
  return state === "ok" ? t("online") : state;
}

export function OpsPage({ api }: { api: Api }) {
  const [draftKey, setDraftKey] = useState(() => getOperatorKey());
  const [activeKey, setActiveKey] = useState(() => getOperatorKey());
  const [sourceId, setSourceId] = useState("");
  const [notice, setNotice] = useState("");

  const health = useQuery({ queryKey: ["health"], queryFn: () => api.health() });
  const jobs = useQuery({ queryKey: ["admin-jobs", activeKey], queryFn: () => api.adminJobs(activeKey), enabled: Boolean(activeKey) });
  const runs = useQuery({ queryKey: ["admin-runs", activeKey], queryFn: () => api.adminRuns(activeKey), enabled: Boolean(activeKey) });
  const subs = useQuery({ queryKey: ["admin-subs", activeKey], queryFn: () => api.adminSubmissions(activeKey), enabled: Boolean(activeKey) });

  async function onSync() {
    const id = await api.triggerSync(activeKey, sourceId.trim());
    setNotice(`${t("syncQueued")}: ${id}`);
    await jobs.refetch();
  }

  async function onModerate(id: string, approve: boolean) {
    if (approve) {
      await api.approveSubmission(activeKey, id);
    } else {
      await api.rejectSubmission(activeKey, id);
    }
    await subs.refetch();
  }

  const sources = Object.entries(health.data?.sources ?? {});

  return (
    <main data-testid="ops-page" className="mx-auto max-w-5xl space-y-6 px-4 py-6">
      <h1 className="text-2xl font-bold text-slate-900">{t("opsTitle")}</h1>

      <section data-testid="ops-health" className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap gap-6 text-sm">
          <p>{t("database")}: <strong data-testid="health-db">{databaseLabel(health.data?.database)}</strong></p>
          <p>{t("eventsTotal")}: <strong data-testid="health-total">{health.data?.events_total ?? 0}</strong></p>
        </div>
        <h2 className="text-sm font-semibold text-slate-900">{t("sources")}</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-slate-700">
            <thead>
              <tr className="border-b border-slate-200 text-slate-900">
                <th className="py-2 pr-3">{t("source")}</th>
                <th className="py-2 pr-3">{t("lastSuccess")}</th>
                <th className="py-2 pr-3">{t("seen")}</th>
                <th className="py-2">{t("created")}</th>
              </tr>
            </thead>
            <tbody>
              {sources.map(([name, row]) => (
                <tr key={name} data-testid={`source-${name}`} className="border-b border-slate-100">
                  <td className="py-2 pr-3 font-medium text-slate-900">{sourceLabel(name)}</td>
                  <td className="py-2 pr-3">{formatInstant(row.last_success)}</td>
                  <td className="py-2 pr-3">{row.events_seen}</td>
                  <td className="py-2">{row.events_new}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            setOperatorKey(draftKey);
            setActiveKey(draftKey.trim());
          }}
          className="flex flex-wrap items-end gap-3"
        >
          <label className="flex min-w-64 flex-1 flex-col gap-1 text-xs font-medium text-slate-800">
            {t("operatorKey")}
            <input
              type="password"
              data-testid="ops-key-input"
              value={draftKey}
              onChange={(event) => setDraftKey(event.target.value)}
              className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm text-slate-900"
            />
          </label>
          <button type="submit" data-testid="ops-unlock" className="min-h-11 rounded-lg bg-emerald-800 px-4 text-sm font-semibold text-white hover:bg-emerald-900">
            {t("unlock")}
          </button>
        </form>

        {activeKey ? (
          <div className="space-y-5 pt-3">
            <div className="flex flex-wrap items-end gap-3">
              <label className="flex flex-col gap-1 text-xs font-medium text-slate-800">
                {t("source")}
                <input
                  data-testid="ops-source-input"
                  value={sourceId}
                  onChange={(event) => setSourceId(event.target.value)}
                  className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm text-slate-900"
                />
              </label>
              <button
                type="button"
                data-testid="ops-trigger-sync"
                onClick={() => {
                  void onSync();
                }}
                className="min-h-11 rounded-lg bg-emerald-800 px-4 text-sm font-semibold text-white hover:bg-emerald-900"
              >
                {t("triggerSync")}
              </button>
              {notice ? <p data-testid="ops-notice" className="text-xs font-medium text-emerald-900">{notice}</p> : null}
            </div>

            <div>
              <h2 className="mb-2 text-sm font-semibold text-slate-900">{t("jobs")}</h2>
              <ul data-testid="ops-jobs" className="space-y-1 text-xs text-slate-700">
                {(jobs.data ?? []).map((job) => (
                  <li key={job.id} className="rounded-lg bg-slate-50 px-3 py-2">
                    {[jobKindLabel(job.kind), sourceLabel(job.source_id), jobStatusLabel(job.status), formatInstant(job.created_at), job.error].filter(Boolean).join(" · ")}
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <h2 className="mb-2 text-sm font-semibold text-slate-900">{t("runs")}</h2>
              <ul data-testid="ops-runs" className="space-y-1 text-xs text-slate-700">
                {(runs.data ?? []).map((run) => (
                  <li key={run.id} className="rounded-lg bg-slate-50 px-3 py-2">
                    {sourceLabel(run.source_id)} · {runStatusLabel(run.status)} · {formatInstant(run.started_at)} ({run.events_seen}/{run.events_new}) {run.error_summary}
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <h2 className="mb-2 text-sm font-semibold text-slate-900">{t("submissions")}</h2>
              <ul data-testid="ops-submissions" className="space-y-2 text-xs text-slate-700">
                {(subs.data ?? []).map((sub) => (
                  <li key={sub.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2">
                    <span>{sub.name} ({formatDate(sub.start_date)}) · {submissionStatusLabel(sub.status)}</span>
                    {sub.status === "pending" ? (
                      <div className="flex gap-2">
                        <button type="button" data-testid={`approve-${sub.id}`} onClick={() => { void onModerate(sub.id, true); }} className="rounded bg-emerald-800 px-2.5 py-1 font-semibold text-white">{t("approve")}</button>
                        <button type="button" data-testid={`reject-${sub.id}`} onClick={() => { void onModerate(sub.id, false); }} className="rounded border border-rose-300 bg-white px-2.5 py-1 font-semibold text-rose-800">{t("reject")}</button>
                      </div>
                    ) : null}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        ) : null}
      </section>
    </main>
  );
}
