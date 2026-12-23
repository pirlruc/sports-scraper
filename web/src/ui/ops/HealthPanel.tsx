import { useQuery } from "@tanstack/react-query";

import type { Api } from "../../api/client.ts";
import { formatInstant } from "../../format.ts";
import { sourceLabel, t } from "../../i18n/catalog.ts";
import { ErrorPanel, LoadingPanel } from "../States.tsx";
import { PANEL } from "../styles.ts";

const COLUMNS = ["source", "lastSuccess", "pages", "cards", "seen", "created"] as const;

/** Public state: the database, and what each source gave on its last good run. */
export function HealthPanel({ api }: { api: Api }) {
  const health = useQuery({ queryKey: ["health"], queryFn: () => api.health() });
  if (health.isError) {
    return (
      <ErrorPanel
        testId="health-error"
        text={t("errorHealth")}
        onRetry={() => {
          void health.refetch();
        }}
      />
    );
  }
  if (health.data === undefined) {
    return <LoadingPanel testId="health-loading" rows={5} />;
  }
  const { database, events_total: total, last_full_sync: lastSync } = health.data;
  const sources = Object.entries(health.data.sources ?? {});
  return (
    <section data-testid="ops-health" className={`${PANEL} space-y-4 p-5`}>
      <dl className="flex flex-wrap gap-x-8 gap-y-2 text-sm text-soft">
        <div>
          <dt>{t("database")}</dt>
          <dd data-testid="health-db" className="font-semibold text-ink">
            {database === "ok" ? t("online") : database}
          </dd>
        </div>
        <div>
          <dt>{t("eventsTotal")}</dt>
          <dd data-testid="health-total" className="font-semibold text-ink tabular-nums">
            {total}
          </dd>
        </div>
        <div>
          <dt>{t("lastFullSync")}</dt>
          <dd data-testid="health-sync" className="font-semibold text-ink tabular-nums">
            {formatInstant(lastSync)}
          </dd>
        </div>
      </dl>
      <h2 className="text-base font-semibold text-ink">{t("sources")}</h2>
      {sources.length === 0 ? (
        <p className="text-sm text-soft">{t("noSourceYet")}</p>
      ) : (
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={t("sources")}>
          <table className="w-full text-left text-sm whitespace-nowrap text-soft tabular-nums">
            <thead>
              <tr className="border-b border-line text-xs text-ink">
                {COLUMNS.map((name, index) => (
                  <th
                    key={name}
                    scope="col"
                    className={`py-2 pr-4 ${index > 1 ? "text-right" : ""}`}
                  >
                    {t(name)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sources.map(([name, row]) => (
                <tr
                  key={name}
                  data-testid={`source-${name}`}
                  className="border-b border-line last:border-b-0"
                >
                  <th scope="row" className="py-2 pr-4 font-medium text-ink">
                    {sourceLabel(name)}
                  </th>
                  <td className="py-2 pr-4">{formatInstant(row.last_success)}</td>
                  {[row.pages_fetched, row.raw_cards_found, row.events_seen, row.events_new].map(
                    (count, index) => (
                      <td key={COLUMNS[index + 2]} className="py-2 pr-4 text-right">
                        {count ?? "—"}
                      </td>
                    ),
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="text-xs text-soft">{t("countersHelp")}</p>
    </section>
  );
}
