import { NavLink, useParams } from "react-router";

import { isRefused } from "../../api/client.ts";
import type { Api } from "../../api/client.ts";
import { t } from "../../i18n/catalog.ts";
import { NotFound } from "../NotFound.tsx";
import { OperatorAccess } from "../OperatorAccess.tsx";
import { ErrorPanel, LoadingPanel, PageTitle } from "../States.tsx";
import { PANEL, SCROLL_ROW } from "../styles.ts";
import { useOperator } from "../useOperator.ts";
import { CrawlTab } from "./CrawlTab.tsx";
import { DecisionsTab } from "./DecisionsTab.tsx";
import { HealthPanel } from "./HealthPanel.tsx";
import { ModelsTab } from "./ModelsTab.tsx";
import { useJobs, useWaiting, type OperatorProps } from "./queries.ts";
import { SummaryTab } from "./SummaryTab.tsx";

const TABS = [
  { path: "", label: "tabSummary", Tab: SummaryTab },
  { path: "rever", label: "tabDecisions", Tab: DecisionsTab },
  { path: "recolha", label: "tabCrawl", Tab: CrawlTab },
  { path: "modelos", label: "tabModels", Tab: ModelsTab },
] as const;

/** The operator pages. Without a key: the public state of the sources, and where to enter it. */
export function OpsPage({ api }: { api: Api }) {
  const { tab = "" } = useParams();
  const operator = useOperator();
  const jobs = useJobs({ api, operator });
  const refused = isRefused(jobs.error);
  const open = operator.key !== "" && !refused;
  const chosen = TABS.find(({ path }) => path === tab);
  if (!chosen) {
    return <NotFound />;
  }

  return (
    <main data-testid="ops-page" className="mx-auto max-w-5xl space-y-6 px-4 py-6">
      <PageTitle name={t(open ? chosen.label : "ops")} />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-ink">{t(open ? "consoleTitle" : "opsTitle")}</h1>
        {open ? <OperatorAccess operator={operator} refused={refused} testId="ops-denied" /> : null}
      </div>
      {open ? (
        <Console api={api} operator={operator} tab={chosen.path} />
      ) : (
        <>
          <section className={`${PANEL} space-y-3 p-5`}>
            <OperatorAccess operator={operator} refused={refused} testId="ops-denied" />
          </section>
          <HealthPanel api={api} />
        </>
      )}
    </main>
  );
}

/** What an accepted key opens. The list of jobs is the first call, so it tells if the key is good. */
function Console({ api, operator, tab }: OperatorProps & { tab: string }) {
  const jobs = useJobs({ api, operator });
  const { Tab } = TABS.find(({ path }) => path === tab) ?? TABS[0];
  if (jobs.isError) {
    return (
      <ErrorPanel
        testId="ops-error"
        text={t("errorOps")}
        onRetry={() => {
          void jobs.refetch();
        }}
      />
    );
  }
  if (!jobs.data) {
    return <LoadingPanel testId="ops-loading" />;
  }
  return (
    <>
      <Tabs api={api} operator={operator} />
      <Tab api={api} operator={operator} />
    </>
  );
}

function Tabs(props: OperatorProps) {
  const { total } = useWaiting(props);
  return (
    <nav aria-label={t("consoleTitle")} className={`${SCROLL_ROW} border-b border-line pb-2`}>
      {TABS.map(({ path, label }) => (
        <NavLink
          key={label}
          to={path ? `/ops/${path}` : "/ops"}
          end
          data-testid={`ops-tab-${path || "resumo"}`}
          className="inline-flex min-h-11 shrink-0 items-center gap-2 rounded-lg px-3 text-sm max-sm:px-2.5 font-medium text-soft hover:bg-strong hover:text-ink aria-[current=page]:bg-accent aria-[current=page]:text-on-accent"
        >
          {t(label)}
          {path === "rever" && total > 0 ? (
            <span
              data-testid="ops-waiting"
              className="rounded-full bg-accent-soft px-2 text-xs font-semibold text-link tabular-nums"
            >
              {total}
            </span>
          ) : null}
        </NavLink>
      ))}
    </nav>
  );
}
