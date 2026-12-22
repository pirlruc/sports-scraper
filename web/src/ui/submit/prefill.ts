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

/** The form after a pre-fill: what the page gave replaces the field, and blanks keep what was typed. */
export function withPrefill(form: SubmissionIn, found: SubmissionPrefill): SubmissionIn {
  const place = found.district ? districtRegion(found.district) : { district: form.district, region: found.region || form.region };
  return {
    ...form,
    name: found.name || form.name,
    start_date: found.start_date || form.start_date,
    event_type: found.event_type || form.event_type,
    sub_discipline: found.sub_discipline || form.sub_discipline,
    region: place.region,
    district: place.district,
    municipality: found.municipality || form.municipality,
    official_url: found.official_url || form.official_url,
    registration_url: found.registration_url || form.registration_url,
    regulamento_url: found.regulamento_url || form.regulamento_url,
    guia_do_atleta_url: found.guia_do_atleta_url || form.guia_do_atleta_url,
  };
}
