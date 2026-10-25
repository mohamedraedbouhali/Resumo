import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Link } from "react-router-dom";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import { cn } from "../lib/format";
import { t as tr } from "../i18n";

type Kind = "success" | "error" | "info";
interface ToastItem {
  id: number;
  kind: Kind;
  title: string;
  description?: string;
  action?: { label: string; to: string };
}
type Push = (t: Omit<ToastItem, "id">) => void;

const ToastCtx = createContext<Push>(() => {});
export const useToast = () => useContext(ToastCtx);

const ICON: Record<Kind, ReactNode> = {
  success: <CheckCircle2 className="size-5 text-emerald-500" />,
  error: <AlertCircle className="size-5 text-rose-500" />,
  info: <Info className="size-5 text-brand" />,
};

let nextId = 1;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const dismiss = useCallback((id: number) => setItems((xs) => xs.filter((x) => x.id !== id)), []);
  const push = useCallback<Push>((t) => {
    const id = nextId++;
    setItems((xs) => [...xs.slice(-3), { ...t, id }]);
    setTimeout(() => dismiss(id), t.action ? 9000 : 4500);
  }, [dismiss]);

  return (
    <ToastCtx.Provider value={push}>
      {children}
      {createPortal(
        <div className="pointer-events-none fixed end-4 bottom-4 z-[60] flex w-[min(24rem,calc(100vw-2rem))] flex-col gap-2">
          {items.map((t) => (
            <div key={t.id} className="pointer-events-auto flex animate-slide-up gap-3 rounded-xl border border-line bg-surface p-4 shadow-lg shadow-black/10">
              <div className="shrink-0">{ICON[t.kind]}</div>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-fg">{t.title}</p>
                {t.description && <p className={cn("mt-0.5 text-sm text-muted", t.kind === "error" && "break-words")}>{t.description}</p>}
                {t.action && (
                  <Link to={t.action.to} onClick={() => dismiss(t.id)} className="mt-2 inline-block text-sm font-semibold text-brand-ink hover:underline">
                    {t.action.label} →
                  </Link>
                )}
              </div>
              <button onClick={() => dismiss(t.id)} className="-mt-1 -me-1 h-fit rounded-md p-1 text-faint hover:bg-subtle hover:text-fg" aria-label={tr("Dismiss")}>
                <X className="size-4" />
              </button>
            </div>
          ))}
        </div>,
        document.body,
      )}
    </ToastCtx.Provider>
  );
}
