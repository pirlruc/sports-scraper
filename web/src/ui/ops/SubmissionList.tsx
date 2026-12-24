import { useState } from "react";

import { formatDate } from "../../format.ts";
import { submissionStatusLabel, t } from "../../i18n/catalog.ts";
import { MAIN_BUTTON, QUIET_BUTTON } from "../styles.ts";
import { useSubmissions, type OperatorProps } from "./queries.ts";

/** Races that readers sent. Only an approved one reaches the catalog. */
export function SubmissionList({ api, operator }: OperatorProps) {
  const [moderated, setModerated] = useState("");
  const subs = useSubmissions({ api, operator });

  async function onModerate(id: string, approve: boolean) {
    try {
      await (approve ? api.approveSubmission : api.rejectSubmission)(operator.key, id);
      setModerated("");
    } catch {
      setModerated(t("moderateFailed"));
    }
    await subs.refetch();
  }

  return (
    <div>
      <h2 className="mb-1 text-base font-semibold text-ink">{t("submissions")}</h2>
      {moderated ? (
        <p data-testid="ops-moderated" role="alert" className="mb-2 text-sm text-danger-ink">
          {moderated}
        </p>
      ) : null}
      {subs.data?.length === 0 ? <p className="text-sm text-soft">{t("submissionsNone")}</p> : null}
      <ul data-testid="ops-submissions" className="space-y-2 text-sm text-soft">
        {(subs.data ?? []).map((sub) => (
          <li
            key={sub.id}
            className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-muted px-3 py-2"
          >
            <span>
              {sub.name} ({formatDate(sub.start_date)}) · {submissionStatusLabel(sub.status)}
            </span>
            {sub.status === "pending" ? (
              <div className="flex gap-2">
                <button
                  type="button"
                  data-testid={`approve-${sub.id}`}
                  onClick={() => {
                    void onModerate(sub.id, true);
                  }}
                  className={MAIN_BUTTON}
                >
                  {t("approve")}
                </button>
                <button
                  type="button"
                  data-testid={`reject-${sub.id}`}
                  onClick={() => {
                    void onModerate(sub.id, false);
                  }}
                  className={QUIET_BUTTON}
                >
                  {t("reject")}
                </button>
              </div>
            ) : null}
          </li>
        ))}
      </ul>
    </div>
  );
}
