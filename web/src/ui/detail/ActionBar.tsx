import { Bookmark, BookmarkCheck, CalendarPlus, ExternalLink } from "lucide-react";
import { useState } from "react";

import type { EventDetail } from "../../api/client.ts";
import { addFavorite, readFavorites, removeFavorite } from "../../favorites.ts";
import { t } from "../../i18n/catalog.ts";
import { safeHref } from "../../urls.ts";
import { ShareButton } from "../ShareButton.tsx";
import { MAIN_BUTTON, QUIET_BUTTON } from "../styles.ts";

const LINKS = [
  ["official_url", "official", "official"],
  ["regulamento_url", "regulamento", "regulation"],
  ["guia_do_atleta_url", "guia-atleta", "guide"],
  ["news_url", "news-link", "news"],
  ["results_url", "results-link", "results"],
] as const;

function calendarHref(baseUrl: string, event: EventDetail): string {
  const path = event.ics_url || `/api/v1/events/${event.slug}.ics`;
  return path.startsWith("http") ? path : `${baseUrl}${path}`;
}

/** Links of the race and the two things a visitor keeps: the agenda entry and the address. */
export function ActionBar({ event, baseUrl }: { event: EventDetail; baseUrl: string }) {
  const [saved, setSaved] = useState(() => readFavorites(window.localStorage).includes(event.id));
  const register = safeHref(event.registration_url);
  const Mark = saved ? BookmarkCheck : Bookmark;

  function onToggle() {
    (saved ? removeFavorite : addFavorite)(window.localStorage, event.id);
    setSaved(!saved);
  }

  return (
    <div data-testid="detail-actions" className="flex flex-wrap gap-2 pt-2">
      {register ? (
        <a data-testid="register-detail" href={register} target="_blank" rel="noopener noreferrer" className={MAIN_BUTTON}>
          {t("register")}
          <ExternalLink aria-hidden="true" className="size-4" />
        </a>
      ) : null}
      <button type="button" data-testid="favourite" aria-pressed={saved} onClick={onToggle} className={`${QUIET_BUTTON} aria-pressed:border-accent aria-pressed:text-link`}>
        <Mark aria-hidden="true" className="size-4" />
        {t("favourite")}
      </button>
      <a data-testid="event-ics" href={calendarHref(baseUrl, event)} className={QUIET_BUTTON}>
        <CalendarPlus aria-hidden="true" className="size-4" />
        {t("addCalendar")}
      </a>
      <ShareButton testId="share-event" />
      {LINKS.map(([field, testId, label]) => {
        const href = safeHref(event[field]);
        return href ? (
          <a key={field} data-testid={testId} href={href} target="_blank" rel="noopener noreferrer" className={QUIET_BUTTON}>
            {t(label)}
            <ExternalLink aria-hidden="true" className="size-4" />
          </a>
        ) : null;
      })}
    </div>
  );
}
