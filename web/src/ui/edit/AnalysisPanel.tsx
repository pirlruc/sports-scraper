import { useState } from "react";
import type { Analysis, Api } from "../../api/client.ts";
import { acceptDistance, type EventEdit, type WorkingCopy } from "../../edit.ts";
import { formatEur, formatInstantDay, formatKm } from "../../format.ts";
import { t } from "../../i18n/catalog.ts";
import { FIELD, FIELD_LABEL, MAIN_BUTTON, PANEL, QUIET_BUTTON } from "../styles.ts";
import { labelOf, shown } from "./fields.ts";
import { problemText } from "./problems.ts";

type ProposedDistance = NonNullable<EventEdit["distances"]>[number];

interface Item {
  key: string;
  label: string;
  before: string;
  after: string;
  quote: string;
  accept: (copy: WorkingCopy) => WorkingCopy;
}

function distanceText(item: ProposedDistance): string {
  const facts = Object.entries(item.facts ?? {})
    .filter(([key]) => key !== "name")
    .map(([key, value]) =>
      key === "distance_km" ? formatKm(Number(value)) : `${labelOf(key)}: ${shown(key, value)}`,
    );
  const phases = (item.phases ?? []).map(
    (row) =>
      `${row.phase_name}: ${formatEur((row.price_cents / 100).toFixed(2))} ${t("until")} ${formatInstantDay(row.closes_at)}`,
  );
  return [...facts, ...phases].join(" · ");
}

/** One line per thing that the model would change. */
function itemsOf(
  { proposal, evidence, distance_evidence: quotes }: Analysis,
  copy: WorkingCopy,
): Item[] {
  const facts = Object.entries(proposal.facts ?? {}).map(([key, value]) => ({
    key,
    label: labelOf(key),
    before: shown(key, copy.facts[key as keyof WorkingCopy["facts"]]),
    after: shown(key, value),
    quote: evidence[key] ?? "",
    accept: (now: WorkingCopy) => ({ ...now, facts: { ...now.facts, [key]: value } }),
  }));
  const distances = (proposal.distances ?? []).map((item, index) => {
    const known = copy.distances.find((row) => row.id !== null && row.id === item.id);
    return {
      key: `distance-${index}`,
      label: known?.facts.name ?? `${t("newDistance")}: ${item.facts?.name ?? ""}`,
      before: "",
      after: distanceText(item),
      quote: quotes[index] ?? "",
      accept: (now: WorkingCopy) => acceptDistance(now, item),
    };
  });
  return [...facts, ...distances];
}

interface PanelProps {
  api: Api;
  apiKey: string;
  eventId: string;
  copy: WorkingCopy;
  hasLink: boolean;
  onAccept: (copy: WorkingCopy) => void;
}

/** The model reads the regulations. What the operator ticks goes to the form, not to the catalog. */
export function AnalysisPanel({ api, apiKey, eventId, copy, hasLink, onAccept }: PanelProps) {
  const [state, setState] = useState<"idle" | "reading">("idle");
  const [problem, setProblem] = useState("");
  const [answer, setAnswer] = useState<Analysis | null>(null);
  const items = answer ? itemsOf(answer, copy) : [];

  async function read(document: File | null) {
    setState("reading");
    setProblem("");
    setAnswer(null);
    try {
      setAnswer(await api.analyseEvent(apiKey, eventId, document));
    } catch (error) {
      setProblem(problemText(error));
    }
    setState("idle");
  }

  return (
    <section data-testid="analysis" className={`${PANEL} space-y-3 p-5`}>
      <h2 className="text-base font-semibold text-ink">{t("analysisTitle")}</h2>
      <p className="text-sm text-soft">{t("analysisHelp")}</p>
      <ReadControls
        reading={state === "reading"}
        hasLink={hasLink}
        onRead={(document) => {
          void read(document);
        }}
      />
      <p role="status" data-testid="analysis-status" className="text-sm text-soft empty:hidden">
        {statusText(state === "reading", answer !== null && items.length === 0)}
      </p>
      {problem ? (
        <p
          role="alert"
          data-testid="analysis-problem"
          className="text-sm font-medium text-danger-ink"
        >
          {problem}
        </p>
      ) : null}
      {answer?.truncated ? (
        <p data-testid="analysis-truncated" className="text-sm text-soft">
          {t("analysisTruncated")}
        </p>
      ) : null}
      {items.length > 0 ? (
        <Proposals
          items={items}
          onAccept={(ticked) => {
            onAccept(
              items
                .filter((item) => ticked.includes(item.key))
                .reduce((now, item) => item.accept(now), copy),
            );
            setAnswer(null);
          }}
        />
      ) : null}
    </section>
  );
}

function statusText(reading: boolean, nothing: boolean): string {
  if (reading) {
    return t("analysisReading");
  }
  return nothing ? t("analysisNothing") : "";
}

function ReadControls({
  reading,
  hasLink,
  onRead,
}: {
  reading: boolean;
  hasLink: boolean;
  onRead: (document: File | null) => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  return (
    <div className="flex flex-wrap items-end gap-3">
      <label className={`${FIELD_LABEL} min-w-56 flex-1`}>
        {t("regulationPdf")}
        <input
          type="file"
          accept="application/pdf"
          data-testid="analysis-file"
          onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          className={`${FIELD} content-center py-2`}
        />
      </label>
      <button
        type="button"
        data-testid="analysis-read-file"
        disabled={!file || reading}
        onClick={() => onRead(file)}
        className={`${MAIN_BUTTON} disabled:opacity-60`}
      >
        {t("readPdf")}
      </button>
      {hasLink ? (
        <button
          type="button"
          data-testid="analysis-read-link"
          disabled={reading}
          onClick={() => onRead(null)}
          className={`${QUIET_BUTTON} disabled:opacity-60`}
        >
          {t("readLink")}
        </button>
      ) : null}
    </div>
  );
}

/** The proposed changes, each with its quote. Nothing is taken until the operator ticks it. */
function Proposals({
  items,
  onAccept,
}: {
  items: readonly Item[];
  onAccept: (ticked: readonly string[]) => void;
}) {
  const [ticked, setTicked] = useState<readonly string[]>([]);
  return (
    <div className="space-y-3">
      <ul className="space-y-2">
        {items.map((item) => (
          <li key={item.key}>
            <label className="flex items-start gap-3 rounded-lg bg-muted p-3 text-sm text-soft">
              <input
                type="checkbox"
                data-testid={`accept-${item.key}`}
                checked={ticked.includes(item.key)}
                onChange={(event) =>
                  setTicked(
                    event.target.checked
                      ? [...ticked, item.key]
                      : ticked.filter((key) => key !== item.key),
                  )
                }
                className="mt-0.5 size-5 shrink-0 accent-accent"
              />
              <span className="min-w-0 break-words">
                <span className="font-semibold text-ink">{item.label}</span>
                <span className="block">
                  {item.before ? `${item.before} → ` : ""}
                  <span className="text-ink">{item.after}</span>
                </span>
                {item.quote ? (
                  <q
                    data-testid={`quote-${item.key}`}
                    className="mt-1 block border-l-2 border-line pl-2 text-xs italic"
                  >
                    {item.quote}
                  </q>
                ) : null}
              </span>
            </label>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          data-testid="analysis-accept"
          disabled={ticked.length === 0}
          onClick={() => onAccept(ticked)}
          className={`${MAIN_BUTTON} disabled:opacity-60`}
        >
          {t("acceptTicked")}
        </button>
        <button
          type="button"
          data-testid="analysis-tick-all"
          onClick={() => setTicked(items.map((item) => item.key))}
          className={QUIET_BUTTON}
        >
          {t("tickAll")}
        </button>
      </div>
    </div>
  );
}
