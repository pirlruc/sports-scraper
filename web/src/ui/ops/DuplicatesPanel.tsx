import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { type Api, CatalogBusyError, type MergeSide } from "../../api/client.ts";
import { formatDate } from "../../format.ts";
import { eventTypeLabel, sourceLabel, t } from "../../i18n/catalog.ts";
import { MAIN_BUTTON, QUIET_BUTTON } from "../styles.ts";
import { operatorKey, type OperatorSession } from "../../session.ts";
import { eventPath } from "../../urls.ts";

/** Pairs that may be one race. Only a person decides, and a merge asks twice. */
export function DuplicatesPanel({ api, operator }: { api: Api; operator: OperatorSession }) {
  const apiKey = operator.key;
  const [chosen, setChosen] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const pairs = useQuery({
    queryKey: operatorKey(operator.session, "merge-suggestions"),
    queryFn: () => api.mergeSuggestions(apiKey),
  });

  async function decide(action: () => Promise<void>) {
    setBusy(true);
    try {
      await action();
      setProblem("");
    } catch (error) {
      setProblem(t(error instanceof CatalogBusyError ? "mergeBusy" : "moderateFailed"));
    }
    setChosen("");
    await pairs.refetch();
    setBusy(false);
  }

  function side(race: MergeSide, other: MergeSide) {
    const key = `${race.id}-${other.id}`;
    return (
      <div className="flex flex-col gap-1 rounded-lg border border-line bg-surface p-3">
        <Link to={eventPath(race.slug)} className="font-semibold text-link hover:underline">
          {race.name}
        </Link>
        <span>
          {formatDate(race.start_date)} · {race.municipality || t("placeUnknown")} ·{" "}
          {eventTypeLabel(race.event_type)}
        </span>
        {race.organizer_name ? <span>{race.organizer_name}</span> : null}
        <span className="text-xs">
          {t("sources")}: {race.sources.map(sourceLabel).join(", ")}
        </span>
        <button
          type="button"
          data-testid={`keep-${race.id}-${other.id}`}
          aria-label={`${t(chosen === key ? "confirmMerge" : "keepThis")}: ${race.name}`}
          disabled={busy}
          onClick={() => {
            if (chosen === key) {
              void decide(() => api.mergeEvents(apiKey, race.id, other.id));
            } else {
              setChosen(key);
            }
          }}
          className={`mt-auto ${chosen === key ? MAIN_BUTTON : QUIET_BUTTON}`}
        >
          {t(chosen === key ? "confirmMerge" : "keepThis")}
        </button>
      </div>
    );
  }

  return (
    <div data-testid="ops-duplicates">
      <h2 className="mb-1 text-base font-semibold text-ink">
        {t("duplicates")}
        {pairs.data?.length ? ` (${pairs.data.length})` : ""}
      </h2>
      <p className="mb-2 text-sm text-soft">{t("duplicatesHelp")}</p>
      {problem ? (
        <p data-testid="ops-merge-problem" role="alert" className="mb-2 text-sm text-danger-ink">
          {problem}
        </p>
      ) : null}
      {pairs.isError ? (
        <p role="alert" className="text-sm text-danger-ink">
          {t("duplicatesError")}
        </p>
      ) : null}
      {pairs.data?.length === 0 ? <p className="text-sm text-soft">{t("duplicatesNone")}</p> : null}
      <ul className="max-h-[32rem] space-y-3 overflow-y-auto text-sm text-soft">
        {(pairs.data ?? []).map((pair) => (
          <li
            key={`${pair.keep.id}-${pair.duplicate.id}`}
            className="space-y-2 rounded-lg bg-muted p-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-medium text-ink">
                {t(pair.strong ? "duplicateStrong" : "duplicateDoubt")} · {pair.score}%
              </span>
              <button
                type="button"
                data-testid={`dismiss-${pair.keep.id}-${pair.duplicate.id}`}
                disabled={busy}
                onClick={() => {
                  void decide(() => api.dismissSuggestion(apiKey, pair.keep.id, pair.duplicate.id));
                }}
                className={QUIET_BUTTON}
              >
                {t("differentRaces")}
              </button>
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              {side(pair.keep, pair.duplicate)}
              {side(pair.duplicate, pair.keep)}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
