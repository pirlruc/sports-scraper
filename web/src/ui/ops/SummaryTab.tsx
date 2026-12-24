import { Link } from "react-router";

import { t, type MessageKey } from "../../i18n/catalog.ts";
import { PANEL } from "../styles.ts";
import { HealthPanel } from "./HealthPanel.tsx";
import { useJobs, useRuns, useWaiting, type OperatorProps } from "./queries.ts";
import { JobList, RunList } from "./RunList.tsx";

const MOST_FAILURES = 5;

/** What needs attention first, then the state of the sources. */
export function SummaryTab({ api, operator }: OperatorProps) {
  return (
    <>
      <Waiting api={api} operator={operator} />
      <Failures api={api} operator={operator} />
      <HealthPanel api={api} />
    </>
  );
}

function Waiting(props: OperatorProps) {
  const waiting = useWaiting(props);
  const kinds: readonly [MessageKey, number][] = [
    ["submissions", waiting.submissions],
    ["duplicates", waiting.pairs],
    ["review", waiting.review],
  ];
  return (
    <section data-testid="ops-summary-waiting" className={`${PANEL} space-y-3 p-5`}>
      <h2 className="text-base font-semibold text-ink">{t("waiting")}</h2>
      {waiting.total === 0 ? <p className="text-sm text-soft">{t("waitingNone")}</p> : null}
      <ul className="grid gap-3 sm:grid-cols-3">
        {kinds
          .filter(([, count]) => count > 0)
          .map(([label, count]) => (
            <li key={label}>
              <Link
                to="/ops/rever"
                className="flex min-h-11 items-baseline gap-2 rounded-lg border border-edge px-4 py-3 text-sm text-soft hover:bg-muted"
              >
                <span className="text-2xl font-bold text-ink tabular-nums">{count}</span>
                {t(label)}
              </Link>
            </li>
          ))}
      </ul>
    </section>
  );
}

function Failures(props: OperatorProps) {
  const jobs = (useJobs(props).data ?? []).filter((job) => job.error !== "");
  const runs = (useRuns(props).data ?? []).filter((run) => run.status === "failed");
  return (
    <section data-testid="ops-summary-failures" className={`${PANEL} space-y-2 p-5`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold text-ink">{t("failures")}</h2>
        <Link to="/ops/recolha" className="text-sm font-medium text-link hover:underline">
          {t("seeCrawl")}
        </Link>
      </div>
      {jobs.length + runs.length === 0 ? (
        <p className="text-sm text-soft">{t("failuresNone")}</p>
      ) : null}
      {jobs.length > 0 ? <JobList jobs={jobs.slice(0, MOST_FAILURES)} /> : null}
      {runs.length > 0 ? <RunList runs={runs.slice(0, MOST_FAILURES)} /> : null}
    </section>
  );
}
