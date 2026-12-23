import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import type { Api } from "../../api/client.ts";
import { formatDate } from "../../format.ts";
import { type MessageKey, t } from "../../i18n/catalog.ts";
import { operatorKey, type OperatorSession } from "../../session.ts";
import { eventPath } from "../../urls.ts";

const LACKS: Partial<Record<string, MessageKey>> = {
  distances: "lacksDistances",
  prices: "lacksPrices",
  start_place: "lacksStartPlace",
  regulation: "lacksRegulation",
};

const CHIP = "rounded-md bg-strong px-2 py-0.5 text-xs";

/** Races whose facts a person should check: missing ones, or ones a model read. */
export function ReviewPanel({ api, operator }: { api: Api; operator: OperatorSession }) {
  const list = useQuery({
    queryKey: operatorKey(operator.session, "review"),
    queryFn: () => api.reviewList(operator.key),
  });
  const items = list.data?.items ?? [];
  return (
    <div data-testid="ops-review">
      <h2 className="mb-1 text-base font-semibold text-ink">
        {t("review")}
        {list.data?.total ? ` (${list.data.total})` : ""}
      </h2>
      <p className="mb-2 text-sm text-soft">{t("reviewHelp")}</p>
      {list.isError ? (
        <p role="alert" className="text-sm text-danger-ink">
          {t("reviewError")}
        </p>
      ) : null}
      {list.data?.total === 0 ? <p className="text-sm text-soft">{t("reviewNone")}</p> : null}
      <ul className="max-h-[32rem] space-y-2 overflow-y-auto text-sm text-soft">
        {items.map((item) => (
          <li
            key={item.id}
            data-testid={`review-${item.slug}`}
            className="flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-lg bg-muted px-3 py-2"
          >
            <span className="min-w-0 flex-1 basis-56">
              <span className="font-medium text-ink">{item.name}</span>
              <span className="block text-xs tabular-nums">
                {formatDate(item.start_date)}
                {item.municipality ? ` · ${item.municipality}` : ""}
              </span>
            </span>
            <span className="flex flex-wrap gap-1.5">
              {item.missing
                .map((code) => LACKS[code])
                .flatMap((label) =>
                  label
                    ? [
                        <span key={label} className={CHIP}>
                          {t(label)}
                        </span>,
                      ]
                    : [],
                )}
              {item.model ? (
                <span
                  data-testid={`review-model-${item.slug}`}
                  className={`${CHIP} bg-accent-soft text-ink`}
                >
                  {t("reviewModel")} {item.model}
                </span>
              ) : null}
            </span>
            <span className="flex gap-3">
              <Link to={eventPath(item.slug)} className="font-medium text-link hover:underline">
                {t("reviewOpen")}
              </Link>
              <Link
                to={eventPath(item.slug, "editar")}
                data-testid={`review-fix-${item.slug}`}
                className="font-medium text-link hover:underline"
              >
                {t("reviewFix")}
              </Link>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
