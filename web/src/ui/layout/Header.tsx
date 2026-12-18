import { useEffect, useState } from "react";
import { Link } from "react-router";

import { readFavorites } from "../../favorites.ts";
import { t } from "../../i18n/catalog.ts";
import { shareUrl } from "../../share.ts";

function storedCount(): number {
  return readFavorites(window.localStorage).length;
}

export function Header() {
  const [count, setCount] = useState(0);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const update = () => setCount(storedCount());
    update();
    window.addEventListener("favoritas", update);
    return () => window.removeEventListener("favoritas", update);
  }, []);

  async function onShare() {
    await shareUrl(window.location.href, navigator);
    setCopied(true);
  }

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <Link
          to="/"
          data-testid="nav-explorer"
          className="text-lg font-bold tracking-tight text-slate-900 hover:text-emerald-700"
        >
          {t("title")}
        </Link>
        <nav className="flex flex-wrap items-center gap-2 text-sm font-medium">
          <Link
            to="/calendar"
            data-testid="nav-calendar"
            className="rounded-lg px-3 py-2 text-slate-700 hover:bg-slate-100"
          >
            {t("calendar")}
          </Link>
          <Link
            to="/submit"
            data-testid="nav-submit"
            className="rounded-lg px-3 py-2 text-slate-700 hover:bg-slate-100"
          >
            {t("submit")}
          </Link>
          <Link
            to="/ops"
            data-testid="nav-ops"
            className="rounded-lg px-3 py-2 text-slate-700 hover:bg-slate-100"
          >
            {t("ops")}
          </Link>
          <Link
            to="/agenda"
            data-testid="agenda-count"
            className="inline-flex min-h-9 items-center justify-center rounded-full bg-emerald-50 px-3 py-1 font-semibold text-emerald-900 hover:bg-emerald-100"
          >
            {t("agenda")} ({count})
          </Link>
          <button
            type="button"
            data-testid="share-search"
            onClick={() => {
              void onShare();
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-slate-700 hover:bg-slate-50"
          >
            {copied ? t("copied") : t("share")}
          </button>
        </nav>
      </div>
    </header>
  );
}
