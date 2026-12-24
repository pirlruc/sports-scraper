import { useId, useState } from "react";

import type { Api, ModelProfile, ModelProvider } from "../../api/client.ts";
import { formatInstant } from "../../format.ts";
import { modelUseLabels, providerLabel, t } from "../../i18n/catalog.ts";
import { problemText } from "../edit/problems.ts";
import { FIELD, FIELD_LABEL, MAIN_BUTTON, PANEL, QUIET_BUTTON } from "../styles.ts";

type Profiles = Awaited<ReturnType<Api["models"]>>;

interface Props {
  api: Api;
  apiKey: string;
  profile: ModelProfile;
  providers: readonly ModelProvider[];
  canStore: boolean;
  onChanged: (next: Profiles) => void;
  /** A test spent a call, so the count of today is old. */
  onSpent: () => void;
}

/** The text of a field that is not in the form of the stored choice. */
interface Draft {
  provider: ModelProfile["provider"];
  model: string;
  budget: string;
  key: string;
}

function draftOf(profile: ModelProfile): Draft {
  return {
    provider: profile.provider,
    model: profile.model,
    budget: String(profile.daily_budget),
    key: "",
  };
}

/** What the empty key field means for the chosen provider. */
function keyHint(profile: ModelProfile, provider: string): string {
  if (provider !== profile.provider || profile.key_origin === "none") {
    return t("modelKeyNeeded");
  }
  return t(profile.key_origin === "interface" ? "modelKeyKept" : "modelKeyEnvironment");
}

/** The choice of one use. The key goes to the server and never comes back. */
export function ModelForm(props: Props) {
  const { api, apiKey, profile, providers, canStore, onChanged, onSpent } = props;
  const [draft, setDraft] = useState(() => draftOf(profile));
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [problem, setProblem] = useState("");
  const names = useId();
  const models = providers.find((item) => item.code === draft.provider)?.models ?? [];
  const { name, help } = modelUseLabels(profile.use);

  async function run(action: () => Promise<string>, waiting = "") {
    setBusy(true);
    setProblem("");
    setNote(waiting);
    try {
      setNote(await action());
    } catch (error) {
      setNote("");
      setProblem(problemText(error));
    }
    setBusy(false);
  }

  function keep(next: Profiles) {
    const stored = next.profiles.find((item) => item.use === profile.use) ?? profile;
    setDraft(draftOf(stored));
    onChanged(next);
    return t("modelSaved");
  }

  async function save() {
    const body = {
      provider: draft.provider,
      model: draft.model.trim(),
      daily_budget: Number(draft.budget),
      ...(draft.key ? { api_key: draft.key.trim() } : {}),
    };
    return keep(await api.chooseModel(apiKey, profile.use, body));
  }

  async function check() {
    try {
      const answer = await api.testModel(apiKey, profile.use);
      return `${answer.model}: ${t("modelAnswered").toLowerCase()} ${answer.milliseconds} ms.`;
    } finally {
      onSpent();
    }
  }

  return (
    <form
      data-testid={`model-${profile.use}`}
      aria-label={name}
      className={`${PANEL} space-y-4 p-5`}
      onSubmit={(event) => {
        event.preventDefault();
        void run(save);
      }}
    >
      <div>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <h2 className="text-base font-semibold text-ink">{name}</h2>
          <ModelState profile={profile} />
        </div>
        <p className="text-sm text-soft">{help}</p>
      </div>
      <ModelWarnings profile={profile} />
      <div className="grid gap-3 sm:grid-cols-2">
        <label className={FIELD_LABEL}>
          {t("provider")}
          <select
            data-testid={`provider-${profile.use}`}
            className={FIELD}
            value={draft.provider}
            onChange={(event) => {
              const next = providers.find((item) => item.code === event.target.value);
              if (next) {
                // A key and a model belong to one provider.
                setDraft({ ...draft, provider: next.code, model: next.models[0] ?? "", key: "" });
              }
            }}
          >
            {providers.map((item) => (
              <option key={item.code} value={item.code}>
                {providerLabel(item.code)}
              </option>
            ))}
          </select>
        </label>
        <label className={FIELD_LABEL}>
          {t("model")}
          <input
            data-testid={`model-name-${profile.use}`}
            className={FIELD}
            list={names}
            required
            maxLength={100}
            autoComplete="off"
            spellCheck={false}
            value={draft.model}
            onChange={(event) => setDraft({ ...draft, model: event.target.value })}
          />
          <datalist id={names}>
            {models.map((model) => (
              <option key={model} value={model} />
            ))}
          </datalist>
        </label>
        <label className={FIELD_LABEL}>
          {t("dailyBudget")}
          <input
            data-testid={`budget-${profile.use}`}
            className={FIELD}
            type="number"
            inputMode="numeric"
            required
            min="0"
            max="10000"
            step="1"
            value={draft.budget}
            onChange={(event) => setDraft({ ...draft, budget: event.target.value })}
          />
        </label>
        {canStore ? (
          <label className={FIELD_LABEL}>
            {t("modelKey")}
            <input
              data-testid={`key-${profile.use}`}
              className={FIELD}
              type="password"
              autoComplete="off"
              placeholder={keyHint(profile, draft.provider)}
              value={draft.key}
              onChange={(event) => setDraft({ ...draft, key: event.target.value })}
            />
          </label>
        ) : null}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="submit"
          data-testid={`save-${profile.use}`}
          disabled={busy}
          className={`${MAIN_BUTTON} disabled:opacity-60`}
        >
          {t("save")}
        </button>
        <button
          type="button"
          data-testid={`test-${profile.use}`}
          title={t("modelTestHelp")}
          disabled={busy || !profile.ready}
          onClick={() => {
            void run(check, t("modelTesting"));
          }}
          className={`${QUIET_BUTTON} disabled:opacity-60`}
        >
          {t("modelTest")}
        </button>
        {profile.origin === "interface" || profile.key_unreadable ? (
          <ResetButton
            use={profile.use}
            disabled={busy}
            onReset={() => {
              void run(async () => keep(await api.resetModel(apiKey, profile.use)));
            }}
          />
        ) : null}
        <p role="status" data-testid={`note-${profile.use}`} className="text-sm text-soft">
          {note}
        </p>
      </div>
      {problem ? (
        <p
          role="alert"
          data-testid={`problem-${profile.use}`}
          className="text-sm font-medium text-danger-ink"
        >
          {problem}
        </p>
      ) : null}
    </form>
  );
}

function ModelState({ profile }: { profile: ModelProfile }) {
  const tone = profile.ready ? "bg-green-soft text-green-ink" : "bg-strong text-soft";
  return (
    <p
      data-testid={`state-${profile.use}`}
      className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-soft tabular-nums"
    >
      <span className={`rounded-md px-2 py-0.5 font-medium ${tone}`}>
        {t(profile.ready ? "modelReady" : "modelOff")}
      </span>
      <span>{`${t("callsToday")}: ${profile.calls_today}/${profile.daily_budget}`}</span>
      {profile.origin === "none" ? null : (
        <span>{t(profile.origin === "interface" ? "fromInterface" : "fromEnvironment")}</span>
      )}
      {profile.key_set_at ? (
        <span>{`${t("modelKey")}: ${formatInstant(profile.key_set_at)}`}</span>
      ) : null}
    </p>
  );
}

function ModelWarnings({ profile }: { profile: ModelProfile }) {
  return (
    <>
      {profile.key_unreadable ? (
        <p role="alert" className="text-sm text-danger-ink">
          {t("modelKeyUnreadable")}
        </p>
      ) : null}
      {profile.custom_endpoint ? <p className="text-sm text-soft">{t("modelEndpoint")}</p> : null}
    </>
  );
}

/** It deletes a stored key, so it asks twice. */
function ResetButton({
  use,
  disabled,
  onReset,
}: {
  use: string;
  disabled: boolean;
  onReset: () => void;
}) {
  const [asked, setAsked] = useState(false);
  return (
    <button
      type="button"
      data-testid={`reset-${use}`}
      disabled={disabled}
      onClick={() => {
        if (asked) {
          onReset();
        }
        setAsked(!asked);
      }}
      className={`${QUIET_BUTTON} disabled:opacity-60 ${asked ? "border-danger-line text-danger-ink" : ""}`}
    >
      {t(asked ? "modelResetConfirm" : "modelReset")}
    </button>
  );
}
