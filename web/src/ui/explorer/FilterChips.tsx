import type { FacetsOut } from "../../api/client.ts";
import { monthBounds, type Filters } from "../../filters.ts";
import { distanceLabel, enrollmentLabel, regionLabel, t } from "../../i18n/catalog.ts";

const DISTRICTS = [
  "Aveiro", "Beja", "Braga", "Bragança", "Castelo Branco", "Coimbra", "Évora", "Faro",
  "Guarda", "Leiria", "Lisboa", "Portalegre", "Porto", "Santarém", "Setúbal",
  "Viana do Castelo", "Vila Real", "Viseu", "Madeira", "Açores",
] as const;

function chipClass(active: boolean): string {
  return active
    ? "min-h-9 rounded-full border border-emerald-800 bg-emerald-800 px-3 py-1 text-xs font-semibold text-white"
    : "min-h-9 rounded-full border border-slate-300 bg-white px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50";
}

function facetBadge(items: { key: string; count: number }[] | undefined, key: string): string {
  const found = items?.find((item) => item.key === key);
  return found === undefined ? "" : ` (${found.count})`;
}

export function FilterChips({
  filters,
  facets,
  onChange,
}: {
  filters: Filters;
  facets?: FacetsOut;
  onChange: (patch: Partial<Filters>) => void;
}) {
  const roadOnly = filters.eventTypes.length === 1 && filters.eventTypes[0] === "road";
  const buckets = roadOnly
    ? ["5k", "under_10k", "10k", "15k", "half_marathon", "marathon", "other_road"]
    : ["short_trail", "long_trail", "ultra_trail", "100k_plus", "vertical_km"];

  return (
    <div data-testid="chips" className="space-y-4">
      <div className="flex flex-wrap gap-1.5">
        {buckets.map((bucket) => {
          const active = filters.distanceBucket === bucket;
          return (
            <button
              key={bucket}
              type="button"
              data-testid={`bucket-${bucket}`}
              aria-pressed={active}
              className={chipClass(active)}
              onClick={() => onChange({ distanceBucket: active ? "" : bucket })}
            >
              {distanceLabel(bucket)}
              {facetBadge(facets?.distance_bucket, bucket)}
            </button>
          );
        })}
      </div>

      <div className="flex flex-wrap gap-1.5">
        {(["mainland", "madeira", "azores"] as const).map((region) => {
          const active = filters.region === region;
          return (
            <button
              key={region}
              type="button"
              data-testid={`region-${region}`}
              aria-pressed={active}
              className={chipClass(active)}
              onClick={() => onChange({ region: active ? "" : region })}
            >
              {regionLabel(region)}
              {facetBadge(facets?.region, region)}
            </button>
          );
        })}
      </div>

      <div className="grid gap-3 text-xs font-medium text-slate-700 sm:grid-cols-2 lg:grid-cols-1">
        <label className="flex flex-col gap-1">
          {t("minKm")}
          <input
            data-testid="slider-min-km"
            type="range"
            min="0"
            max="200"
            value={filters.minDistanceKm || "0"}
            onChange={(event) => onChange({ minDistanceKm: event.target.value })}
          />
          <input
            data-testid="min-km"
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
            value={filters.minDistanceKm}
            onChange={(event) => onChange({ minDistanceKm: event.target.value })}
          />
        </label>

        <label className="flex flex-col gap-1">
          {t("maxKm")}
          <input
            data-testid="slider-max-km"
            type="range"
            min="0"
            max="200"
            value={filters.maxDistanceKm || "0"}
            onChange={(event) => onChange({ maxDistanceKm: event.target.value })}
          />
          <input
            data-testid="max-km"
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
            value={filters.maxDistanceKm}
            onChange={(event) => onChange({ maxDistanceKm: event.target.value })}
          />
        </label>

        <label className="flex flex-col gap-1">
          {t("minElev")}
          <input
            data-testid="slider-min-elev"
            type="range"
            min="0"
            max="5000"
            value={filters.minElevationM || "0"}
            onChange={(event) => onChange({ minElevationM: event.target.value })}
          />
          <input
            data-testid="min-elev"
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
            value={filters.minElevationM}
            onChange={(event) => onChange({ minElevationM: event.target.value })}
          />
        </label>

        <label className="flex flex-col gap-1">
          {t("district")}
          <select
            data-testid="district"
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
            value={filters.district}
            onChange={(event) => onChange({ district: event.target.value })}
          >
            <option value="">{t("allDistricts")}</option>
            {DISTRICTS.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>

        <label className="flex flex-col gap-1">
          {t("month")}
          <input
            data-testid="month"
            type="month"
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
            onChange={(event) => onChange(monthBounds(event.target.value))}
          />
        </label>

        <label className="flex flex-col gap-1">
          {t("enrollment")}
          <select
            data-testid="enrollment"
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
            value={filters.enrollmentStatus}
            onChange={(event) => onChange({ enrollmentStatus: event.target.value })}
          >
            <option value="">{t("enrollment")}</option>
            {["open", "opening_soon", "closing_soon", "sold_out"].map((status) => (
              <option key={status} value={status}>
                {enrollmentLabel(status)}
              </option>
            ))}
          </select>
        </label>

        <label className="flex flex-col gap-1">
          {t("certification")}
          <select
            data-testid="certification"
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
            value={filters.certification}
            onChange={(event) => onChange({ certification: event.target.value })}
          >
            <option value="">{t("certification")}</option>
            {["ATRP", "FPA_certified", "World_Athletics", "UTMB_Index", "ITRA"].map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </label>
      </div>
    </div>
  );
}
