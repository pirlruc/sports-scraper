import { useQueryClient } from "@tanstack/react-query";

import { t } from "../../i18n/catalog.ts";
import { operatorKey } from "../../session.ts";
import { ErrorPanel, LoadingPanel } from "../States.tsx";
import { ModelForm } from "./ModelForm.tsx";
import { useModels, type OperatorProps } from "./queries.ts";

/** Which model each use asks, with which key, and how often. */
export function ModelsTab({ api, operator }: OperatorProps) {
  const models = useModels({ api, operator });
  const queries = useQueryClient();
  if (models.isError) {
    return (
      <ErrorPanel
        testId="models-error"
        text={t("modelsError")}
        onRetry={() => {
          void models.refetch();
        }}
      />
    );
  }
  if (!models.data) {
    return <LoadingPanel testId="models-loading" />;
  }
  const { profiles, providers, can_store_keys: canStore } = models.data;
  return (
    <div data-testid="ops-models" className="space-y-4">
      <p className="text-sm text-soft">{t("modelsHelp")}</p>
      {canStore ? null : (
        <p
          data-testid="models-no-vault"
          className="rounded-lg bg-amber-soft px-3 py-2 text-sm text-amber-ink"
        >
          {t("modelsNoVault")}
        </p>
      )}
      {profiles.map((profile) => (
        <ModelForm
          key={profile.use}
          api={api}
          apiKey={operator.key}
          profile={profile}
          providers={providers}
          canStore={canStore}
          onChanged={(next) => queries.setQueryData(operatorKey(operator.session, "models"), next)}
          onSpent={() => {
            void models.refetch();
          }}
        />
      ))}
    </div>
  );
}
