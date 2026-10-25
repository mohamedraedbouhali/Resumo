import { useRef, useState, type DragEvent } from "react";
import { CloudUpload, FileText, RefreshCw, X } from "lucide-react";
import { bytes, cn } from "../lib/format";
import { t } from "../i18n";

const ACCEPT = [".pdf", ".docx", ".txt", ".md"];
const MAX = 10 * 1024 * 1024;

export function Dropzone({ code, label, file, onFile, disabled }: {
  code: string; label: string; file: File | null; onFile: (f: File | null) => void; disabled?: boolean;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pick = (f: File | undefined) => {
    if (!f) return;
    const ext = f.name.slice(f.name.lastIndexOf(".")).toLowerCase();
    if (!ACCEPT.includes(ext)) return setError(t("Use a PDF, DOCX or TXT file."));
    if (f.size > MAX) return setError(t("The file is larger than 10 MB."));
    setError(null);
    onFile(f);
  };
  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    if (!disabled) pick(e.dataTransfer.files[0]);
  };

  return (
    <div>
      <input ref={input} type="file" accept={ACCEPT.join(",")} className="hidden" onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ""; }} />
      {file ? (
        <div className="flex items-center gap-4 rounded-2xl border border-line bg-surface p-4 shadow-xs">
          <div className="relative grid size-12 shrink-0 place-items-center rounded-xl bg-brand-soft text-brand-ink">
            <FileText className="size-6" />
            <span className="absolute -end-1.5 -bottom-1.5 rounded-md bg-surface px-1 text-[0.65rem] font-bold ring-1 ring-line">{code}</span>
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-xs font-medium text-faint">{label}</p>
            <p className="truncate text-sm font-semibold text-fg">{file.name}</p>
            <p className="text-xs text-muted">{bytes(file.size)} · {file.name.split(".").pop()?.toUpperCase()}</p>
          </div>
          <div className="flex shrink-0 gap-1">
            <button disabled={disabled} onClick={() => input.current?.click()} className="rounded-lg p-2 text-faint hover:bg-subtle hover:text-fg disabled:opacity-50" title={t("Replace")}>
              <RefreshCw className="size-4" />
            </button>
            <button disabled={disabled} onClick={() => onFile(null)} className="rounded-lg p-2 text-faint hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50 dark:hover:bg-rose-500/10" title={t("Remove")}>
              <X className="size-4" />
            </button>
          </div>
        </div>
      ) : (
        <button
          type="button"
          disabled={disabled}
          onClick={() => input.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setOver(true); }}
          onDragLeave={() => setOver(false)}
          onDrop={onDrop}
          className={cn(
            "group flex w-full flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-9 text-center transition-colors",
            over ? "border-brand bg-brand-soft" : "border-line bg-subtle/50 hover:border-brand/50 hover:bg-brand-soft/50",
            disabled && "cursor-not-allowed opacity-60",
          )}
        >
          <div className="grid size-11 place-items-center rounded-xl bg-surface text-brand-ink shadow-xs ring-1 ring-line transition-transform group-hover:-translate-y-0.5">
            <CloudUpload className="size-5" />
          </div>
          <p className="mt-3 text-sm font-semibold text-fg">
            {label} <span className="ms-1 rounded bg-surface px-1.5 py-0.5 text-[0.65rem] font-bold text-muted ring-1 ring-line">{code}</span>
          </p>
          <p className="mt-1 text-sm text-muted">
            <span className="font-medium text-brand-ink">{t("Choose a file")}</span> {t("or drag it here")}
          </p>
          <p className="mt-0.5 text-xs text-faint">{t("PDF, DOCX or TXT · up to 10 MB")}</p>
        </button>
      )}
      {error && <p className="mt-2 text-sm text-rose-600 dark:text-rose-400">{error}</p>}
    </div>
  );
}
