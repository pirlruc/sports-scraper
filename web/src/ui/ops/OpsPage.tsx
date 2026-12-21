import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { Api } from "../../api/client.ts";
import { SOURCE_CODES, sourceLabel, submissionStatusLabel, t } from "../../i18n/catalog.ts";
import { formatDate } from "../../format.ts";
import { PageTitle } from "../States.tsx";
import { FIELD, MAIN_BUTTON, PANEL, QUIET_BUTTON } from "../styles.ts";
import { getOperatorKey, setOperatorKey } from "../../session.ts";
import { DuplicatesPanel } from "./DuplicatesPanel.tsx";
import { HealthPanel } from "./HealthPanel.tsx";
import { DiscoveryRunList, JobList, RunList } from "./RunList.tsx";

export function OpsPage({ api }: { api: Api }) {
  const [draftKey, setDraftKey] = useState(() => getOperatorKey());
  const [activeKey, setActiveKey] = useState(() => getOperatorKey());
  const [sourceId, setSourceId] = useState("");
  const [notice, setNotice] = useState("");
  const [moderated, setModerated] = useState("");

  const jobs = useQuery({ queryKey: ["admin-jobs", activeKey], queryFn: () => api.adminJobs(activeKey), enabled: Boolean(activeKey) });
  const runs = useQuery({ queryKey: ["admin-runs", activeKey], queryFn: () => api.adminRuns(activeKey), enabled: Boolean(activeKey) });
  const discoveries = useQuery({ queryKey: ["discovery-runs", activeKey], queryFn: () => api.discoveryRuns(activeKey), enabled: Boolean(activeKey) });
  const subs = useQuery({ queryKey: ["admin-subs", activeKey], queryFn: () => api.adminSubmissions(activeKey), enabled: Boolean(activeKey) });

  async function onSync() {
    try {
      setNotice(`${t("syncQueued")}: ${await api.triggerSync(activeKey, sourceId)}`);
    } catch {
      setNotice(t("syncFailed"));
    }
    await jobs.refetch();
  }

  async function onModerate(id: string, approve: boolean) {
    try {
      await (approve ? api.approveSubmission : api.rejectSubmission)(activeKey, id);
      setModerated("");
    } catch {
      setModerated(t("moderateFailed"));
    }
    await subs.refetch();
  }

  return (
    <main data-testid="ops-page" className="mx-auto max-w-5xl space-y-6 px-4 py-6">
      <PageTitle name={t("ops")} />
      <h1 className="text-2xl font-bold text-ink">{t("opsTitle")}</h1>

      <HealthPanel api={api} />

      <section className={`${PANEL} space-y-3 p-5`}>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            setOperatorKey(draftKey);
            setActiveKey(draftKey.trim());
          }}
          className="flex flex-wrap items-end gap-3"
        >
          <label className="flex min-w-64 flex-1 flex-col gap-1 text-xs font-medium text-ink">
            {t("operatorKey")}
            <input
              type="password"
              data-testid="ops-key-input"
              value={draftKey}
              onChange={(event) => setDraftKey(event.target.value)}
              className={FIELD}
            />
          </label>
          <button type="submit" data-testid="ops-unlock" className={MAIN_BUTTON}>
            {t("unlock")}
          </button>
        </form>

        {jobs.isError ? <p data-testid="ops-denied" role="alert" className="text-sm text-danger-ink">{t("keyRefused")}</p> : null}
        {jobs.data ? (
          <div className="space-y-5 pt-3">
            <div className="flex flex-wrap items-end gap-3">
              <label className="flex flex-col gap-1 text-xs font-medium text-ink">
                {t("source")}
                <select data-testid="ops-source-input" value={sourceId} onChange={(event) => setSourceId(event.target.value)} className={FIELD}>
                  <option value="">{t("allSources")}</option>
                  {SOURCE_CODES.map((code) => <option key={code} value={code}>{sourceLabel(code)}</option>)}
                </select>
              </label>
              <button
                type="button"
                data-testid="ops-trigger-sync"
                onClick={() => {
                  void onSync();
                }}
                className={MAIN_BUTTON}
              >
                {t("triggerSync")}
              </button>
              {notice ? <p data-testid="ops-notice" role="status" className="text-xs font-medium text-link">{notice}</p> : null}
            </div>

            <div>
              <h2 className="mb-1 text-base font-semibold text-ink">{t("jobs")}</h2>
              <JobList jobs={jobs.data ?? []} />
            </div>

            <div>
              <h2 className="mb-1 text-base font-semibold text-ink">{t("runs")}</h2>
              <RunList runs={runs.data ?? []} />
            </div>

            {discoveries.data && discoveries.data.length > 0 ? (
              <div>
                <h2 className="mb-1 text-base font-semibold text-ink">{t("discoveryRuns")}</h2>
                <DiscoveryRunList runs={discoveries.data} />
              </div>
            ) : null}

            <DuplicatesPanel api={api} apiKey={activeKey} />

            <div>
              <h2 className="mb-1 text-base font-semibold text-ink">{t("submissions")}</h2>
              {moderated ? <p data-testid="ops-moderated" role="alert" className="mb-2 text-sm text-danger-ink">{moderated}</p> : null}
              <ul data-testid="ops-submissions" className="space-y-2 text-sm text-soft">
                {(subs.data ?? []).map((sub) => (
                  <li key={sub.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-muted px-3 py-2">
                    <span>{sub.name} ({formatDate(sub.start_date)}) · {submissionStatusLabel(sub.status)}</span>
                    {sub.status === "pending" ? (
                      <div className="flex gap-2">
                        <button type="button" data-testid={`approve-${sub.id}`} onClick={() => { void onModerate(sub.id, true); }} className={MAIN_BUTTON}>{t("approve")}</button>
                        <button type="button" data-testid={`reject-${sub.id}`} onClick={() => { void onModerate(sub.id, false); }} className={QUIET_BUTTON}>{t("reject")}</button>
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
