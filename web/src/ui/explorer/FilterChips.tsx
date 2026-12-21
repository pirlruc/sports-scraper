import type { Api, FacetsOut } from "../../api/client.ts";
import { facetText, isEmptyOption } from "../../facets.ts";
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
import { choiceClass, FIELD, FIELD_LABEL } from "../styles.ts";
import { FilterGroup } from "./FilterGroup.tsx";
import { NearMe } from "./NearMe.tsx";
import { RangeFilter } from "./RangeFilter.tsx";

const DISTRICTS = [
  "Aveiro", "Beja", "Braga", "Bragança", "Castelo Branco", "Coimbra", "Évora", "Faro",
  "Guarda", "Leiria", "Lisboa", "Portalegre", "Porto", "Santarém", "Setúbal",
  "Viana do Castelo", "Vila Real", "Viseu", "Madeira", "Açores",
] as const;

export function FilterChips({
  api,
  filters,
  facets,
  onChange,
}: {
  api: Api;
  filters: Filters;
  facets?: FacetsOut;
  onChange: (patch: Partial<Filters>) => void;
}) {
  const buckets = bucketsFor(filters.eventTypes);

  const more = monthValue(filters) !== "" || filters.enrollmentStatus !== "" || filters.certification !== "";

  return (
    <div data-testid="chips">
      <FilterGroup testId="group-place" title={t("groupPlace")} open>
        <NearMe api={api} filters={filters} onChange={onChange} />
        <div role="group" aria-label={t("region")} className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs font-medium text-soft">{t("region")}</span>
          {(["mainland", "madeira", "azores"] as const).map((region) => {
            const active = filters.region === region;
            return (
              <button
                key={region}
                type="button"
                data-testid={`region-${region}`}
                aria-pressed={active}
                className={choiceClass(active, "chip", { empty: filters.region === "" && isEmptyOption(facets?.region, region) })}
                onClick={() => onChange({ region: active ? "" : region })}
              >
                {regionLabel(region)}
                {facetText(facets?.region, region)}
              </button>
            );
          })}
        </div>
        <label className={FIELD_LABEL}>
          {t("district")}
          <select
            data-testid="district"
            className={FIELD}
            value={filters.district}
            onChange={(event) => onChange({ district: event.target.value })}
          >
            <option value="">{t("allDistricts")}</option>
            {DISTRICTS.map((item) => (
              <option key={item} value={item}>
                {item}
                {facetText(facets?.district, item)}
              </option>
            ))}
          </select>
        </label>
      </FilterGroup>

      <FilterGroup testId="group-distance" title={t("groupDistance")} open>
        <div className="flex flex-wrap gap-1.5">
          {buckets.map((bucket) => {
            const active = filters.distanceBucket === bucket;
            return (
              <button
                key={bucket}
                type="button"
                data-testid={`bucket-${bucket}`}
                aria-pressed={active}
                className={choiceClass(active, "chip", { empty: filters.distanceBucket === "" && isEmptyOption(facets?.distance_bucket, bucket) })}
                onClick={() => onChange({ distanceBucket: active ? "" : bucket })}
              >
                {distanceLabel(bucket)}
                {facetText(facets?.distance_bucket, bucket)}
              </button>
            );
          })}
        </div>
        <div className="grid gap-3 text-xs font-medium text-soft sm:grid-cols-2 lg:grid-cols-1">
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
        </div>
      </FilterGroup>

      <FilterGroup testId="group-more" title={t("groupMore")} open={more}>
        <label className={FIELD_LABEL}>
          {t("month")}
          <input
            data-testid="month"
            type="month"
            value={monthValue(filters)}
            className={FIELD}
            onChange={(event) => onChange(monthBounds(event.target.value))}
          />
        </label>

        <label className={FIELD_LABEL}>
          {t("enrollment")}
          <select
            data-testid="enrollment"
            className={FIELD}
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

        <label className={FIELD_LABEL}>
          {t("certification")}
          <select
            data-testid="certification"
            className={FIELD}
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
      </FilterGroup>
    </div>
  );
}
