import { useEffect, useRef, useState } from "react";
import { Check, Globe } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import { cn } from "../lib/format";
import { LANGS, t, useI18n, type Lang } from "../i18n";

/** English / Français / العربية. Saved on this device, and in the account when signed in. */
export function LanguageSwitcher({ className }: { className?: string }) {
  const { lang, setLang } = useI18n();
  const { user, updateUser } = useAuth();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const outside = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", outside);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", outside); document.removeEventListener("keydown", esc); };
  }, [open]);

  const choose = (code: Lang) => {
    setOpen(false);
    if (code === lang) return;
    if (user) {
      updateUser({ ...user, language: code });
      api.updateAccount({ language: code }).catch(() => null);
    }
    setLang(code);
  };
  const currentShort = LANGS.find((l) => l.code === lang)?.short ?? "EN";

  return (
    <div ref={box} className={cn("relative", className)}>
      <button type="button" onClick={() => setOpen((o) => !o)} aria-label={t("Language")} aria-expanded={open} title={t("Language")}
        className="inline-flex h-9 items-center gap-1.5 rounded-lg px-2 text-sm font-medium text-muted transition-colors hover:bg-subtle hover:text-fg">
        <Globe className="size-4.5" />
        <span className="text-xs font-semibold">{currentShort}</span>
      </button>
      {open && (
        <div role="menu" className="absolute end-0 z-50 mt-2 w-44 animate-slide-up rounded-xl border border-line bg-surface p-1.5 shadow-lg shadow-black/10">
          {LANGS.map((l) => (
            <button key={l.code} role="menuitemradio" aria-checked={l.code === lang} onClick={() => choose(l.code)}
              dir={l.code === "ar" ? "rtl" : "ltr"}
              className={cn("flex w-full items-center justify-between gap-2 rounded-lg px-3 py-2 text-sm hover:bg-subtle",
                l.code === lang ? "font-semibold text-fg" : "text-muted")}>
              <span>{l.label}</span>
              {l.code === lang && <Check className="size-4 text-brand" />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
