import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { agendaIcs, groupByMonth } from "../../agenda.ts";
import type { Api, EventSummary } from "../../api/client.ts";
import { clearFavorites, readFavorites, removeFavorite } from "../../favorites.ts";
import { formatDate } from "../../format.ts";
import { t } from "../../i18n/catalog.ts";

export function Agenda({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const [revision, setRevision] = useState(0);
  const [confirming, setConfirming] = useState(false);
  const ids = readFavorites(window.localStorage);
  const query = useQuery({
    queryKey: ["agenda", ids.join(","), revision],
    queryFn: () => loadBatch(api, ids),
  });
  const events = query.data ?? [];
  const groups = groupByMonth(events);
  const activeIds = events.length > 0 ? events.map((event) => event.id) : ids;

  return (
    <main data-testid="agenda-page" className="mx-auto max-w-4xl space-y-6 px-4 py-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">{t("agenda")}</h1>
        <p data-testid="agenda-note" className="text-sm text-slate-600">{t("browserOnly")}</p>
      </div>
      {ids.length === 0 ? (
        <p data-testid="agenda-empty" className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-600">
          {t("empty")}
        </p>
      ) : null}
      {groups.map((group) => (
        <section key={group.label} className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 data-testid={`month-${group.items[0]?.start_date.slice(0, 7)}`} className="mb-3 text-base font-semibold capitalize text-slate-900">
            {group.label}
          </h2>
          <ul className="space-y-2">
            {group.items.map((event) => (
              <li key={event.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2 text-sm">
                <div>
                  <Link to={`/events/${event.slug}`} data-testid={`agenda-${event.slug}`} className="font-semibold text-emerald-900 hover:underline">
                    {event.name}
                  </Link>
                  <span className="ml-2 text-slate-600">{formatDate(event.start_date)}</span>
                </div>
                <button
                  type="button"
                  data-testid={`remove-${event.id}`}
                  onClick={() => {
                    removeFavorite(window.localStorage, event.id);
                    setRevision((current) => current + 1);
                  }}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1 text-xs font-medium text-slate-800 hover:bg-slate-100"
                >
                  {t("remove")}
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
      <div className="flex flex-wrap items-center gap-3">
        {ids.length > 0 ? (
          <a data-testid="agenda-ics" href={agendaIcs(baseUrl, activeIds)} className="rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900">
            {t("exportCalendar")}
          </a>
        ) : null}
        {ids.length > 0 && !confirming ? (
          <button
            type="button"
            data-testid="remove-all"
            onClick={() => setConfirming(true)}
            className="rounded-lg border border-rose-300 bg-white px-4 py-2 text-sm font-medium text-rose-800 hover:bg-rose-50"
          >
            {t("removeAll")}
          </button>
        ) : null}
        {confirming ? (
          <>
            <button
              type="button"
              data-testid="confirm-remove"
              onClick={() => {
                clearFavorites(window.localStorage);
                setRevision((current) => current + 1);
                setConfirming(false);
              }}
              className="rounded-lg bg-rose-700 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-800"
            >
              {t("confirm")}
            </button>
            <button
              type="button"
              data-testid="cancel-remove"
              onClick={() => setConfirming(false)}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50"
            >
              {t("cancel")}
            </button>
          </>
        ) : null}
      </div>
    </main>
  );
}

async function loadBatch(api: Api, ids: string[]): Promise<EventSummary[]> {
  if (ids.length === 0) {
    return [];
  }
  const page = await api.events({ ids: ids.join(","), limit: 200 });
  const returned = new Set(page.items.map((item) => item.id));
  for (const id of ids) {
    if (!returned.has(id)) {
      removeFavorite(window.localStorage, id);
    }
  }
  return page.items;
}
