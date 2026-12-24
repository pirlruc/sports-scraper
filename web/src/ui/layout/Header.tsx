import { Activity, Bookmark, CalendarClock, CirclePlus, type LucideIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, useLocation } from "react-router";

import type { Api } from "../../api/client.ts";
import { readFavorites } from "../../favorites.ts";
import { t } from "../../i18n/catalog.ts";
import { browserStorage } from "../../storage.ts";
import { ShareButton } from "../ShareButton.tsx";
import { OperatorMenu } from "./OperatorMenu.tsx";
import { ThemeToggle } from "./ThemeToggle.tsx";

function storedCount(): number {
  return readFavorites(browserStorage()).length;
}

function NavItem({
  to,
  testId,
  icon: Icon,
  label,
  count,
}: {
  to: string;
  testId: string;
  icon: LucideIcon;
  label: string;
  count?: number;
}) {
  return (
    <NavLink
      to={to}
      data-testid={testId}
      className="relative inline-flex min-h-11 items-center gap-2 rounded-lg px-3 text-soft max-sm:flex-1 max-sm:flex-col max-sm:justify-center max-sm:gap-0.5 max-sm:px-0.5 max-sm:text-[0.6875rem] max-sm:text-center max-sm:leading-tight hover:bg-strong hover:text-ink aria-[current=page]:bg-strong aria-[current=page]:text-ink"
    >
      <Icon aria-hidden="true" className="size-4 shrink-0" />
      <span>{label}</span>
      {count === undefined ? null : (
        <span className="rounded-full bg-accent-soft px-2 text-xs font-semibold text-link tabular-nums max-sm:absolute max-sm:top-0 max-sm:left-1/2 max-sm:ml-2 max-sm:px-1.5 max-sm:text-[0.6875rem]">
          {count}
        </span>
      )}
    </NavLink>
  );
}

export function Header({ api }: { api: Api }) {
  const [count, setCount] = useState(storedCount);
  const location = useLocation();

  useEffect(() => {
    const update = () => setCount(storedCount());
    window.addEventListener("favoritas", update);
    return () => window.removeEventListener("favoritas", update);
  }, []);

  // The races and the deadlines read the same filters, so they travel between the two pages.
  const shared = ["/", "/prazos", "/calendar"].includes(location.pathname) ? location.search : "";
  return (
    <header className="sticky top-0 z-30 border-b border-line bg-surface/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-x-2 gap-y-1 px-4 py-2">
        <NavLink
          to={`/${shared}`}
          end
          data-testid="nav-explorer"
          className="inline-flex min-h-11 items-center gap-2 text-lg font-bold tracking-tight max-sm:text-base text-ink hover:text-link"
        >
          <img src="/icon.svg" alt="" width="28" height="28" className="size-7" />
          {t("title")}
        </NavLink>
        <nav
          aria-label={t("mainMenu")}
          className="flex items-center gap-1 text-sm font-medium max-lg:order-3 max-lg:w-full lg:ml-auto"
        >
          <NavItem
            to={`/prazos${shared}`}
            testId="nav-calendar"
            icon={CalendarClock}
            label={t("calendar")}
          />
          <NavItem to="/submit" testId="nav-submit" icon={CirclePlus} label={t("submit")} />
          <NavItem to="/ops" testId="nav-ops" icon={Activity} label={t("ops")} />
          <NavItem
            to="/agenda"
            testId="agenda-count"
            icon={Bookmark}
            label={t("agenda")}
            count={count}
          />
        </nav>
        <div className="flex items-center gap-1 max-lg:order-2">
          <ShareButton testId="share-search" compact />
          <ThemeToggle />
          <OperatorMenu api={api} />
        </div>
      </div>
    </header>
  );
}
