import { ApiProblem } from "../../api/client.ts";
import { t } from "../../i18n/catalog.ts";

const TEXTS = {
  unauthorized: "keyRefused",
  event_busy: "mergeBusy",
  duplicate_event: "problemDuplicate",
  duplicate_distance: "problemDistance",
  bad_phases: "problemPhases",
  bad_dates: "problemDates",
  bad_url: "problemUrl",
  pii_rejected: "problemPii",
  bad_pdf: "problemPdf",
  no_text: "problemNoText",
  no_document: "problemNoDocument",
  document_unavailable: "problemFetch",
  llm_budget: "problemBudget",
  llm_failed: "problemModel",
  analysis_off: "problemOff",
  model_off: "problemOff",
  key_needed: "problemKeyNeeded",
  settings_key_missing: "problemVault",
} as const;

/** Say what went wrong in a way that tells the operator what to do. */
export function problemText(error: unknown): string {
  const code = error instanceof ApiProblem ? error.code : "";
  return t(code in TEXTS ? TEXTS[code as keyof typeof TEXTS] : "problemOther");
}
