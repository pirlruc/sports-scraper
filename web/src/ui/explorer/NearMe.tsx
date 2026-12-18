import { useQuery } from "@tanstack/react-query";

import type { Api } from "../../api/client.ts";
import type { Filters } from "../../filters.ts";
import { t } from "../../i18n/catalog.ts";

export function NearMe({
  api,
  filters,
  onChange,
}: {
  api: Api;
  filters: Filters;
  onChange: (patch: Partial<Filters>) => void;
}) {
  const places = useQuery({
    queryKey: ["municipalities", filters.municipality],
    queryFn: () => api.municipalities(filters.municipality),
    enabled: filters.municipality.length >= 2,
  });
  return (
    <div data-testid="near" className="space-y-2">
      <div className="flex flex-wrap gap-1.5">
        {(["25", "50", "100"] as const).map((km) => {
          const active = filters.radiusKm === km;
          return (
            <button
              key={km}
              type="button"
              data-testid={`radius-${km}`}
              aria-pressed={active}
              className={
                active
                  ? "min-h-9 rounded-full border border-emerald-800 bg-emerald-800 px-3 text-xs font-semibold text-white"
                  : "min-h-9 rounded-full border border-slate-300 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-50"
              }
              onClick={() => onChange({ radiusKm: active ? "" : km })}
            >
              {km} {t("km")}
            </button>
          );
        })}
        <button
          type="button"
          data-testid="near-me"
          className="min-h-9 rounded-full border border-slate-300 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-50"
          onClick={() => askLocation(onChange)}
        >
          {t("useLocation")}
        </button>
      </div>
      <label className="flex flex-col gap-1 text-xs font-medium text-slate-700">
        {t("municipality")}
        <input
          data-testid="municipality"
          className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
          value={filters.municipality}
          onChange={(event) => onChange({ municipality: event.target.value, nearLat: "", nearLon: "" })}
        />
      </label>
      <ul data-testid="municipality-list" className="space-y-1">
        {(places.data ?? []).map((place) => (
          <li key={place.name}>
            <button
              type="button"
              data-testid={`place-${place.name}`}
              className="w-full rounded-md px-2 py-1 text-left text-xs text-slate-700 hover:bg-emerald-50"
              onClick={() => onChange({ municipality: place.name, nearLat: "", nearLon: "" })}
            >
              {place.name}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function askLocation(onChange: (patch: Partial<Filters>) => void): void {
  const geo = navigator.geolocation;
  if (!geo) {
    return;
  }
  geo.getCurrentPosition((position) => {
    onChange({
      nearLat: String(position.coords.latitude),
      nearLon: String(position.coords.longitude),
      municipality: "",
      radiusKm: "25",
    });
  });
}
