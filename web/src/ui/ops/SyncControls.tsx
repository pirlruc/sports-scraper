import { useState } from "react";

import type { Api, JobStateOut, ScrapeRunOut } from "../../api/client.ts";
import { sourceLabel, t } from "../../i18n/catalog.ts";
import { FIELD, MAIN_BUTTON } from "../styles.ts";
import { sourceOptions } from "./sources.ts";

interface Props {
  api: Api;
  apiKey: string;
  runs: readonly ScrapeRunOut[];
  jobs: readonly JobStateOut[];
  health: Awaited<ReturnType<Api["health"]>> | undefined;
  onSynced: () => void;
}

/** Ask the worker to read every source, or one. */
export function SyncControls({ api, apiKey, runs, jobs, health, onSynced }: Props) {
  const [sourceId, setSourceId] = useState("");
  const [notice, setNotice] = useState("");
  const codes = sourceOptions(runs, jobs, health?.sources ?? {});

  async function onSync() {
    try {
      setNotice(`${t("syncQueued")}: ${await api.triggerSync(apiKey, sourceId)}`);
    } catch {
      setNotice(t("syncFailed"));
    }
    onSynced();
  }

  return (
    <div className="flex flex-wrap items-end gap-3">
      <label className="flex flex-col gap-1 text-xs font-medium text-ink">
        {t("source")}
        <select
          data-testid="ops-source-input"
          value={sourceId}
          onChange={(event) => setSourceId(event.target.value)}
          className={FIELD}
        >
          <option value="">{t("allSources")}</option>
          {codes.map((code) => (
            <option key={code} value={code}>
              {sourceLabel(code)}
            </option>
          ))}
        </select>
      </label>
      <button
        type="button"
        data-testid="ops-trigger-sync"
        onClick={() => {
          void onSync();
        }}
        className={MAIN_BUTTON}
      >
        {t("triggerSync")}
      </button>
      {notice ? (
        <p data-testid="ops-notice" role="status" className="text-xs font-medium text-link">
          {notice}
        </p>
      ) : null}
    </div>
  );
}
