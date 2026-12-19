import { Check, Share2 } from "lucide-react";
import { useEffect, useState } from "react";

import { t } from "../i18n/catalog.ts";
import { shareUrl } from "../share.ts";
import { QUIET_BUTTON } from "./styles.ts";

const RESET_MS = 2000;

type Outcome = "" | "copied" | "shareFailed";

const OUTCOMES = { copied: "copied", shared: "", unsupported: "shareFailed" } as const;

/** Share the current address. The label tells the outcome for two seconds and keeps its width. */
export function ShareButton({ testId, compact = false }: { testId: string; compact?: boolean }) {
  const [outcome, setOutcome] = useState<Outcome>("");

  useEffect(() => {
    if (outcome === "") {
      return undefined;
    }
    const timer = setTimeout(() => setOutcome(""), RESET_MS);
    return () => clearTimeout(timer);
  }, [outcome]);

  async function onShare() {
    try {
      setOutcome(OUTCOMES[await shareUrl(window.location.href, navigator)]);
    } catch (error) {
      // Closing the share sheet is a choice, not a failure.
      setOutcome(error instanceof Error && error.name === "AbortError" ? "" : "shareFailed");
    }
  }

  const Icon = outcome === "copied" ? Check : Share2;
  return (
    <button
      type="button"
      data-testid={testId}
      onClick={() => {
        void onShare();
      }}
      className={`${QUIET_BUTTON} ${compact ? "min-w-11 sm:min-w-42" : "sm:min-w-42"}`}
    >
      <Icon aria-hidden="true" className="size-4 shrink-0" />
      <span aria-live="polite" className={compact ? "max-sm:sr-only" : ""}>
        {t(outcome || "share")}
      </span>
    </button>
  );
}
