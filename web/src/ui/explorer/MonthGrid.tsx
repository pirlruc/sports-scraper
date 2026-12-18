import type { EventSummary } from "../../api/client.ts";
import { gridAnchor, monthGrid } from "../../calendar/month.ts";

const WEEKDAYS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"] as const;

export function MonthGrid({
  events,
  dateFrom,
  onPick,
}: {
  events: EventSummary[];
  dateFrom: string;
  onPick: (date: string) => void;
}) {
  const anchor = gridAnchor(dateFrom, events.map((event) => event.start_date));
  const cells = monthGrid(anchor, events.map((event) => event.start_date));
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4">
      <div className="mb-2 grid grid-cols-7 gap-1 text-center text-xs font-semibold text-slate-500">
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
                  : "flex min-h-11 flex-col items-center justify-center rounded-lg border border-slate-100 text-xs text-slate-600 hover:bg-slate-50"
              }
            >
              <span>{cell.date.slice(-2)}</span>
              {cell.count > 0 ? <span className="text-emerald-600">•</span> : null}
            </button>
          ) : (
            <span key={`pad-${index}`} className="min-h-11" />
          )
        ))}
      </div>
    </section>
  );
}
