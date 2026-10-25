import { useEffect, useRef, useState } from "react";
import { ChevronDown, Download, FileArchive, FileText, FileType, Mail } from "lucide-react";
import { downloadUrl, exportUrl } from "../lib/api";
import type { Application } from "../lib/types";
import { cn } from "../lib/format";
import { buttonClass } from "./ui";
import { t } from "../i18n";

/** "Export" dropdown: the CV and the letter as PDF or Word, or everything in one ZIP. */
export function ExportMenu({ app, className }: { app: Application; className?: string }) {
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
  if (!app.cv || !app.letter) return null;

  const groups = [
    { title: "CV", icon: <FileText className="size-4" />, items: [
      { label: "PDF", hint: t("to send"), href: downloadUrl(app.cv.pdf) },
      { label: "Word (.docx)", hint: t("to edit"), href: exportUrl.docx(app.slug, "cv") },
    ] },
    { title: t("Motivation letter"), icon: <Mail className="size-4" />, items: [
      { label: "PDF", hint: t("to send"), href: downloadUrl(app.letter.pdf) },
      { label: "Word (.docx)", hint: t("to edit"), href: exportUrl.docx(app.slug, "letter") },
    ] },
  ];
  const row = "flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm text-fg hover:bg-subtle";
  return (
    <div ref={box} className={cn("relative", className)}>
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-haspopup="menu"
        className={buttonClass("primary", "md", "w-full")}>
        <Download className="size-4" /> {t("Export")} <ChevronDown className={cn("size-3.5 transition-transform", open && "rotate-180")} />
      </button>
      {open && (
        <div role="menu" className="absolute start-0 z-50 mt-2 w-72 lg:end-0 lg:start-auto animate-slide-up rounded-xl border border-line bg-surface p-1.5 shadow-lg shadow-black/10">
          {groups.map((g) => (
            <div key={g.title} className="pb-1">
              <p className="flex items-center gap-2 px-3 pt-2 pb-1 text-xs font-semibold tracking-wide text-faint uppercase">{g.icon}{g.title}</p>
              {g.items.map((it) => (
                <a key={it.href} role="menuitem" href={it.href} onClick={() => setOpen(false)} className={row}>
                  <FileType className="size-4 text-faint" />
                  <span className="flex-1">{it.label}</span>
                  <span className="text-xs text-faint">{it.hint}</span>
                </a>
              ))}
            </div>
          ))}
          <div className="my-1 h-px bg-line" />
          <a role="menuitem" href={exportUrl.zip(app.slug)} onClick={() => setOpen(false)} className={cn(row, "font-medium")}>
            <FileArchive className="size-4 text-brand" />
            <span className="flex-1">{t("Everything (.zip)")}</span>
            <span className="text-xs text-faint">{t("PDF + Word + text")}</span>
          </a>
        </div>
      )}
    </div>
  );
}
