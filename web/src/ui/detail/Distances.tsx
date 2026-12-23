import type { EventDetail } from "../../api/client.ts";
import { formatEur, formatInstantDay, formatKm, formatMetres } from "../../format.ts";
import { t } from "../../i18n/catalog.ts";
import { distanceName } from "../../place.ts";

type Window = EventDetail["enrollment_windows"][number];

/** The phase that sells now, or else the next one that has not closed. */
export function currentPhase(
  windows: readonly Window[],
  distanceId: string,
  now = Date.now(),
): Window | undefined {
  const open = windows
    .filter(
      (row) =>
        (row.race_distance_id ?? distanceId) === distanceId && Date.parse(row.closes_at) > now,
    )
    .sort((left, right) => Date.parse(left.closes_at) - Date.parse(right.closes_at));
  return open.find((row) => Date.parse(row.opens_at) <= now) ?? open[0];
}

/** Every distance side by side. A row picks the distance shown below it. */
export function DistanceTable({
  event,
  picked,
  onPick,
}: {
  event: EventDetail;
  picked: string;
  onPick: (id: string) => void;
}) {
  return (
    <div className="-mx-2 overflow-x-auto">
      <table
        data-testid="distance-table"
        className="w-full text-left text-xs tabular-nums sm:text-sm"
      >
        <caption className="sr-only">{t("distances")}</caption>
        <thead className="text-xs text-soft">
          <tr>
            <th scope="col" className="px-1.5 py-1 sm:px-2 font-medium">
              {t("raceDistance")}
            </th>
            <th scope="col" className="px-1.5 py-1 sm:px-2 text-right font-medium">
              {t("length")}
            </th>
            <th scope="col" className="px-1.5 py-1 sm:px-2 text-right font-medium">
              D+
            </th>
            <th scope="col" className="px-1.5 py-1 sm:px-2 text-right font-medium">
              {t("price")}
            </th>
            <th scope="col" className="px-1.5 py-1 sm:px-2 font-medium">
              {t("closesOn")}
            </th>
          </tr>
        </thead>
        <tbody>
          {event.distances.map((row) => {
            const phase = currentPhase(event.enrollment_windows, row.id);
            const chosen = row.id === picked;
            return (
              <tr key={row.id} className={chosen ? "bg-accent-soft" : "border-t border-line"}>
                <th scope="row" className="px-1.5 py-1.5 sm:px-2 font-medium">
                  <button
                    type="button"
                    data-testid={`distance-${row.id}`}
                    aria-pressed={chosen}
                    onClick={() => onPick(row.id)}
                    className="text-left text-link hover:underline"
                  >
                    {distanceName(row.name)}
                  </button>
                </th>
                <td className="px-1.5 py-1.5 sm:px-2 text-right whitespace-nowrap text-ink">
                  {formatKm(row.distance_km)}
                </td>
                <td className="px-1.5 py-1.5 sm:px-2 text-right text-ink">
                  {row.elevation_gain_m == null ? "–" : formatMetres(row.elevation_gain_m)}
                </td>
                <td className="px-1.5 py-1.5 sm:px-2 text-right font-semibold whitespace-nowrap text-ink">
                  {phase ? formatEur(phase.price_eur) : "–"}
                </td>
                <td className="px-1.5 py-1.5 whitespace-nowrap text-soft sm:px-2">
                  {phase ? formatInstantDay(phase.closes_at) : "–"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
