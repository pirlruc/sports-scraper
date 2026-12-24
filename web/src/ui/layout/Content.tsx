import { useEffect, useRef, type ReactNode } from "react";
import { useLocation, useNavigationType } from "react-router";

import { t } from "../../i18n/catalog.ts";
import { MAIN_BUTTON } from "../styles.ts";

const CONTENT_ID = "content";

/** The first stop of the keyboard, shown only while it has the focus. */
export function SkipLink() {
  return (
    <a
      href={`#${CONTENT_ID}`}
      data-testid="skip-link"
      onClick={(event) => {
        // The address holds the filters, so it must not change here.
        event.preventDefault();
        document.getElementById(CONTENT_ID)?.focus();
      }}
      className={`${MAIN_BUTTON} fixed top-2 left-2 z-50 not-focus:sr-only`}
    >
      {t("skipToContent")}
    </a>
  );
}

/** A followed link opens its page at the top. Going back keeps the place the browser remembers. */
export function Content({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  const moved = useNavigationType();
  const element = useRef<HTMLDivElement | null>(null);
  const last = useRef(pathname);

  useEffect(() => {
    if (last.current === pathname) {
      return;
    }
    last.current = pathname;
    if (moved !== "POP") {
      window.scrollTo(0, 0);
      element.current?.focus({ preventScroll: true });
    }
  }, [pathname, moved]);

  // As tall as the screen, so the footer does not jump into view and out again during a load.
  return (
    <div id={CONTENT_ID} ref={element} tabIndex={-1} className="min-h-dvh outline-none">
      {children}
    </div>
  );
}
