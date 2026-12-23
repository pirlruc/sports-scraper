import { useQuery } from "@tanstack/react-query";
import { isRefused, type Api } from "../../api/client.ts";
import { t } from "../../i18n/catalog.ts";
import { operatorKey, type OperatorSession } from "../../session.ts";
import { OperatorAccess } from "../OperatorAccess.tsx";
import { ErrorPanel, PageTitle } from "../States.tsx";
import { PANEL } from "../styles.ts";
import { useOperator } from "../useOperator.ts";
import { DuplicatesPanel } from "./DuplicatesPanel.tsx";
import { HealthPanel } from "./HealthPanel.tsx";
import { ReviewPanel } from "./ReviewPanel.tsx";
import { DiscoveryRunList, JobList, RunList } from "./RunList.tsx";
import { SubmissionList } from "./SubmissionList.tsx";
import { SyncControls } from "./SyncControls.tsx";

export function OpsPage({ api }: { api: Api }) {
  const operator = useOperator();
  const jobs = useQuery({
    queryKey: operatorKey(operator.session, "jobs"),
    queryFn: () => api.adminJobs(operator.key),
    enabled: operator.key !== "",
  });
  const failed = jobs.isError && !isRefused(jobs.error);

  return (
    <main data-testid="ops-page" className="mx-auto max-w-5xl space-y-6 px-4 py-6">
      <PageTitle name={t("ops")} />
      <h1 className="text-2xl font-bold text-ink">{t("opsTitle")}</h1>

      <HealthPanel api={api} />

      <section className={`${PANEL} space-y-3 p-5`}>
        <OperatorAccess operator={operator} refused={isRefused(jobs.error)} testId="ops-denied" />
        {failed ? (
          <ErrorPanel
            testId="ops-error"
            text={t("errorOps")}
            onRetry={() => {
              void jobs.refetch();
            }}
          />
        ) : null}
        {jobs.data ? (
          <OpsConsole
            api={api}
            operator={operator}
            jobs={jobs.data}
            onSynced={() => {
              void jobs.refetch();
            }}
          />
        ) : null}
      </section>
    </main>
  );
}

interface ConsoleProps {
  api: Api;
  operator: OperatorSession;
  jobs: Awaited<ReturnType<Api["adminJobs"]>>;
  onSynced: () => void;
}

/** What an accepted key opens. */
function OpsConsole({ api, operator, jobs, onSynced }: ConsoleProps) {
  const enabled = operator.key !== "";
  const runs = useQuery({
    queryKey: operatorKey(operator.session, "runs"),
    queryFn: () => api.adminRuns(operator.key),
    enabled,
  });
  const discoveries = useQuery({
    queryKey: operatorKey(operator.session, "discovery-runs"),
    queryFn: () => api.discoveryRuns(operator.key),
    enabled,
  });
  const health = useQuery({ queryKey: ["health"], queryFn: () => api.health() });
  const runList = runs.data ?? [];
  const found = discoveries.data ?? [];

  return (
    <div className="space-y-5 pt-3">
      <SyncControls
        api={api}
        apiKey={operator.key}
        runs={runList}
        jobs={jobs}
        health={health.data}
        onSynced={onSynced}
      />

      <div>
        <h2 className="mb-1 text-base font-semibold text-ink">{t("jobs")}</h2>
        <JobList jobs={jobs} />
      </div>

      <div>
        <h2 className="mb-1 text-base font-semibold text-ink">{t("runs")}</h2>
        <RunList runs={runList} />
      </div>

      {found.length > 0 ? (
        <div>
          <h2 className="mb-1 text-base font-semibold text-ink">{t("discoveryRuns")}</h2>
          <DiscoveryRunList runs={found} />
        </div>
      ) : null}

      <ReviewPanel api={api} operator={operator} />

      <DuplicatesPanel api={api} operator={operator} />

      <SubmissionList api={api} operator={operator} />
    </div>
  );
}
