import type { JobStateOut, ScrapeRunOut } from "../../api/client.ts";
import { sourceLabel } from "../../i18n/catalog.ts";

/**
 * The sources the API names in its runs, jobs, and health. A source the client does not know
 * still appears, under its raw code (APP-HTTP-006).
 */
export function sourceOptions(
  runs: readonly ScrapeRunOut[],
  jobs: readonly JobStateOut[],
  healthSources: Readonly<Record<string, unknown>>,
): string[] {
  const codes = new Set<string>([
    ...runs.map((run) => run.source_id),
    ...jobs.map((job) => job.source_id),
    ...Object.keys(healthSources),
  ]);
  codes.delete("");
  return [...codes].sort((first, second) =>
    sourceLabel(first).localeCompare(sourceLabel(second), "pt"),
  );
}
