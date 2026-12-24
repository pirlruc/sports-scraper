import type { Api, FacetsOut } from "../../api/client.ts";
import { periodBounds, periodOf, withYearOf, yearsAround } from "../../dateParts.ts";
import { facetText, isEmptyOption } from "../../facets.ts";
import { bucketsFor, clampDistance, RANGES } from "../../filterRules.ts";
import type { Filters } from "../../filters.ts";
import {
  CERTIFICATION_CODES,
  certificationLabel,
  distanceLabel,
  ENROLLMENT_CODES,
  enrollmentLabel,
  regionLabel,
  t,
} from "../../i18n/catalog.ts";
import { DISTRICTS } from "../../place.ts";
import { isQuickDate, QUICK_DATES, toggleQuickDate } from "../../quickDates.ts";
import { DatePartsField } from "../DatePartsField.tsx";
import { choiceClass, FIELD, FIELD_LABEL } from "../styles.ts";
import { FilterGroup } from "./FilterGroup.tsx";
import { NearMe } from "./NearMe.tsx";
import { PriceFilter } from "./PriceFilter.tsx";
import { RangeFilter } from "./RangeFilter.tsx";
import { TypeFilter } from "./TypeFilter.tsx";

// Last year for results, and the next years for races that open early.
const YEARS = yearsAround(-1, 4);
const REGIONS = ["mainland", "madeira", "azores"] as const;
const CHIPS = "flex flex-wrap items-center gap-1.5";

interface GroupProps {
  filters: Filters;
  facets: FacetsOut | undefined;
  onChange: (patch: Partial<Filters>) => void;
}

/** Every filter, in the order that people decide: when, where, how far, and then the rest. */
export function FilterPanel({ api, ...props }: GroupProps & { api: Api }) {
  const { filters, facets, onChange } = props;
  return (
    <div data-testid="chips">
      <WhenGroup {...props} />
      <FilterGroup testId="group-place" title={t("groupPlace")} open>
        <NearMe api={api} filters={filters} onChange={onChange} />
        <RegionFields {...props} />
      </FilterGroup>
      <DistanceGroup {...props} />
      <FilterGroup testId="group-type" title={t("groupType")} open>
        <TypeFilter filters={filters} facets={facets} onChange={onChange} />
      </FilterGroup>
      <PriceGroup {...props} />
      <MoreGroup {...props} />
    </div>
  );
}

function Toggle({
  testId,
  active,
  label,
  onToggle,
}: {
  testId: string;
  active: boolean;
  label: string;
  onToggle: () => void;
}) {
  return (
    <button
      type="button"
      data-testid={testId}
      aria-pressed={active}
      className={choiceClass(active)}
      onClick={onToggle}
    >
      {label}
    </button>
  );
}

function WhenGroup({ filters, onChange }: GroupProps) {
  return (
    <FilterGroup testId="group-when" title={t("groupWhen")} open>
      <div className={CHIPS}>
        {QUICK_DATES.map((code) => (
          <Toggle
            key={code}
            testId={code}
            active={isQuickDate(code, filters)}
            label={t(code)}
            onToggle={() => onChange(toggleQuickDate(code, filters))}
          />
        ))}
        <Toggle
          testId="include-past"
          active={filters.past}
          label={t("withPast")}
          onToggle={() => onChange({ past: !filters.past })}
        />
      </div>
      <DatePartsField
        testId="period"
        label={t("period")}
        value={periodOf(filters.dateFrom, filters.dateTo)}
        years={withYearOf(YEARS, filters.dateFrom)}
        onChange={(value) => onChange(periodBounds(value))}
      />
    </FilterGroup>
  );
}

function RegionFields({ filters, facets, onChange }: GroupProps) {
  return (
    <>
      <div role="group" aria-label={t("region")} className={CHIPS}>
        <span className="text-xs font-medium text-soft">{t("region")}</span>
        {REGIONS.map((region) => {
          const active = filters.region === region;
          return (
            <button
              key={region}
              type="button"
              data-testid={`region-${region}`}
              aria-pressed={active}
              className={choiceClass(active, "chip", {
                empty: filters.region === "" && isEmptyOption(facets?.region, region),
              })}
              onClick={() => onChange({ region: active ? "" : region })}
            >
              {regionLabel(region)}
              {facetText(facets?.region, region)}
            </button>
          );
        })}
      </div>
      <SelectFilter
        testId="district"
        label={t("district")}
        any={t("allDistricts")}
        value={filters.district}
        options={DISTRICTS.map((item) => [item, `${item}${facetText(facets?.district, item)}`])}
        onChange={(district) => onChange({ district })}
      />
    </>
  );
}

function DistanceGroup({ filters, facets, onChange }: GroupProps) {
  return (
    <FilterGroup testId="group-distance" title={t("groupDistance")} open>
      <div className={CHIPS}>
        {bucketsFor(filters.eventTypes).map((bucket) => {
          const active = filters.distanceBucket === bucket;
          return (
            <button
              key={bucket}
              type="button"
              data-testid={`bucket-${bucket}`}
              aria-pressed={active}
              className={choiceClass(active, "chip", {
                empty:
                  filters.distanceBucket === "" && isEmptyOption(facets?.distance_bucket, bucket),
              })}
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
  );
}

function PriceGroup({ filters, onChange }: GroupProps) {
  const used = filters.priceMaxEur !== "" || filters.enrollmentStatus !== "";
  return (
    <FilterGroup testId="group-price" title={t("groupPrice")} open={used}>
      <PriceFilter value={filters.priceMaxEur} onChange={onChange} />
      <SelectFilter
        testId="enrollment"
        label={t("enrollment")}
        any={t("anyStatus")}
        value={filters.enrollmentStatus}
        options={ENROLLMENT_CODES.map((code) => [code, enrollmentLabel(code)])}
        onChange={(enrollmentStatus) => onChange({ enrollmentStatus })}
      />
    </FilterGroup>
  );
}

function MoreGroup({ filters, facets, onChange }: GroupProps) {
  const { circuit, certification, youth, hasResultsLink } = filters;
  const used = circuit !== "" || certification !== "" || youth || hasResultsLink;
  const counted = facets?.circuit ?? [];
  // The circuit of a shared address can have no race with the other filters.
  const names = new Set([...counted.map((item) => item.key), ...(circuit ? [circuit] : [])]);
  return (
    <FilterGroup testId="group-more" title={t("groupMore")} open={used}>
      <SelectFilter
        testId="circuit"
        label={t("circuit")}
        any={t("anyCircuit")}
        value={circuit}
        options={[...names].map((name) => [name, `${name}${facetText(counted, name)}`])}
        onChange={(next) => onChange({ circuit: next })}
      />
      <SelectFilter
        testId="certification"
        label={t("certification")}
        any={t("anyCertification")}
        value={certification}
        options={CERTIFICATION_CODES.map((code) => [code, certificationLabel(code)])}
        onChange={(next) => onChange({ certification: next })}
      />
      <div className={CHIPS}>
        <Toggle
          testId="youth"
          active={youth}
          label={t("youth")}
          onToggle={() => onChange({ youth: !youth })}
        />
        <Toggle
          testId="has-results"
          active={hasResultsLink}
          label={t("hasResults")}
          onToggle={() => onChange({ hasResultsLink: !hasResultsLink })}
        />
      </div>
    </FilterGroup>
  );
}

function SelectFilter({
  testId,
  label,
  any,
  value,
  options,
  onChange,
}: {
  testId: string;
  label: string;
  any: string;
  value: string;
  options: readonly (readonly [value: string, label: string])[];
  onChange: (value: string) => void;
}) {
  return (
    <label className={FIELD_LABEL}>
      {label}
      <select
        data-testid={testId}
        className={FIELD}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        <option value="">{any}</option>
        {options.map(([code, text]) => (
          <option key={code} value={code}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}
