import { useQuery } from "@tanstack/react-query";
import { LockKeyhole, LockKeyholeOpen } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router";

import { isRefused, type Api } from "../../api/client.ts";
import { t } from "../../i18n/catalog.ts";
import { operatorKey } from "../../session.ts";
import { OperatorAccess } from "../OperatorAccess.tsx";
import { QUIET_BUTTON } from "../styles.ts";
import { useOperator } from "../useOperator.ts";

const PANEL_ID = "operator-menu";

/** The padlock of the header. It takes the key on any page, and the page stays as it is. */
export function OperatorMenu({ api }: { api: Api }) {
  const operator = useOperator();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement | null>(null);
  // The session that was there when the panel opened. A newer one that works closes the panel.
  const before = useRef(operator.session);
  const unlocked = operator.key !== "";
  const check = useQuery({
    queryKey: operatorKey(operator.session, "capabilities"),
    queryFn: () => api.capabilities(operator.key),
    enabled: open && unlocked,
  });

  function close() {
    setOpen(false);
    button.current?.focus();
  }

  useEffect(() => setOpen(false), [pathname]);

  useEffect(() => {
    if (open && check.isSuccess && operator.session !== before.current) {
      setOpen(false);
      button.current?.focus();
    }
  }, [open, check.isSuccess, operator.session]);

  const Icon = unlocked ? LockKeyholeOpen : LockKeyhole;
  const label = unlocked ? `${t("operatorMode")}: ${t("operatorOn")}` : t("operatorMode");
  return (
    <div
      className="sm:relative"
      onKeyDown={(event) => {
        if (open && event.key === "Escape") {
          close();
        }
      }}
    >
      <button
        ref={button}
        type="button"
        data-testid="operator-mode"
        aria-label={label}
        title={label}
        aria-expanded={open}
        aria-controls={PANEL_ID}
        onClick={() => {
          before.current = operator.session;
          setOpen(!open);
        }}
        className={`inline-flex size-11 items-center justify-center rounded-lg border bg-surface hover:bg-muted ${unlocked ? "border-accent text-link" : "border-edge text-ink"}`}
      >
        <Icon aria-hidden="true" className="size-5" />
      </button>
      <section
        id={PANEL_ID}
        hidden={!open}
        aria-label={t("operatorMode")}
        className="absolute top-full right-0 z-40 mt-2 w-96 space-y-3 rounded-xl border border-edge bg-surface p-4 shadow-lg max-sm:inset-x-4 max-sm:w-auto"
      >
        {open ? (
          <>
            <p className="text-sm text-soft">{t("operatorHelp")}</p>
            <OperatorAccess
              operator={operator}
              refused={isRefused(check.error)}
              testId="mode-refused"
            />
            {unlocked ? (
              <Link to="/ops" data-testid="open-console" className={QUIET_BUTTON}>
                {t("openConsole")}
              </Link>
            ) : null}
          </>
        ) : null}
      </section>
    </div>
  );
}
