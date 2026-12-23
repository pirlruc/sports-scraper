import { Link } from "react-router";

import { t } from "../i18n/catalog.ts";
import { EmptyPanel, PageTitle } from "./States.tsx";
import { QUIET_BUTTON } from "./styles.ts";

export function NotFound() {
  return (
    <main className="mx-auto max-w-4xl px-4 py-6">
      <PageTitle name={t("pageMissing")} />
      <EmptyPanel testId="not-found">
        <h1 className="text-lg font-semibold text-ink">{t("pageMissing")}</h1>
        <Link to="/" className={QUIET_BUTTON}>
          {t("backToRaces")}
        </Link>
      </EmptyPanel>
    </main>
  );
}
