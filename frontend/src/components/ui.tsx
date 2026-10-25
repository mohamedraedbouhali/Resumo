import type { ComponentProps, ReactNode } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, AlertTriangle, CheckCircle2, Info, Loader2 } from "lucide-react";
import { cn, type Tone } from "../lib/format";
import { t } from "../i18n";

/* ------------------------------------------------------------------ Button */
type Variant = "primary" | "secondary" | "ghost" | "danger" | "soft";
type Size = "xs" | "sm" | "md" | "lg";

const VARIANT: Record<Variant, string> = {
  primary:
    "bg-brand text-white shadow-sm shadow-brand/20 hover:bg-brand-hover focus-visible:outline-brand disabled:hover:bg-brand",
  secondary:
    "bg-surface text-fg border border-line shadow-xs hover:bg-subtle hover:border-line-strong focus-visible:outline-brand",
  ghost: "text-muted hover:text-fg hover:bg-subtle focus-visible:outline-brand",
  soft: "bg-brand-soft text-brand-ink hover:bg-brand/15 focus-visible:outline-brand",
  danger: "bg-rose-600 text-white shadow-sm hover:bg-rose-700 focus-visible:outline-rose-600",
};
const SIZE: Record<Size, string> = {
  xs: "h-7 px-2 text-xs gap-1 rounded-md",
  sm: "h-8 px-3 text-sm gap-1.5 rounded-lg",
  md: "h-9.5 px-4 text-sm gap-2 rounded-lg",
  lg: "h-11 px-5 text-[0.95rem] gap-2 rounded-xl",
};

type ButtonBase = { variant?: Variant; size?: Size; loading?: boolean; icon?: ReactNode; className?: string; children?: ReactNode };

export function buttonClass(variant: Variant = "secondary", size: Size = "md", className?: string) {
  return cn(
    "inline-flex items-center justify-center font-medium whitespace-nowrap transition-colors select-none",
    "focus-visible:outline-2 focus-visible:outline-offset-2 disabled:opacity-50 disabled:cursor-not-allowed",
    VARIANT[variant],
    SIZE[size],
    className,
  );
}

export function Button({ variant, size, loading, icon, className, children, disabled, ...rest }: ButtonBase & ComponentProps<"button">) {
  return (
    <button type="button" className={buttonClass(variant, size, className)} disabled={disabled || loading} {...rest}>
      {loading ? <Loader2 className="size-4 animate-spin" /> : icon}
      {children}
    </button>
  );
}

export function ButtonLink({ to, variant, size, icon, className, children }: ButtonBase & { to: string }) {
  return (
    <Link to={to} className={buttonClass(variant, size, className)}>
      {icon}
      {children}
    </Link>
  );
}

export function ButtonA({ variant, size, icon, className, children, ...rest }: ButtonBase & ComponentProps<"a">) {
  return (
    <a className={buttonClass(variant, size, className)} {...rest}>
      {icon}
      {children}
    </a>
  );
}

/* -------------------------------------------------------------------- Card */
export function Card({ className, children, ...rest }: ComponentProps<"div">) {
  return (
    <div className={cn("rounded-2xl border border-line bg-surface shadow-xs", className)} {...rest}>
      {children}
    </div>
  );
}

export function CardHeader({ title, description, actions, icon, className }: {
  title: ReactNode; description?: ReactNode; actions?: ReactNode; icon?: ReactNode; className?: string;
}) {
  return (
    <div className={cn("flex items-start justify-between gap-4 px-5 pt-5 sm:px-6", className)}>
      <div className="flex min-w-0 items-start gap-3">
        {icon && <div className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg bg-brand-soft text-brand-ink">{icon}</div>}
        <div className="min-w-0">
          <h3 className="text-[0.95rem] font-semibold tracking-tight text-fg">{title}</h3>
          {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
        </div>
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  );
}

export function CardBody({ className, children }: { className?: string; children: ReactNode }) {
  return <div className={cn("px-5 py-5 sm:px-6", className)}>{children}</div>;
}

/* ------------------------------------------------------------------- Badge */
const BADGE: Record<Tone, string> = {
  neutral: "bg-subtle text-muted ring-line",
  brand: "bg-brand-soft text-brand-ink ring-brand/20",
  success: "bg-emerald-50 text-emerald-700 ring-emerald-600/15 dark:bg-emerald-500/10 dark:text-emerald-400 dark:ring-emerald-400/20",
  warning: "bg-amber-50 text-amber-700 ring-amber-600/15 dark:bg-amber-500/10 dark:text-amber-400 dark:ring-amber-400/20",
  danger: "bg-rose-50 text-rose-700 ring-rose-600/15 dark:bg-rose-500/10 dark:text-rose-400 dark:ring-rose-400/20",
  info: "bg-sky-50 text-sky-700 ring-sky-600/15 dark:bg-sky-500/10 dark:text-sky-400 dark:ring-sky-400/20",
};

export function Badge({ tone = "neutral", icon, children, className }: { tone?: Tone; icon?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset whitespace-nowrap", BADGE[tone], className)}>
      {icon}
      {children}
    </span>
  );
}

export function Dot({ tone = "neutral", pulse }: { tone?: Tone; pulse?: boolean }) {
  const color = { neutral: "bg-faint", brand: "bg-brand", success: "bg-emerald-500", warning: "bg-amber-500", danger: "bg-rose-500", info: "bg-sky-500" }[tone];
  return (
    <span className="relative inline-flex size-2">
      {pulse && <span className={cn("absolute inline-flex size-full animate-ping rounded-full opacity-60", color)} />}
      <span className={cn("relative inline-flex size-2 rounded-full", color)} />
    </span>
  );
}

/* ------------------------------------------------------------------- Alert */
const ALERT: Record<Exclude<Tone, "neutral" | "brand">, { box: string; icon: ReactNode }> = {
  info: { box: "border-sky-200 bg-sky-50/70 text-sky-900 dark:border-sky-500/20 dark:bg-sky-500/5 dark:text-sky-200", icon: <Info className="size-4.5 text-sky-600 dark:text-sky-400" /> },
  success: { box: "border-emerald-200 bg-emerald-50/70 text-emerald-900 dark:border-emerald-500/20 dark:bg-emerald-500/5 dark:text-emerald-200", icon: <CheckCircle2 className="size-4.5 text-emerald-600 dark:text-emerald-400" /> },
  warning: { box: "border-amber-200 bg-amber-50/70 text-amber-900 dark:border-amber-500/20 dark:bg-amber-500/5 dark:text-amber-200", icon: <AlertTriangle className="size-4.5 text-amber-600 dark:text-amber-400" /> },
  danger: { box: "border-rose-200 bg-rose-50/70 text-rose-900 dark:border-rose-500/20 dark:bg-rose-500/5 dark:text-rose-200", icon: <AlertCircle className="size-4.5 text-rose-600 dark:text-rose-400" /> },
};

export function Alert({ tone = "info", title, children, action, className }: {
  tone?: keyof typeof ALERT; title?: ReactNode; children?: ReactNode; action?: ReactNode; className?: string;
}) {
  return (
    <div className={cn("flex gap-3 rounded-xl border px-4 py-3 text-sm", ALERT[tone].box, className)} role={tone === "danger" ? "alert" : undefined}>
      <div className="mt-0.5 shrink-0">{ALERT[tone].icon}</div>
      <div className="min-w-0 flex-1">
        {title && <p className="font-semibold">{title}</p>}
        {children && <div className={cn("leading-relaxed opacity-90", title && "mt-0.5")}>{children}</div>}
      </div>
      {action && <div className="shrink-0 self-center">{action}</div>}
    </div>
  );
}

/* -------------------------------------------------------- layout helpers */
export function PageHeader({ title, description, actions, eyebrow }: {
  title: ReactNode; description?: ReactNode; actions?: ReactNode; eyebrow?: ReactNode;
}) {
  return (
    <div className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        {eyebrow && <div className="mb-2 text-sm text-muted">{eyebrow}</div>}
        <h1 className="text-2xl font-semibold tracking-tight text-fg sm:text-[1.7rem]">{title}</h1>
        {description && <p className="mt-1.5 max-w-2xl text-[0.95rem] text-muted">{description}</p>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={cn("size-5 animate-spin text-brand", className)} />;
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-lg bg-subtle", className)} />;
}

export function PageLoader() {
  return (
    <div className="space-y-4">
      <Skeleton className="h-9 w-64" />
      <Skeleton className="h-5 w-96 max-w-full" />
      <div className="grid gap-4 pt-4 md:grid-cols-3">
        <Skeleton className="h-28" />
        <Skeleton className="h-28" />
        <Skeleton className="h-28" />
      </div>
      <Skeleton className="h-72" />
    </div>
  );
}

export function EmptyState({ icon, title, description, action }: { icon: ReactNode; title: string; description?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-16 text-center">
      <div className="grid size-12 place-items-center rounded-2xl bg-brand-soft text-brand-ink">{icon}</div>
      <h3 className="mt-4 text-base font-semibold text-fg">{title}</h3>
      {description && <p className="mt-1.5 max-w-sm text-sm text-muted">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function SectionLabel({ children, className }: { children: ReactNode; className?: string }) {
  return <p className={cn("text-xs font-semibold uppercase tracking-wider text-faint", className)}>{children}</p>;
}

export function List({ items, empty, ordered }: { items?: string[]; empty?: string; ordered?: boolean }) {
  if (!items?.length) return <p className="text-sm text-faint">{empty ?? t("Nothing to show.")}</p>;
  const Tag = ordered ? "ol" : "ul";
  return (
    <Tag className="space-y-2 text-sm text-fg">
      {items.map((it, i) => (
        <li key={i} className="flex gap-2.5">
          {ordered ? (
            <span className="mt-px grid size-5 shrink-0 place-items-center rounded-full bg-brand-soft text-[0.7rem] font-semibold text-brand-ink">{i + 1}</span>
          ) : (
            <span className="mt-2 size-1.5 shrink-0 rounded-full bg-line-strong" />
          )}
          <span className="leading-relaxed">{it}</span>
        </li>
      ))}
    </Tag>
  );
}

export function Kbd({ children }: { children: ReactNode }) {
  return <kbd className="rounded border border-line bg-subtle px-1.5 py-0.5 font-mono text-[0.7rem] text-muted">{children}</kbd>;
}
