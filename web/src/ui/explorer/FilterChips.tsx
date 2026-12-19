import type { FacetsOut } from "../../api/client.ts";
import { bucketsFor, clampDistance, monthValue, RANGES } from "../../filterRules.ts";
import { monthBounds, type Filters } from "../../filters.ts";
import {
  CERTIFICATION_CODES,
  certificationLabel,
  distanceLabel,
  ENROLLMENT_CODES,
  enrollmentLabel,
  regionLabel,
  t,
} from "../../i18n/catalog.ts";
import { RangeFilter } from "./RangeFilter.tsx";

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
  const buckets = bucketsFor(filters.eventTypes);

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
        <RangeFilter
          id="min-km"
          label={t("minKm")}
          unit="km"
          limits={RANGES.minDistanceKm}
          value={filters.minDistanceKm}
          clamp={(text) => clampDistance(text, "minDistanceKm", filters)}
          onCommit={(minDistanceKm) => onChange({ minDistanceKm })}
        />
        <RangeFilter
          id="max-km"
          label={t("maxKm")}
          unit="km"
          limits={RANGES.maxDistanceKm}
          value={filters.maxDistanceKm}
          clamp={(text) => clampDistance(text, "maxDistanceKm", filters)}
          onCommit={(maxDistanceKm) => onChange({ maxDistanceKm })}
        />
        <RangeFilter
          id="min-elev"
          label={t("minElev")}
          unit="m"
          limits={RANGES.minElevationM}
          value={filters.minElevationM}
          onCommit={(minElevationM) => onChange({ minElevationM })}
        />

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
            value={monthValue(filters)}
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
            <option value="">{t("anyStatus")}</option>
            {ENROLLMENT_CODES.map((status) => (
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
            <option value="">{t("anyCertification")}</option>
            {CERTIFICATION_CODES.map((name) => (
              <option key={name} value={name}>
                {certificationLabel(name)}
              </option>
            ))}
          </select>
        </label>
      </div>
    </div>
  );
}
