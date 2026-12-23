import { LocateFixed } from "lucide-react";
import { useState } from "react";

import type { Api } from "../../api/client.ts";
import type { Filters } from "../../filters.ts";
import { t } from "../../i18n/catalog.ts";
import { choiceClass, QUIET_BUTTON } from "../styles.ts";
import { PlacePicker } from "./PlacePicker.tsx";

/** About one kilometre. A shared link must not tell where someone lives. */
function coarse(degrees: number): string {
  return String(Number(degrees.toFixed(2)));
}

export function NearMe({
  api,
  filters,
  onChange,
}: {
  api: Api;
  filters: Filters;
  onChange: (patch: Partial<Filters>) => void;
}) {
  const [failed, setFailed] = useState(false);
  const hasOrigin = filters.municipality !== "" || filters.nearLat !== "";

  function locate() {
    const geo = navigator.geolocation as Geolocation | undefined;
    if (geo === undefined) {
      setFailed(true);
      return;
    }
    geo.getCurrentPosition(
      ({ coords }) => {
        setFailed(false);
        onChange({
          nearLat: coarse(coords.latitude),
          nearLon: coarse(coords.longitude),
          municipality: "",
          sort: "near",
        });
      },
      () => setFailed(true),
    );
  }

  return (
    <div data-testid="near" className="space-y-2">
      <p className="text-xs font-medium text-soft">{t("municipality")}</p>
      <PlacePicker
        api={api}
        value={filters.municipality}
        onPick={(municipality) => onChange({ municipality, nearLat: "", nearLon: "" })}
      />
      <button
        type="button"
        data-testid="near-me"
        aria-pressed={filters.nearLat !== ""}
        className={`${QUIET_BUTTON} w-full aria-pressed:border-accent aria-pressed:text-link`}
        onClick={locate}
      >
        <LocateFixed aria-hidden="true" className="size-4" />
        {t("useLocation")}
      </button>
      {failed ? (
        <p role="alert" data-testid="near-error" className="text-xs text-danger-ink">
          {t("placeError")}
        </p>
      ) : null}
      <div role="group" aria-label={t("radius")} className="flex flex-wrap items-center gap-1.5">
        <span className="text-xs font-medium text-soft">{t("radius")}</span>
        {(["25", "50", "100"] as const).map((km) => {
          const active = filters.radiusKm === km;
          return (
            <button
              key={km}
              type="button"
              data-testid={`radius-${km}`}
              aria-pressed={active}
              className={choiceClass(active)}
              onClick={() => onChange({ radiusKm: active ? "" : km })}
            >
              {km} {t("km")}
            </button>
          );
        })}
      </div>
      {filters.radiusKm !== "" && !hasOrigin ? (
        <p role="status" data-testid="radius-hint" className="text-xs text-soft">
          {t("placeHint")}
        </p>
      ) : null}
    </div>
  );
}
