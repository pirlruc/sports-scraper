import { Check, Share2 } from "lucide-react";
import { useEffect, useState } from "react";

import { t } from "../i18n/catalog.ts";
import { shareUrl } from "../share.ts";
import { QUIET_BUTTON } from "./styles.ts";

const RESET_MS = 2000;

/** Share the current address. The label confirms a copy for two seconds and keeps its width. */
export function ShareButton({ testId, compact = false }: { testId: string; compact?: boolean }) {
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) {
      return undefined;
    }
    const timer = setTimeout(() => setCopied(false), RESET_MS);
    return () => clearTimeout(timer);
  }, [copied]);

  async function onShare() {
    try {
      setCopied((await shareUrl(window.location.href, navigator)) === "copied");
    } catch {
      // Closing the share sheet, or a blocked clipboard, rejects. There is nothing to confirm.
      setCopied(false);
    }
  }

  const Icon = copied ? Check : Share2;
  return (
    <button
      type="button"
      data-testid={testId}
      onClick={() => {
        void onShare();
      }}
      className={`${QUIET_BUTTON} ${compact ? "min-w-11 sm:min-w-42" : "min-w-42"}`}
    >
      <Icon aria-hidden="true" className="size-4" />
      <span aria-live="polite" className={compact ? "max-sm:sr-only" : ""}>
        {copied ? t("copied") : t("share")}
      </span>
    </button>
  );
}
