/** Light, dark, or system theme. The choice stays in this browser. */

const THEMES = ["system", "light", "dark"] as const;
export type Theme = (typeof THEMES)[number];

// public/theme.js reads the same key before the first paint.
const KEY = "tema.v1";
const DARK = "(prefers-color-scheme: dark)";

export function readTheme(storage: Storage): Theme {
  const stored = storage.getItem(KEY);
  return THEMES.find((theme) => theme === stored) ?? "system";
}

export function saveTheme(storage: Storage, theme: Theme): void {
  if (theme === "system") {
    storage.removeItem(KEY);
  } else {
    storage.setItem(KEY, theme);
  }
}

export function nextTheme(theme: Theme): Theme {
  return THEMES[(THEMES.indexOf(theme) + 1) % THEMES.length] ?? "system";
}

/** Apply a theme, follow the system while it decides, and return the way to stop. */
export function applyTheme(
  theme: Theme,
  view: Pick<Window, "matchMedia" | "document">,
): () => void {
  const query = view.matchMedia(DARK);
  const paint = () => {
    view.document.documentElement.classList.toggle(
      "dark",
      theme === "dark" || (theme === "system" && query.matches),
    );
  };
  paint();
  query.addEventListener("change", paint);
  return () => query.removeEventListener("change", paint);
}
