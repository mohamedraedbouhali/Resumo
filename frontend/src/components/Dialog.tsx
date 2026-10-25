import { useEffect, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";
import { cn } from "../lib/format";
import { t } from "../i18n";

export function Dialog({ open, onClose, title, description, icon, children, footer, size = "md" }: {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  description?: ReactNode;
  icon?: ReactNode;
  children?: ReactNode;
  footer?: ReactNode;
  size?: "sm" | "md" | "lg";
}) {
  const panel = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const t = setTimeout(() => panel.current?.querySelector<HTMLElement>("input, textarea, button[data-autofocus]")?.focus(), 30);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = prev;
      clearTimeout(t);
    };
  }, [open, onClose]);

  if (!open) return null;
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end justify-center p-4 sm:items-center">
      <div className="absolute inset-0 animate-fade-in bg-slate-950/50 backdrop-blur-[2px]" onClick={onClose} />
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        className={cn(
          "relative flex max-h-[calc(100dvh-2rem)] w-full animate-slide-up flex-col rounded-2xl border border-line bg-surface shadow-2xl shadow-black/20",
          { sm: "max-w-sm", md: "max-w-lg", lg: "max-w-2xl" }[size],
        )}
      >
        <div className="flex shrink-0 items-start gap-3 px-6 pt-6">
          {icon && <div className="grid size-10 shrink-0 place-items-center rounded-xl bg-brand-soft text-brand-ink">{icon}</div>}
          <div className="min-w-0 flex-1">
            <h2 className="text-lg font-semibold tracking-tight text-fg">{title}</h2>
            {description && <p className="mt-1 text-sm text-muted">{description}</p>}
          </div>
          <button onClick={onClose} className="-mt-1 -me-2 rounded-lg p-1.5 text-faint hover:bg-subtle hover:text-fg" aria-label={t("Close")}>
            <X className="size-4.5" />
          </button>
        </div>
        {children && <div className="min-h-0 overflow-y-auto px-6 pt-5 pb-1">{children}</div>}
        {footer && <div className="mt-5 flex shrink-0 flex-wrap items-center justify-end gap-2 rounded-b-2xl border-t border-line bg-subtle/60 px-6 py-4">{footer}</div>}
      </div>
    </div>,
    document.body,
  );
}
