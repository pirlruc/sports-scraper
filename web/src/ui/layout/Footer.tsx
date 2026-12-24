import { Link } from "react-router";

import { t } from "../../i18n/catalog.ts";

/** The licences ask for a way from each photo to its author. */
export function Footer() {
  return (
    <footer className="mx-auto max-w-7xl px-4 pt-2 pb-6 text-xs text-soft">
      <Link
        to="/creditos"
        data-testid="footer-credits"
        className="inline-flex min-h-6 items-center text-link underline"
      >
        {t("photoCredits")}
      </Link>
    </footer>
  );
}
