import { useQuery } from "@tanstack/react-query";

import { t } from "../../i18n/catalog.ts";
import { photoCredits, type PhotoCredit } from "../../places/photos.ts";
import { safeHref } from "../../urls.ts";
import { ErrorPanel, LoadingPanel, PageTitle } from "../States.tsx";
import { PANEL } from "../styles.ts";

const LINK = "text-link underline";

/** Author, licence, and source of every photo, as the licences ask. */
export function CreditsPage() {
  const query = useQuery({ queryKey: ["photo-credits"], queryFn: photoCredits });
  return (
    <main className="mx-auto max-w-4xl space-y-4 px-4 py-6">
      <PageTitle name={t("photoCredits")} />
      <h1 className="text-2xl font-bold text-ink">{t("photoCredits")}</h1>
      <p className="text-sm text-soft">{t("photoCreditsHelp")}</p>
      {query.isLoading ? <LoadingPanel testId="credits-loading" /> : null}
      {query.isError ? (
        <ErrorPanel
          testId="credits-error"
          text={t("noAnswer")}
          onRetry={() => {
            void query.refetch();
          }}
        />
      ) : null}
      {query.data ? (
        <ul data-testid="credits" className={`${PANEL} divide-y divide-line px-4 text-sm`}>
          {query.data.map((credit) => (
            <Credit key={credit.municipality} credit={credit} />
          ))}
        </ul>
      ) : null}
    </main>
  );
}

function Credit({ credit }: { credit: PhotoCredit }) {
  const licence = safeHref(credit.licence_url);
  return (
    <li className="space-y-0.5 py-2 break-words text-soft">
      <p className="font-semibold text-ink">{credit.municipality}</p>
      <p>
        {`${credit.title}. ${credit.author}. `}
        {licence ? (
          <a href={licence} target="_blank" rel="noopener noreferrer" className={LINK}>
            {credit.licence}
          </a>
        ) : (
          credit.licence
        )}
        {". "}
        <a
          href={safeHref(credit.source) ?? undefined}
          target="_blank"
          rel="noopener noreferrer"
          aria-label={`${credit.municipality}: ${t("photoOriginal")}`}
          className={LINK}
        >
          {t("photoOriginal")}
        </a>
      </p>
    </li>
  );
}
