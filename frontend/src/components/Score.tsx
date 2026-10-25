import type { ReactNode } from "react";
import { cn, scoreTone, TONE_COLOR, type Tone } from "../lib/format";

/** Circular score (0-100). */
export function ScoreRing({ value, size = 96, stroke = 8, color, label = "/100", className }: {
  value: number; size?: number; stroke?: number; color?: string; label?: string; className?: string;
}) {
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(100, value || 0));
  const col = color ?? TONE_COLOR[scoreTone(value)];
  return (
    <div className={cn("relative shrink-0", className)} style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" strokeWidth={stroke} className="stroke-subtle" />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={col}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - pct / 100)}
          style={{ transition: "stroke-dashoffset .6s ease" }}
        />
      </svg>
      <div className="absolute inset-0 grid place-items-center text-center">
        <div>
          <div className="font-semibold tracking-tight text-fg tabular-nums" style={{ fontSize: size * 0.27 }}>{Math.round(pct)}</div>
          <div className="-mt-0.5 text-[0.65rem] font-medium text-faint">{label}</div>
        </div>
      </div>
    </div>
  );
}

/** A labelled horizontal bar: points / max. */
export function ScoreBar({ label, points, max, why, tone }: { label: ReactNode; points: number; max: number; why?: string; tone?: Tone }) {
  const pct = max ? Math.max(0, Math.min(100, (100 * points) / max)) : 0;
  const tn = tone ?? (pct >= 80 ? "success" : pct >= 55 ? "brand" : pct >= 35 ? "warning" : "danger");
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <span className="font-medium text-fg">{label}</span>
        <span className="tabular-nums text-muted">
          <span className="font-semibold text-fg">{Number.isInteger(points) ? points : points.toFixed(1)}</span>/{max}
        </span>
      </div>
      <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-subtle">
        <div className="h-full rounded-full transition-[width] duration-700" style={{ width: `${pct}%`, background: TONE_COLOR[tn] }} />
      </div>
      {why && <p className="mt-1 text-xs leading-relaxed text-faint">{why}</p>}
    </div>
  );
}

/** Small KPI tile. */
export function Stat({ label, value, sub, tone = "neutral", icon }: {
  label: ReactNode; value: ReactNode; sub?: ReactNode; tone?: Tone; icon?: ReactNode;
}) {
  const ink = {
    neutral: "text-fg",
    brand: "text-brand-ink",
    success: "text-emerald-600 dark:text-emerald-400",
    warning: "text-amber-600 dark:text-amber-400",
    danger: "text-rose-600 dark:text-rose-400",
    info: "text-sky-600 dark:text-sky-400",
  }[tone];
  return (
    <div className="rounded-2xl border border-line bg-surface p-4 shadow-xs sm:p-5">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm font-medium text-muted">{label}</p>
        {icon && <span className="text-faint">{icon}</span>}
      </div>
      <p className={cn("mt-2 text-2xl font-semibold tracking-tight tabular-nums", ink)}>{value}</p>
      {sub && <p className="mt-1 text-xs text-faint">{sub}</p>}
    </div>
  );
}

export function MiniBar({ value }: { value?: number | null }) {
  if (value == null) return <span className="text-faint">–</span>;
  return (
    <div className="flex items-center gap-2">
      <span className="w-7 text-end text-sm font-semibold tabular-nums text-fg">{value}</span>
      <div className="h-1.5 w-14 overflow-hidden rounded-full bg-subtle">
        <div className="h-full rounded-full" style={{ width: `${Math.min(100, value)}%`, background: TONE_COLOR[scoreTone(value)] }} />
      </div>
    </div>
  );
}
