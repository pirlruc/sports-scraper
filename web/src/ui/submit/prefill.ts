import type { SubmissionIn, SubmissionPrefill } from "../../api/client.ts";
import type { MessageKey } from "../../i18n/catalog.ts";
import { districtRegion } from "../../place.ts";

const REFUSALS: Record<string, MessageKey> = {
  no_race: "prefillNoRace",
  page_unavailable: "prefillUnavailable",
  bad_url: "prefillBadUrl",
  rate_limited: "prefillBusy",
};

/** The message for a refused pre-fill. An unknown code reads as a page that could not be opened. */
export function prefillMessage(code: string): MessageKey {
  return REFUSALS[code] ?? "prefillUnavailable";
}

// Fields that a pre-fill replaces when the page gave them.
const TAKEN = [
  "name",
  "start_date",
  "event_type",
  "sub_discipline",
  "municipality",
  "official_url",
  "registration_url",
  "regulamento_url",
  "guia_do_atleta_url",
] as const satisfies readonly (keyof SubmissionIn & keyof SubmissionPrefill)[];

function placeOf(
  form: SubmissionIn,
  found: SubmissionPrefill,
): Pick<SubmissionIn, "district" | "region"> {
  return found.district
    ? districtRegion(found.district)
    : { district: form.district, region: found.region || form.region };
}

/** The form after a pre-fill: what the page gave replaces the field, and blanks keep what was typed. */
export function withPrefill(form: SubmissionIn, found: SubmissionPrefill): SubmissionIn {
  const taken = Object.fromEntries(TAKEN.map((key) => [key, found[key] || form[key]]));
  return { ...form, ...taken, ...placeOf(form, found) };
}
