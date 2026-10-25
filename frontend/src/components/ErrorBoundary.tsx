import { Component, type ErrorInfo, type ReactNode } from "react";
import { t } from "../i18n";

/** Shows a readable error instead of a blank page if a screen crashes. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Resumo crashed:", error, info.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="flex min-h-screen items-center justify-center bg-canvas p-6">
        <div className="w-full max-w-lg rounded-2xl border border-line bg-surface p-8 shadow-xs">
          <img src="/logo-mark.png" alt="" className="size-12" />
          <h1 className="mt-4 text-xl font-semibold text-fg">{t("Something went wrong")}</h1>
          <p className="mt-2 text-sm text-muted">{t("This screen hit an unexpected error. Reloading usually fixes it.")}</p>
          <pre className="mt-4 max-h-40 overflow-auto rounded-lg bg-subtle p-3 font-mono text-xs whitespace-pre-wrap text-rose-600 dark:text-rose-400">
            {this.state.error.message}
          </pre>
          <div className="mt-6 flex gap-2">
            <button onClick={() => window.location.reload()} className="h-9.5 rounded-lg bg-brand px-4 text-sm font-medium text-white hover:bg-brand-hover">
              {t("Reload")}
            </button>
            <button onClick={() => { window.location.href = "/"; }} className="h-9.5 rounded-lg border border-line px-4 text-sm font-medium text-fg hover:bg-subtle">
              {t("Go to the dashboard")}
            </button>
          </div>
        </div>
      </div>
    );
  }
}
