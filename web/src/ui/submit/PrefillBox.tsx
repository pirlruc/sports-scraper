import { useState } from "react";

import { ApiProblem, type Api, type SubmissionPrefill } from "../../api/client.ts";
import { t, type MessageKey } from "../../i18n/catalog.ts";
import { FIELD, FIELD_LABEL, MAIN_BUTTON } from "../styles.ts";
import { prefillMessage } from "./prefill.ts";

type Outcome =
  { state: "idle" | "reading" } | { state: "done"; message: MessageKey; failed: boolean };

/** An address to read the race from. What it finds fills the form below, which stays editable. */
export function PrefillBox({
  api,
  onFound,
}: {
  api: Api;
  onFound: (found: SubmissionPrefill) => void;
}) {
  const [url, setUrl] = useState("");
  const [outcome, setOutcome] = useState<Outcome>({ state: "idle" });

  async function read() {
    setOutcome({ state: "reading" });
    try {
      const found = await api.prefillSubmission(url.trim());
      onFound(found);
      setOutcome({
        state: "done",
        message: found.read_by === "model" ? "prefillByModel" : "prefillOk",
        failed: false,
      });
    } catch (error) {
      const code = error instanceof ApiProblem ? error.code : "";
      setOutcome({ state: "done", message: prefillMessage(code), failed: true });
    }
  }

  return (
    <section data-testid="prefill" className="space-y-2 rounded-xl border border-line bg-muted p-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
        <label className={`${FIELD_LABEL} flex-1`}>
          {t("prefillLabel")}
          <input
            type="url"
            data-testid="prefill-url"
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            placeholder="https://"
            className={FIELD}
          />
        </label>
        <button
          type="button"
          data-testid="prefill-read"
          disabled={url.trim() === "" || outcome.state === "reading"}
          onClick={() => {
            void read();
          }}
          className={`${MAIN_BUTTON} max-sm:w-full disabled:opacity-60`}
        >
          {outcome.state === "reading" ? t("prefillReading") : t("prefillButton")}
        </button>
      </div>
      <p className="text-xs text-soft">{t("prefillHelp")}</p>
      {outcome.state === "done" ? (
        <p
          data-testid="prefill-outcome"
          role={outcome.failed ? "alert" : "status"}
          className={`text-sm font-medium ${outcome.failed ? "text-danger-ink" : "text-link"}`}
        >
          {t(outcome.message)}
        </p>
      ) : null}
    </section>
  );
}
