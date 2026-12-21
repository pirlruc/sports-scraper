import { useEffect, useRef } from "react";

const DELAY_MS = 250;

/** Return a pair: `later` waits until the value settles, `now` sends it at once. */
export function useDebounced(send: (value: string) => void): {
  later: (value: string) => void;
  now: (value: string) => void;
} {
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const latest = useRef(send);
  useEffect(() => {
    latest.current = send;
  }, [send]);
  useEffect(() => () => clearTimeout(timer.current), []);
  return {
    later(value) {
      clearTimeout(timer.current);
      const { pathname } = window.location;
      timer.current = setTimeout(() => {
        // The address changes before the next page is drawn. A late filter would undo that step.
        if (window.location.pathname === pathname) {
          latest.current(value);
        }
      }, DELAY_MS);
    },
    now(value) {
      clearTimeout(timer.current);
      latest.current(value);
    },
  };
}
