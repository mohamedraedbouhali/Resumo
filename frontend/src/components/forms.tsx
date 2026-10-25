import { useState, type ComponentProps, type KeyboardEvent, type ReactNode } from "react";
import { Check, Eye, EyeOff, Plus, X } from "lucide-react";
import { cn, monthLabel } from "../lib/format";
import { t } from "../i18n";

const FIELD =
  "w-full rounded-lg border border-line bg-surface px-3 text-sm text-fg shadow-xs placeholder:text-faint " +
  "transition-colors focus:border-brand focus:outline-none focus:ring-4 focus:ring-brand/12 disabled:opacity-60";

export function Field({ label, hint, children, className, htmlFor }: {
  label?: ReactNode; hint?: ReactNode; children: ReactNode; className?: string; htmlFor?: string;
}) {
  return (
    <div className={cn("space-y-1.5", className)}>
      {label && (
        <label htmlFor={htmlFor} className="block text-sm font-medium text-fg">
          {label}
        </label>
      )}
      {children}
      {hint && <p className="text-xs leading-relaxed text-faint">{hint}</p>}
    </div>
  );
}

export function Input({ className, ...rest }: ComponentProps<"input">) {
  return <input className={cn(FIELD, "h-9.5", className)} {...rest} />;
}

export function Textarea({ className, ...rest }: ComponentProps<"textarea">) {
  return <textarea className={cn(FIELD, "py-2.5 leading-relaxed", className)} {...rest} />;
}

export function Select({ className, children, ...rest }: ComponentProps<"select">) {
  return (
    <select className={cn(FIELD, "h-9.5 pe-8", className)} {...rest}>
      {children}
    </select>
  );
}

export function Switch({ checked, onChange, label, description }: {
  checked: boolean; onChange: (v: boolean) => void; label: ReactNode; description?: ReactNode;
}) {
  return (
    <label className="flex cursor-pointer items-start gap-3">
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        className={cn(
          "relative mt-0.5 inline-flex h-5 w-9 shrink-0 rounded-full transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand",
          checked ? "bg-brand" : "bg-line-strong",
        )}
      >
        <span className={cn("absolute top-0.5 start-0.5 size-4 rounded-full bg-white shadow transition-transform", checked && "translate-x-4 rtl:-translate-x-4")} />
      </button>
      <span>
        <span className="block text-sm font-medium text-fg">{label}</span>
        {description && <span className="block text-xs text-faint">{description}</span>}
      </span>
    </label>
  );
}

export function Segmented<T extends string>({ value, onChange, options, className, full }: {
  value: T; onChange: (v: T) => void; options: Array<{ value: T; label: ReactNode }>; className?: string;
  /** stretch to the container width, options sharing it equally */
  full?: boolean;
}) {
  return (
    <div className={cn(full ? "flex w-full" : "inline-flex", "rounded-lg border border-line bg-subtle p-0.5", className)}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          onClick={() => onChange(o.value)}
          className={cn(
            "inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-colors",
            full && "flex-1 justify-center",
            value === o.value ? "bg-surface text-fg shadow-xs ring-1 ring-line" : "text-muted hover:text-fg",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** Chips + an input: Enter or comma adds, Backspace on empty removes the last. */
export function TagInput({ value, onChange, placeholder, format }: {
  value: string[]; onChange: (v: string[]) => void; placeholder?: string; format?: (v: string) => string;
}) {
  const [draft, setDraft] = useState("");
  const add = (raw: string) => {
    const parts = raw.split(",").map((s) => s.trim()).filter(Boolean);
    if (parts.length) onChange([...value, ...parts.filter((p) => !value.includes(p))]);
    setDraft("");
  };
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" || e.key === ",") {
      e.preventDefault();
      add(draft);
    } else if (e.key === "Backspace" && !draft && value.length) {
      onChange(value.slice(0, -1));
    }
  };
  return (
    <div className={cn(FIELD, "flex min-h-9.5 flex-wrap items-center gap-1.5 px-2 py-1.5 focus-within:border-brand focus-within:ring-4 focus-within:ring-brand/12")}>
      {value.map((v) => (
        <span key={v} className="inline-flex items-center gap-1 rounded-md bg-subtle py-0.5 pe-1 ps-2 text-xs font-medium text-fg ring-1 ring-line">
          {format ? format(v) : v}
          <button type="button" onClick={() => onChange(value.filter((x) => x !== v))} className="rounded p-0.5 text-faint hover:bg-line hover:text-fg" aria-label={t("Remove {item}", { item: v })}>
            <X className="size-3" />
          </button>
        </span>
      ))}
      <input
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={onKey}
        onBlur={() => draft && add(draft)}
        placeholder={value.length ? "" : placeholder}
        className="min-w-[8rem] flex-1 bg-transparent px-1 py-0.5 text-sm outline-none placeholder:text-faint"
      />
    </div>
  );
}

/** Month chips (YYYY-MM) with a native month picker. */
export function MonthTags({ value, onChange }: { value: string[]; onChange: (v: string[]) => void }) {
  const [draft, setDraft] = useState("");
  const add = () => {
    if (/^\d{4}-\d{2}$/.test(draft) && !value.includes(draft)) onChange([...value, draft].sort());
    setDraft("");
  };
  return (
    <div className="space-y-2">
      <div className="flex gap-2">
        <Input type="month" value={draft} onChange={(e) => setDraft(e.target.value)} className="max-w-[12rem]" />
        <button type="button" onClick={add} disabled={!draft} className="inline-flex h-9.5 items-center gap-1 rounded-lg border border-line bg-surface px-3 text-sm font-medium text-fg hover:bg-subtle disabled:opacity-50">
          <Plus className="size-4" /> {t("Add")}
        </button>
      </div>
      {value.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {value.map((m) => (
            <span key={m} className="inline-flex items-center gap-1 rounded-md bg-brand-soft py-0.5 pe-1 ps-2 text-xs font-medium text-brand-ink">
              {monthLabel(m)}
              <button type="button" onClick={() => onChange(value.filter((x) => x !== m))} className="rounded p-0.5 hover:bg-brand/15" aria-label={t("Remove {item}", { item: m })}>
                <X className="size-3" />
              </button>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- password */
export function PasswordInput({ value, onChange, autoComplete, id, className, placeholder }: {
  value: string; onChange: (v: string) => void; autoComplete: string; id: string; className?: string; placeholder?: string;
}) {
  const [show, setShow] = useState(false);
  return (
    <div className="relative">
      <Input id={id} type={show ? "text" : "password"} value={value} onChange={(e) => onChange(e.target.value)}
        autoComplete={autoComplete} required placeholder={placeholder} className={cn("h-10.5 pe-10", className)} />
      <button type="button" onClick={() => setShow((s) => !s)} className="absolute inset-y-0 end-0 grid w-10 place-items-center text-faint hover:text-fg"
        aria-label={show ? t("Hide password") : t("Show password")}>
        {show ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
      </button>
    </div>
  );
}

/** Same rules as the server (backend/auth.py _check_password). */
export const PASSWORD_RULES = [
  { label: "8+ characters", test: (p: string) => p.length >= 8 },
  { label: "Letters and a number or symbol", test: (p: string) => /[a-zA-Z]/.test(p) && /[^a-zA-Z]/.test(p) },
];

export const passwordOk = (p: string) => PASSWORD_RULES.every((r) => r.test(p));

export function PasswordRules({ password }: { password: string }) {
  return (
    <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1">
      {PASSWORD_RULES.map((r) => {
        const ok = r.test(password);
        return (
          <li key={r.label} className={cn("flex items-center gap-1.5 text-xs", ok ? "text-emerald-600 dark:text-emerald-400" : "text-faint")}>
            <span className={cn("grid size-4 place-items-center rounded-full", ok ? "bg-emerald-500 text-white" : "bg-subtle ring-1 ring-line")}>
              {ok && <Check className="size-3" />}
            </span>
            {t(r.label)}
          </li>
        );
      })}
    </ul>
  );
}
