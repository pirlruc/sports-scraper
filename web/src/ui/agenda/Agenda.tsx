import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { agendaIcs, groupByMonth } from "../../agenda.ts";
import { type Api, type EventSummary, NotFoundError } from "../../api/client.ts";
import { addFavorite, clearFavorites, readFavorites, removeFavorite } from "../../favorites.ts";
import { formatRaceDay } from "../../format.ts";
import { t } from "../../i18n/catalog.ts";
import { browserStorage } from "../../storage.ts";
import { EmptyPanel, ErrorPanel, LoadingPanel, PageTitle } from "../States.tsx";
import { MAIN_BUTTON, PANEL, QUIET_BUTTON } from "../styles.ts";

export function Agenda({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const [revision, setRevision] = useState(0);
  const [confirming, setConfirming] = useState(false);
  const ids = readFavorites(browserStorage());
  const query = useQuery({
    queryKey: ["agenda", ids.join(","), revision],
    queryFn: () => loadBatch(api, ids),
  });
  const events = query.data ?? [];
  const groups = groupByMonth(events);
  const activeIds = events.length > 0 ? events.map((event) => event.id) : ids;

  return (
    <main data-testid="agenda-page" className="mx-auto max-w-4xl space-y-6 px-4 py-6">
      <PageTitle name={t("agenda")} />
      <div>
        <h1 className="text-2xl font-bold text-ink">{t("agenda")}</h1>
        <p data-testid="agenda-note" className="text-sm text-soft">{t("browserOnly")}</p>
      </div>
      {ids.length === 0 ? (
        <EmptyPanel testId="agenda-empty">
          <p>{t("agendaEmpty")}</p>
          <Link to="/" className={QUIET_BUTTON}>{t("backToRaces")}</Link>
        </EmptyPanel>
      ) : null}
      {query.isLoading && ids.length > 0 ? <LoadingPanel testId="agenda-loading" rows={1} /> : null}
      {query.isError ? (
        <ErrorPanel
          testId="agenda-error"
          text={t("errorLoad")}
          onRetry={() => {
            void query.refetch();
          }}
        />
      ) : null}
      {groups.map((group) => (
        <section key={group.label} className={`${PANEL} p-5`}>
          <h2 data-testid={`month-${group.items[0]?.start_date.slice(0, 7)}`} className="mb-3 text-base font-semibold capitalize text-ink">
            {group.label}
          </h2>
          <ul className="space-y-2">
            {group.items.map((event) => (
              <li key={event.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-muted px-3 py-2 text-sm">
                <div>
                  <Link to={`/events/${event.slug}`} data-testid={`agenda-${event.slug}`} className="font-semibold text-link hover:underline">
                    {event.name}
                  </Link>
                  <span className="ml-2 text-soft">{formatRaceDay(event.start_date)}</span>
                </div>
                <button
                  type="button"
                  data-testid={`remove-${event.id}`}
                  onClick={() => {
                    removeFavorite(browserStorage(), event.id);
                    setRevision((current) => current + 1);
                  }}
                  aria-label={`${t("remove")}: ${event.name}`}
                  className={QUIET_BUTTON}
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
          <a data-testid="agenda-ics" href={agendaIcs(baseUrl, activeIds)} className={MAIN_BUTTON}>
            {t("exportCalendar")}
          </a>
        ) : null}
        {ids.length > 0 && !confirming ? (
          <button
            type="button"
            data-testid="remove-all"
            onClick={() => setConfirming(true)}
            className={`${QUIET_BUTTON} text-danger-ink`}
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
                clearFavorites(browserStorage());
                setRevision((current) => current + 1);
                setConfirming(false);
              }}
              className="min-h-11 rounded-lg bg-danger px-4 text-sm font-semibold text-on-danger hover:opacity-90"
            >
              {t("confirm")}
            </button>
            <button
              type="button"
              data-testid="cancel-remove"
              onClick={() => setConfirming(false)}
              className={QUIET_BUTTON}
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
  await Promise.all(ids.filter((id) => !returned.has(id)).map((id) => followFavorite(api, id)));
  return page.items;
}

/** A merged race answers with the id of the one that was kept. Only a missing race is dropped. */
async function followFavorite(api: Api, id: string): Promise<void> {
  try {
    const kept = await api.event(id);
    if (kept.id !== id) {
      addFavorite(browserStorage(), kept.id);
      removeFavorite(browserStorage(), id);
    }
  } catch (error) {
    if (error instanceof NotFoundError) {
      removeFavorite(browserStorage(), id);
    }
  }
}
