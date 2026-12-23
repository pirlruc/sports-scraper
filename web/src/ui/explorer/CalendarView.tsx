import { ChevronLeft, ChevronRight } from "lucide-react";
import { useMemo, useState } from "react";

import type { EventSummary } from "../../api/client.ts";
import {
  gridAnchor,
  monthGrid,
  monthHeading,
  monthRange,
  shiftMonth,
} from "../../calendar/month.ts";
import { formatDate, formatRaceDay, lisbonToday } from "../../format.ts";
import { raceCount, t } from "../../i18n/catalog.ts";
import { LoadingPanel } from "../States.tsx";
import { choiceClass, PANEL, QUIET_BUTTON } from "../styles.ts";
import { typeClass } from "../tones.ts";
import { EventList } from "./EventCard.tsx";

const WEEKDAYS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"] as const;

/** The month at the right of its races, or above them on a small screen. A day narrows the list here and leaves the filters alone. */
export function CalendarView({
  events,
  dateFrom,
  onMonth,
  loading,
}: {
  events: EventSummary[];
  dateFrom: string;
  onMonth: (from: string, to: string) => void;
  loading: boolean;
}) {
  const [picked, setPicked] = useState("");
  const dates = useMemo(() => events.map((event) => event.start_date), [events]);
  const anchor = gridAnchor(dateFrom, dates);
  const today = lisbonToday();
  const month = anchor.slice(0, 7);
  const day = picked.startsWith(month) ? picked : "";
  const shown = events.filter((event) => event.start_date.startsWith(day || month));

  function move(delta: number) {
    const next = monthRange(shiftMonth(anchor, delta));
    onMonth(next.from, next.to);
  }

  return (
    <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_20rem]">
      <section className={`${PANEL} p-3 sm:p-4 xl:sticky xl:top-20 xl:order-2 xl:p-3`}>
        <div className="mb-3 flex items-center justify-between gap-2">
          <button
            type="button"
            data-testid="prev-month"
            aria-label={t("prevMonth")}
            onClick={() => move(-1)}
            className={`${QUIET_BUTTON} min-w-11`}
          >
            <ChevronLeft aria-hidden="true" className="size-4" />
          </button>
          <h2
            data-testid="month-heading"
            aria-live="polite"
            className="text-base font-semibold text-ink first-letter:uppercase"
          >
            {monthHeading(anchor)}
          </h2>
          <button
            type="button"
            data-testid="next-month"
            aria-label={t("nextMonth")}
            onClick={() => move(1)}
            className={`${QUIET_BUTTON} min-w-11`}
          >
            <ChevronRight aria-hidden="true" className="size-4" />
          </button>
        </div>
        <div
          aria-hidden="true"
          className="mb-2 grid grid-cols-7 gap-1 text-center text-xs font-semibold text-soft"
        >
          {WEEKDAYS.map((name) => (
            <span key={name}>{name}</span>
          ))}
        </div>
        <div data-testid="month-grid" className="grid grid-cols-7 gap-1">
          {monthGrid(anchor, events).map((cell, index) =>
            cell.date ? (
              <button
                key={cell.date}
                type="button"
                data-testid={`day-${cell.date}`}
                data-count={cell.count}
                disabled={cell.count === 0}
                aria-pressed={cell.date === day}
                aria-current={cell.date === today ? "date" : undefined}
                onClick={() => setPicked(cell.date === day ? "" : cell.date)}
                className="flex min-h-12 flex-col items-center justify-center rounded-lg border border-line aria-[current=date]:ring-2 aria-[current=date]:ring-edge text-xs text-soft tabular-nums enabled:border-edge enabled:font-semibold enabled:text-ink enabled:hover:bg-strong aria-pressed:bg-accent aria-pressed:text-on-accent aria-pressed:hover:bg-accent-hover"
              >
                <span aria-hidden="true">{Number(cell.date.slice(-2))}</span>
                <span className="sr-only">
                  {formatDate(cell.date)}: {raceCount(cell.count)}
                </span>
                <span
                  aria-hidden="true"
                  className="flex h-3 items-center gap-px text-[0.6875rem] leading-none"
                >
                  {cell.types.slice(0, 3).map((code) => (
                    <span
                      key={code}
                      data-type={code}
                      className={`${typeClass(code)} size-1.5 rounded-full bg-(--type)`}
                    />
                  ))}
                  {cell.count > 1 ? <span className="ml-0.5">{cell.count}</span> : null}
                </span>
              </button>
            ) : (
              <span key={`pad-${index}`} className="min-h-12" />
            ),
          )}
        </div>
      </section>
      <section className="min-w-0 space-y-3">
        <div className="flex min-h-9 flex-wrap items-center justify-between gap-2">
          <h3
            data-testid="calendar-list-heading"
            className="text-sm font-semibold text-ink first-letter:uppercase"
          >
            {day ? formatRaceDay(day) : monthHeading(anchor)}
            {loading ? "" : `: ${raceCount(shown.length)}`}
          </h3>
          {day ? (
            <button
              type="button"
              data-testid="whole-month"
              onClick={() => setPicked("")}
              className={choiceClass(false)}
            >
              {t("allMonth")}
            </button>
          ) : null}
        </div>
        {loading ? <LoadingPanel testId="month-loading" rows={4} /> : null}
        {!loading && shown.length === 0 ? (
          <p className="text-sm text-soft">{t("noRaceInMonth")}</p>
        ) : (
          <EventList events={shown} view="list" />
        )}
      </section>
    </div>
  );
}
