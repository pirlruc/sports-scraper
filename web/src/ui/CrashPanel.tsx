import { Component, type ReactNode } from "react";

import { t } from "../i18n/catalog.ts";
import { ErrorPanel } from "./States.tsx";

type Props = { children: ReactNode; reload?: () => void };

/** A page that fails shows a message and a way out instead of a blank screen. */
export class CrashPanel extends Component<Props, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) {
      return this.props.children;
    }
    const reload = this.props.reload ?? (() => window.location.reload());
    return <ErrorPanel testId="crash" text={t("crashed")} onRetry={reload} />;
  }
}
