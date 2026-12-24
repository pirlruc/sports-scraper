import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useLocation, useParams } from "react-router";
import { isRefused, type Api } from "../../api/client.ts";
import {
  copyOf,
  editBody,
  lockOf,
  newDistance,
  type EditableEvent,
  type Facts,
  type LockCode,
  type WorkingCopy,
} from "../../edit.ts";
import { t } from "../../i18n/catalog.ts";
import { operatorKey } from "../../session.ts";
import { OperatorAccess } from "../OperatorAccess.tsx";
import { ErrorPanel, LoadingPanel, PageTitle } from "../States.tsx";
import { MAIN_BUTTON, PANEL, QUIET_BUTTON } from "../styles.ts";
import { AnalysisPanel } from "./AnalysisPanel.tsx";
import { DistanceEditor } from "./DistanceEditor.tsx";
import { Field } from "./Field.tsx";
import { EVENT_GROUPS } from "./fields.ts";
import { LockNote } from "./LockNote.tsx";
import { problemText } from "./problems.ts";
import { useOperator } from "../useOperator.ts";
import { eventPath } from "../../urls.ts";

/** The list that the edit was opened from. Only an address of this app counts. */
function listOf(state: unknown): string {
  const from = typeof state === "object" && state !== null && "from" in state ? state.from : "";
  return typeof from === "string" && /^\/(?!\/)/.test(from) ? from : "";
}

/** Where an operator corrects a race. */
export function EditPage({ api }: { api: Api }) {
  const { id = "" } = useParams();
  const operator = useOperator();
  const list = listOf(useLocation().state);
  const [saved, setSaved] = useState(false);
  const queries = useQueryClient();
  const enabled = operator.key !== "";
  const editKey = operatorKey(operator.session, "edit", id);
  const event = useQuery({
    queryKey: editKey,
    queryFn: () => api.editableEvent(operator.key, id),
    enabled,
    refetchOnWindowFocus: false,
  });
  const can = useQuery({
    queryKey: operatorKey(operator.session, "capabilities"),
    queryFn: () => api.capabilities(operator.key),
    enabled,
  });
  const refused = isRefused(event.error);

  function onSaved(next: EditableEvent) {
    queries.setQueryData(editKey, next);
    void queries.invalidateQueries({ predicate: (query) => query.queryKey[2] !== "edit" });
    setSaved(true);
  }

  return (
    <main data-testid="edit-page" className="mx-auto max-w-4xl space-y-6 px-4 py-6">
      <PageTitle name={t("editRace")} />
      <h1 className="text-2xl font-bold break-words text-ink">
        {t("editRace")}
        {event.data ? `: ${event.data.facts.name}` : ""}
      </h1>
      <section className={`${PANEL} space-y-3 p-5`}>
        <OperatorAccess operator={operator} refused={refused} testId="edit-refused" />
      </section>
      {event.isLoading ? <LoadingPanel testId="edit-loading" /> : null}
      {event.isError && !refused ? (
        <ErrorPanel
          testId="edit-error"
          text={t("errorRace")}
          onRetry={() => {
            void event.refetch();
          }}
        />
      ) : null}
      {event.data ? (
        <EditForm
          key={event.dataUpdatedAt}
          api={api}
          apiKey={operator.key}
          event={event.data}
          analysis={can.data?.analysis === true}
          saved={saved}
          list={list}
          onSaved={onSaved}
        />
      ) : null}
    </main>
  );
}

interface FormProps {
  api: Api;
  apiKey: string;
  event: EditableEvent;
  analysis: boolean;
  saved: boolean;
  list: string;
  onSaved: (event: EditableEvent) => void;
}

function EditForm({ api, apiKey, event, analysis, saved, list, onSaved }: FormProps) {
  const [copy, setCopy] = useState<WorkingCopy>(() => copyOf(event));
  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState("");
  const body = editBody(event, copy);
  const lockedDistances = new Set(
    event.distances.filter((row) => row.is_locked).map((row) => row.id),
  );

  function toggleLock(lock: LockCode) {
    setCopy({
      ...copy,
      unlock: copy.unlock.includes(lock)
        ? copy.unlock.filter((code) => code !== lock)
        : [...copy.unlock, lock],
    });
  }

  async function save() {
    if (!body) {
      return;
    }
    setSending(true);
    setProblem("");
    try {
      onSaved(await api.editEvent(apiKey, event.id, body));
    } catch (error) {
      setProblem(problemText(error));
      setSending(false);
    }
  }

  function note(field: keyof Facts, label: string) {
    const lock = lockOf(field);
    return (
      <LockNote
        testId={`lock-${field}`}
        name={label}
        locked={event.locked_fields.includes(lock)}
        released={copy.unlock.includes(lock)}
        onToggle={() => toggleLock(lock)}
      />
    );
  }

  return (
    <>
      <p className="text-sm text-soft">{t("editHelp")}</p>
      {analysis ? (
        <AnalysisPanel
          api={api}
          apiKey={apiKey}
          eventId={event.id}
          copy={copy}
          hasLink={Boolean(event.facts.regulamento_url)}
          onAccept={setCopy}
        />
      ) : null}
      <form
        data-testid="edit-form"
        className="space-y-6"
        onInvalidCapture={(refused) => {
          // The browser cannot point at a field inside a closed distance.
          (refused.target as HTMLElement).closest("details")?.setAttribute("open", "");
        }}
        onSubmit={(submitted) => {
          submitted.preventDefault();
          void save();
        }}
      >
        {EVENT_GROUPS.map((group) => (
          <fieldset key={group.title} className={`${PANEL} p-5`}>
            <legend className="sr-only">{group.title}</legend>
            <h2 aria-hidden="true" className="mb-3 text-base font-semibold text-ink">
              {group.title}
            </h2>
            <div className="grid gap-3 sm:grid-cols-2">
              {group.fields.map((spec) => (
                <Field
                  key={spec.key}
                  spec={spec}
                  testId={`edit-${spec.key}`}
                  value={copy.facts[spec.key]}
                  note={note(spec.key, spec.label)}
                  onChange={(value) =>
                    setCopy({ ...copy, facts: { ...copy.facts, [spec.key]: value } })
                  }
                />
              ))}
            </div>
          </fieldset>
        ))}
        <section className={`${PANEL} space-y-3 p-5`}>
          <h2 className="text-base font-semibold text-ink">{t("distances")}</h2>
          <p className="text-sm text-soft">{t("editDistancesHelp")}</p>
          {copy.distances.map((row) => (
            <DistanceEditor
              key={row.key}
              copy={row}
              locked={lockedDistances.has(row.id ?? "")}
              onChange={(next) =>
                setCopy({
                  ...copy,
                  distances: copy.distances.map((old) => (old.key === row.key ? next : old)),
                })
              }
              onRemove={() =>
                setCopy({ ...copy, distances: copy.distances.filter((old) => old.key !== row.key) })
              }
            />
          ))}
          <button
            type="button"
            data-testid="add-distance"
            onClick={() =>
              setCopy({ ...copy, distances: [...copy.distances, newDistance(copy.facts, {})] })
            }
            className={QUIET_BUTTON}
          >
            {t("addDistance")}
          </button>
        </section>
        <div className="sticky bottom-0 z-10 flex flex-wrap items-center gap-3 border-t border-line bg-surface p-3">
          <button
            type="submit"
            data-testid="edit-save"
            disabled={!body || sending}
            className={`${MAIN_BUTTON} disabled:opacity-60`}
          >
            {t("saveChanges")}
          </button>
          <Link to={eventPath(event.slug)} data-testid="edit-back" className={QUIET_BUTTON}>
            {t("backToRace")}
          </Link>
          {list ? (
            <Link to={list} data-testid="edit-list" className={QUIET_BUTTON}>
              {t("backToList")}
            </Link>
          ) : null}
          <p role="status" data-testid="edit-note" className="text-sm text-soft">
            {body ? t("unsaved") : saved ? t("savedChanges") : ""}
          </p>
          {problem ? (
            <p
              role="alert"
              data-testid="edit-problem"
              className="text-sm font-medium text-danger-ink"
            >
              {problem}
            </p>
          ) : null}
        </div>
      </form>
    </>
  );
}
