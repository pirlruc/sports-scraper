/** Class names shared by controls that must look the same. */

/** A choice that is on or off. Both states have one weight, so a click moves nothing. */
export function choiceClass(
  active: boolean,
  shape: "chip" | "tab" = "chip",
  look: { tone?: string; empty?: boolean } = {},
): string {
  const size = shape === "chip" ? "min-h-9 rounded-full" : "min-h-11 rounded-lg";
  const idle = `${look.empty ? "border-dashed border-line" : "border-edge"} bg-surface text-soft hover:bg-muted hover:text-ink`;
  const tone = active ? (look.tone ?? "border-accent bg-accent text-on-accent") : idle;
  return `inline-flex shrink-0 items-center gap-1.5 border px-3 text-xs font-medium tabular-nums ${size} ${tone}`;
}

export const FIELD =
  "min-h-11 w-full rounded-lg border border-edge bg-surface px-3 text-sm text-ink";
export const FIELD_LABEL = "flex flex-col gap-1 text-xs font-medium text-soft";
export const PANEL = "rounded-xl border border-line bg-surface";
export const QUIET_BUTTON =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-edge bg-surface px-3 text-sm font-medium text-ink hover:bg-muted";
export const MAIN_BUTTON =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-accent px-4 text-sm font-semibold text-on-accent hover:bg-accent-hover";

/** Choices that take as many lines as they need. */
export const WRAP_ROW = "flex flex-wrap items-center gap-1.5";

/** A row of choices: one line that scrolls sideways on phones, and wraps on wider screens. */
export const SCROLL_ROW =
  "flex gap-1.5 max-sm:-mx-4 max-sm:overflow-x-auto max-sm:px-4 max-sm:py-1 sm:flex-wrap";
