import type { DiscoveryRunOut, JobStateOut, ScrapeRunOut } from "../../api/client.ts";
import { formatInstant } from "../../format.ts";
import {
  jobKindLabel,
  jobStatusLabel,
  rejectionLabel,
  runStatusLabel,
  sourceLabel,
  t,
} from "../../i18n/catalog.ts";

const GOOD = "bg-green-soft text-green-ink";
const NOTICE = "bg-amber-soft text-amber-ink";
const BAD = "bg-danger-soft text-danger-ink";
const PLAIN = "bg-strong text-soft";

const TONES: Record<string, string> = {
  success: GOOD,
  done: GOOD,
  warning: NOTICE,
  failed: BAD,
  error: BAD,
};

function Status({ code, label }: { code: string; label: string }) {
  return (
    <span className={`rounded-md px-2 py-0.5 text-xs font-medium ${TONES[code] ?? PLAIN}`}>
      {label}
    </span>
  );
}

export function JobList({ jobs }: { jobs: readonly JobStateOut[] }) {
  return (
    <ul data-testid="ops-jobs" className="divide-y divide-line text-sm text-soft">
      {jobs.map((job) => (
        <li key={job.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2">
          <Status code={job.status} label={jobStatusLabel(job.status)} />
          <span className="font-medium text-ink">{jobKindLabel(job.kind)}</span>
          {job.source_id ? <span>{sourceLabel(job.source_id)}</span> : null}
          <span className="tabular-nums">{formatInstant(job.created_at)}</span>
          {job.error ? (
            <span className="w-full break-words text-danger-ink">{job.error}</span>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

function RunErrors({ summary, errors }: { summary: string; errors: readonly string[] }) {
  return (
    <>
      {summary ? <p className="break-words text-danger-ink">{summary}</p> : null}
      {errors.length > 0 ? (
        <details>
          <summary className="min-h-6 text-link">
            {t("errors")} ({errors.length})
          </summary>
          <ul className="mt-1 list-disc space-y-1 pl-5 break-words">
            {errors.map((text, index) => (
              <li key={index}>{text}</li>
            ))}
          </ul>
        </details>
      ) : null}
    </>
  );
}

export function DiscoveryRunList({ runs }: { runs: readonly DiscoveryRunOut[] }) {
  return (
    <ul data-testid="ops-discovery-runs" className="divide-y divide-line text-sm text-soft">
      {runs.map((run) => (
        <li key={run.id} data-testid={`discovery-${run.id}`} className="space-y-1 py-2">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <Status code={run.status} label={runStatusLabel(run.status)} />
            <span className="tabular-nums">{formatInstant(run.started_at)}</span>
            <span className="tabular-nums">
              {run.queries_used > 0 ? `${t("queries")} ${run.queries_used} · ` : ""}
              {t("candidates")} {run.candidates} · {t("pages")} {run.pages_fetched} · {t("seen")}{" "}
              {run.events_seen} · {t("created")} {run.events_new}
            </span>
          </div>
          {run.rejected.length > 0 ? (
            <p>
              {t("turnedDown")}:{" "}
              {run.rejected
                .map(({ reason, pages }) => `${rejectionLabel(reason)} (${pages})`)
                .join(", ")}
            </p>
          ) : null}
          <RunErrors summary={run.error_summary} errors={run.errors} />
        </li>
      ))}
    </ul>
  );
}

export function RunList({ runs }: { runs: readonly ScrapeRunOut[] }) {
  return (
    <ul data-testid="ops-runs" className="divide-y divide-line text-sm text-soft">
      {runs.map((run) => (
        <li key={run.id} data-testid={`run-${run.id}`} className="space-y-1 py-2">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <Status code={run.status} label={runStatusLabel(run.status)} />
            <span className="font-medium text-ink">{sourceLabel(run.source_id)}</span>
            <span className="tabular-nums">{formatInstant(run.started_at)}</span>
            <span className="tabular-nums">
              {t("pages")} {run.pages_fetched} · {t("cards")} {run.raw_cards_found} · {t("seen")}{" "}
              {run.events_seen} · {t("created")} {run.events_new}
            </span>
          </div>
          <RunErrors summary={run.error_summary} errors={run.errors ?? []} />
        </li>
      ))}
    </ul>
  );
}
