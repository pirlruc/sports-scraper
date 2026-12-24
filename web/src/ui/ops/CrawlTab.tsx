import { useQuery } from "@tanstack/react-query";

import { t } from "../../i18n/catalog.ts";
import { PANEL } from "../styles.ts";
import { useDiscoveries, useJobs, useRuns, type OperatorProps } from "./queries.ts";
import { DiscoveryRunList, JobList, RunList } from "./RunList.tsx";
import { SyncControls } from "./SyncControls.tsx";

/** Start a crawl, and see what the last ones did. */
export function CrawlTab({ api, operator }: OperatorProps) {
  const jobs = useJobs({ api, operator });
  const runs = useRuns({ api, operator }).data ?? [];
  const discoveries = useDiscoveries({ api, operator }).data ?? [];
  const health = useQuery({ queryKey: ["health"], queryFn: () => api.health() });
  const jobList = jobs.data ?? [];
  return (
    <>
      <section className={`${PANEL} p-5`}>
        <SyncControls
          api={api}
          apiKey={operator.key}
          runs={runs}
          jobs={jobList}
          health={health.data}
          onSynced={() => {
            void jobs.refetch();
          }}
        />
      </section>
      <section className={`${PANEL} p-5`}>
        <h2 className="mb-1 text-base font-semibold text-ink">{t("jobs")}</h2>
        <JobList jobs={jobList} />
      </section>
      <section className={`${PANEL} p-5`}>
        <h2 className="mb-1 text-base font-semibold text-ink">{t("runs")}</h2>
        <RunList runs={runs} />
      </section>
      {discoveries.length > 0 ? (
        <section className={`${PANEL} p-5`}>
          <h2 className="mb-1 text-base font-semibold text-ink">{t("discoveryRuns")}</h2>
          <DiscoveryRunList runs={discoveries} />
        </section>
      ) : null}
    </>
  );
}
