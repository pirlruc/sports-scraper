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
    <div data-testid="near">
      {(["25", "50", "100"] as const).map((km) => (
        <button
          key={km}
          type="button"
          data-testid={`radius-${km}`}
          aria-pressed={filters.radiusKm === km}
          onClick={() => onChange({ radiusKm: km })}
        >
          {km} {t("km")}
        </button>
      ))}
      <button type="button" data-testid="near-me" onClick={() => askLocation(onChange)}>
        {t("useLocation")}
      </button>
      <label>
        {t("municipality")}
        <input
          data-testid="municipality"
          value={filters.municipality}
          onChange={(event) => onChange({ municipality: event.target.value, nearLat: "", nearLon: "" })}
        />
      </label>
      <ul data-testid="municipality-list">
        {(places.data ?? []).map((place) => (
          <li key={place.name}>
            <button
              type="button"
              data-testid={`place-${place.name}`}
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
