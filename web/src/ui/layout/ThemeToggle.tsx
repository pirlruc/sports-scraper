import { Monitor, Moon, Sun } from "lucide-react";
import { useEffect, useState } from "react";

import { t } from "../../i18n/catalog.ts";
import { applyTheme, nextTheme, readTheme, saveTheme, type Theme } from "../../theme.ts";
import { browserStorage } from "../../storage.ts";

const ICONS = { system: Monitor, light: Sun, dark: Moon } as const;
const LABELS = { system: "themeSystem", light: "themeLight", dark: "themeDark" } as const;

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(() => readTheme(browserStorage()));

  useEffect(() => applyTheme(theme, window), [theme]);

  const Icon = ICONS[theme];
  const label = `${t("theme")}: ${t(LABELS[theme])}`;
  return (
    <button
      type="button"
      data-testid="theme-toggle"
      aria-label={label}
      title={label}
      onClick={() => {
        const next = nextTheme(theme);
        saveTheme(browserStorage(), next);
        setTheme(next);
      }}
      className="inline-flex size-11 items-center justify-center rounded-lg border border-edge bg-surface text-ink hover:bg-muted"
    >
      <Icon aria-hidden="true" className="size-5" />
    </button>
  );
}
