import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router";

import type { Api } from "../../api/client.ts";
import { fromSearchParams, icsHref } from "../../filters.ts";
import { t } from "../../i18n/catalog.ts";
import { partitionEnrollments } from "../../windows.ts";

export function CalendarPage({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const [params] = useSearchParams();
  const filters = fromSearchParams(params);
  const query = useQuery({ queryKey: ["enrollments"], queryFn: () => api.enrollments() });
  const groups = partitionEnrollments(query.data ?? []);
  return (
    <main data-testid="calendar-page" className="mx-auto max-w-4xl space-y-6 px-4 py-6">
      <section className="rounded-xl border border-line bg-surface p-5">
        <h2 className="mb-3 text-lg font-semibold text-ink">{t("openingSoon")}</h2>
        <ul data-testid="opening-soon" className="space-y-2 text-sm text-soft">
          {groups.opening.map((row) => (
            <li key={row.id} className="rounded-lg bg-muted px-3 py-2">
              {row.name}
            </li>
          ))}
        </ul>
      </section>
      <section className="rounded-xl border border-line bg-surface p-5">
        <h2 className="mb-3 text-lg font-semibold text-ink">{t("closingWeek")}</h2>
        <ul data-testid="closing-week" className="space-y-2 text-sm text-soft">
          {groups.closing.map((row) => (
            <li key={row.id} className="rounded-lg bg-amber-soft px-3 py-2 text-amber-ink">
              {row.name}
            </li>
          ))}
        </ul>
      </section>
      <a
        data-testid="calendar-ics"
        href={icsHref(baseUrl, filters)}
        className="inline-block rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-on-accent hover:bg-accent-hover"
      >
        {t("subscribe")}
      </a>
    </main>
  );
}
