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
      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="mb-3 text-lg font-semibold text-slate-900">{t("openingSoon")}</h2>
        <ul data-testid="opening-soon" className="space-y-2 text-sm text-slate-700">
          {groups.opening.map((row) => (
            <li key={row.id} className="rounded-lg bg-slate-50 px-3 py-2">
              {row.name}
            </li>
          ))}
        </ul>
      </section>
      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="mb-3 text-lg font-semibold text-slate-900">{t("closingWeek")}</h2>
        <ul data-testid="closing-week" className="space-y-2 text-sm text-slate-700">
          {groups.closing.map((row) => (
            <li key={row.id} className="rounded-lg bg-amber-50 px-3 py-2 text-amber-950">
              {row.name}
            </li>
          ))}
        </ul>
      </section>
      <a
        data-testid="calendar-ics"
        href={icsHref(baseUrl, filters)}
        className="inline-block rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900"
      >
        {t("subscribe")}
      </a>
    </main>
  );
}
