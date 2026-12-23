import { Bookmark, BookmarkCheck, CalendarPlus, ExternalLink } from "lucide-react";
import { useState } from "react";

import type { EventDetail } from "../../api/client.ts";
import { addFavorite, readFavorites, removeFavorite } from "../../favorites.ts";
import { t } from "../../i18n/catalog.ts";
import { calendarFile, safeHref } from "../../urls.ts";
import { browserStorage } from "../../storage.ts";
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
  return calendarFile(
    baseUrl,
    event.ics_url,
    `/api/v1/events/${encodeURIComponent(event.slug)}.ics`,
  );
}

/** Links of the race and the two things a visitor keeps: the agenda entry and the address. */
export function ActionBar({ event, baseUrl }: { event: EventDetail; baseUrl: string }) {
  const [saved, setSaved] = useState(() => readFavorites(browserStorage()).includes(event.id));
  const register = safeHref(event.registration_url);
  // Without a registration link, the official page is the next step.
  const next = register ?? safeHref(event.official_url);
  const others = LINKS.filter(([field]) => register || field !== "official_url");
  const Mark = saved ? BookmarkCheck : Bookmark;

  function onToggle() {
    (saved ? removeFavorite : addFavorite)(browserStorage(), event.id);
    setSaved(!saved);
  }

  return (
    <div data-testid="detail-actions" className="grid grid-cols-2 gap-2 pt-2 sm:flex sm:flex-wrap">
      {next ? (
        <a
          data-testid={register ? "register-detail" : "official"}
          href={next}
          target="_blank"
          rel="noopener noreferrer"
          className={`${MAIN_BUTTON} max-sm:col-span-2`}
        >
          {t(register ? "register" : "official")}
          <ExternalLink aria-hidden="true" className="size-4 shrink-0" />
        </a>
      ) : null}
      <button
        type="button"
        data-testid="favourite"
        aria-pressed={saved}
        onClick={onToggle}
        className={`${QUIET_BUTTON} aria-pressed:border-accent aria-pressed:text-link`}
      >
        <Mark aria-hidden="true" className="size-4 shrink-0" />
        {t("favourite")}
      </button>
      <a data-testid="event-ics" href={calendarHref(baseUrl, event)} className={QUIET_BUTTON}>
        <CalendarPlus aria-hidden="true" className="size-4 shrink-0" />
        {t("addCalendar")}
      </a>
      <ShareButton testId="share-event" />
      {others.map(([field, testId, label]) => {
        const href = safeHref(event[field]);
        return href ? (
          <a
            key={field}
            data-testid={testId}
            href={href}
            target="_blank"
            rel="noopener noreferrer"
            className={QUIET_BUTTON}
          >
            {t(label)}
            <ExternalLink aria-hidden="true" className="size-4 shrink-0" />
          </a>
        ) : null;
      })}
    </div>
  );
}
