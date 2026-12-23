import { Lock, LockOpen } from "lucide-react";
import { t } from "../../i18n/catalog.ts";

/** Says that a value no longer follows its sources, and lets it follow them again. */
export function LockNote({
  testId,
  name,
  locked,
  released,
  onToggle,
}: {
  testId: string;
  name: string;
  locked: boolean;
  released: boolean;
  onToggle: () => void;
}) {
  if (!locked) {
    return null;
  }
  const Mark = released ? LockOpen : Lock;
  const label = t(released ? "lockReleased" : "lockHeld");
  return (
    <button
      type="button"
      data-testid={testId}
      aria-pressed={released}
      aria-label={`${label}: ${name}`}
      onClick={onToggle}
      className="mt-1 inline-flex min-h-6 items-center gap-1 text-xs font-medium text-link hover:underline"
    >
      <Mark aria-hidden="true" className="size-3.5" />
      {label}
    </button>
  );
}
