import type { EventSummary } from "../../api/client.ts";
import { gridAnchor, monthGrid, monthHeading, monthRange, shiftMonth } from "../../calendar/month.ts";
import { t } from "../../i18n/catalog.ts";

const WEEKDAYS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"] as const;

export function MonthGrid({
  events,
  dateFrom,
  onPick,
  onMonth,
}: {
  events: EventSummary[];
  dateFrom: string;
  onPick: (date: string) => void;
  onMonth: (from: string, to: string) => void;
}) {
  const anchor = gridAnchor(dateFrom, events.map((event) => event.start_date));
  const cells = monthGrid(anchor, events.map((event) => event.start_date));

  function move(delta: number) {
    const next = monthRange(shiftMonth(anchor, delta));
    onMonth(next.from, next.to);
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4">
      <div className="mb-3 flex items-center justify-between gap-2">
        <button
          type="button"
          data-testid="prev-month"
          onClick={() => move(-1)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50"
        >
          {t("prevMonth")}
        </button>
        <h2 data-testid="month-heading" className="text-sm font-semibold capitalize text-slate-900">
          {monthHeading(anchor)}
        </h2>
        <button
          type="button"
          data-testid="next-month"
          onClick={() => move(1)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50"
        >
          {t("nextMonth")}
        </button>
      </div>
      <div className="mb-2 grid grid-cols-7 gap-1 text-center text-xs font-semibold text-slate-600">
        {WEEKDAYS.map((day) => (
          <span key={day}>{day}</span>
        ))}
      </div>
      <div data-testid="month-grid" className="grid grid-cols-7 gap-1">
        {cells.map((cell, index) => (
          cell.date ? (
            <button
              key={cell.date}
              type="button"
              data-testid={`day-${cell.date}`}
              data-count={cell.count}
              onClick={() => onPick(cell.date)}
              className={
                cell.count > 0
                  ? "flex min-h-11 flex-col items-center justify-center rounded-lg border border-emerald-200 bg-emerald-50 text-xs font-semibold text-emerald-900 hover:bg-emerald-100"
                  : "flex min-h-11 flex-col items-center justify-center rounded-lg border border-slate-100 text-xs text-slate-700 hover:bg-slate-50"
              }
            >
              <span>{cell.date.slice(-2)}</span>
              {cell.count > 0 ? <span className="text-emerald-800">•</span> : null}
            </button>
          ) : (
            <span key={`pad-${index}`} className="min-h-11" />
          )
        ))}
      </div>
    </section>
  );
}
