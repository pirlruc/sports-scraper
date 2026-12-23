import type { ReactNode } from "react";

import { t } from "../i18n/catalog.ts";
import { MAIN_BUTTON, PANEL } from "./styles.ts";

/** The browser tab names the page. React moves the element to the head. */
export function PageTitle({ name }: { name: string }) {
  return <title>{`${name} · ${t("title")}`}</title>;
}

export function LoadingPanel({ testId, rows = 3 }: { testId: string; rows?: number }) {
  return (
    <div data-testid={testId} className="space-y-3" aria-busy="true">
      <p className="sr-only">{t("loading")}</p>
      {Array.from({ length: rows }, (_unused, index) => (
        <div key={index} className="h-32 animate-pulse rounded-xl bg-strong" />
      ))}
    </div>
  );
}

export function ErrorPanel({
  testId,
  text,
  onRetry,
}: {
  testId: string;
  text: string;
  onRetry: () => void;
}) {
  return (
    <div
      data-testid={testId}
      role="alert"
      className="rounded-xl border border-danger-line bg-danger-soft p-4 text-sm text-danger-ink"
    >
      <p>{text}</p>
      <button
        type="button"
        data-testid="retry-button"
        onClick={onRetry}
        className={`${MAIN_BUTTON} mt-3`}
      >
        {t("retry")}
      </button>
    </div>
  );
}

export function EmptyPanel({ testId, children }: { testId: string; children: ReactNode }) {
  return (
    <div data-testid={testId} className={`${PANEL} space-y-3 p-8 text-center text-sm text-soft`}>
      {children}
    </div>
  );
}
