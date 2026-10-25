import type { ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import { cn } from "../lib/format";

export interface TabDef {
  id: string;
  label: ReactNode;
  count?: number | string;
}

/** Tab state lives in ?tab= so a tab can be linked and survives a reload. */
export function useTab(tabs: TabDef[], fallback = tabs[0]?.id) {
  const [params, setParams] = useSearchParams();
  const current = tabs.some((t) => t.id === params.get("tab")) ? (params.get("tab") as string) : fallback;
  const set = (id: string) =>
    setParams((p) => {
      const next = new URLSearchParams(p);
      next.set("tab", id);
      return next;
    }, { replace: true });
  return [current, set] as const;
}

export function Tabs({ tabs, value, onChange, className }: { tabs: TabDef[]; value: string; onChange: (id: string) => void; className?: string }) {
  return (
    <div className={cn("-mx-1 overflow-x-auto border-b border-line", className)}>
      <nav className="flex min-w-max gap-1 px-1" role="tablist">
        {tabs.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={value === t.id}
            onClick={() => onChange(t.id)}
            className={cn(
              "relative inline-flex items-center gap-2 px-3 py-2.5 text-sm font-medium transition-colors",
              value === t.id ? "text-fg" : "text-muted hover:text-fg",
            )}
          >
            {t.label}
            {t.count !== undefined && (
              <span className={cn("rounded-full px-1.5 text-xs", value === t.id ? "bg-brand-soft text-brand-ink" : "bg-subtle text-faint")}>{t.count}</span>
            )}
            {value === t.id && <span className="absolute inset-x-2 -bottom-px h-0.5 rounded-full bg-brand" />}
          </button>
        ))}
      </nav>
    </div>
  );
}
