import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { agendaIcs, groupByMonth } from "../../agenda.ts";
import type { Api, EventDetail } from "../../api/client.ts";
import { clearFavorites, readFavorites, removeFavorite } from "../../favorites.ts";
import { formatDate } from "../../format.ts";
import { t } from "../../i18n/catalog.ts";

export function Agenda({ api, baseUrl }: { api: Api; baseUrl: string }) {
  const [revision, setRevision] = useState(0);
  const [confirming, setConfirming] = useState(false);
  const ids = storedIds();
  const query = useQuery({
    queryKey: ["agenda", ids.join(","), revision],
    queryFn: () => loadEvents(api, ids),
  });
  const events = query.data ?? [];
  const groups = groupByMonth(events);
  return (
    <main data-testid="agenda-page">
      <h1>{t("agenda")}</h1>
      <p data-testid="agenda-note">{t("browserOnly")}</p>
      {ids.length === 0 ? <p data-testid="agenda-empty">{t("empty")}</p> : null}
      {groups.map((group) => (
        <section key={group.label}>
          <h2 data-testid={`month-${group.items[0]?.start_date.slice(0, 7)}`}>{group.label}</h2>
          <ul>
            {group.items.map((event) => (
              <li key={event.id}>
                <Link to={`/events/${event.slug}`} data-testid={`agenda-${event.slug}`}>{event.name}</Link>
                <span>{formatDate(event.start_date)}</span>
                <button type="button" data-testid={`remove-${event.id}`} onClick={() => drop(event.id, () => setRevision((current) => current + 1))}>{t("remove")}</button>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {ids.length > 0 ? <a data-testid="agenda-ics" href={agendaIcs(baseUrl, ids)}>{t("exportCalendar")}</a> : null}
      {ids.length > 0 && !confirming ? (
        <button type="button" data-testid="remove-all" onClick={() => setConfirming(true)}>{t("removeAll")}</button>
      ) : null}
      {confirming ? (
        <>
          <button type="button" data-testid="confirm-remove" onClick={() => { wipe(() => setRevision((current) => current + 1)); setConfirming(false); }}>{t("confirm")}</button>
          <button type="button" data-testid="cancel-remove" onClick={() => setConfirming(false)}>{t("cancel")}</button>
        </>
      ) : null}
    </main>
  );
}

async function loadEvents(api: Api, ids: string[]): Promise<EventDetail[]> {
  const found = await Promise.all(ids.map(async (id) => {
    try {
      return await api.event(id);
    } catch {
      return null;
    }
  }));
  return found.filter((row): row is EventDetail => row !== null);
}

function storedIds(): string[] {
  return readFavorites(window.localStorage);
}

function drop(id: string, refresh: () => void): void {
  removeFavorite(window.localStorage, id);
  refresh();
}

function wipe(refresh: () => void): void {
  clearFavorites(window.localStorage);
  refresh();
}
