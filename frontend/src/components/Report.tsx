import { useState, type ReactNode } from "react";
import { ChevronDown, CircleCheck, CircleMinus, CircleX, TriangleAlert, ThumbsUp, TrendingUp, Target } from "lucide-react";
import type { CheckRow, Issue, Verdict } from "../lib/types";
import { cn, VERDICTS, verdictLabel } from "../lib/format";
import { Badge } from "./ui";
import { t, tx } from "../i18n";

export function VerdictBadge({ verdict, size = "sm" }: { verdict: Verdict; size?: "sm" | "md" }) {
  const v = VERDICTS[verdict] ?? VERDICTS.STRETCH;
  const Icon = { "STRONG FIT": Target, "GOOD FIT": ThumbsUp, STRETCH: TrendingUp, "NOT SUITABLE": CircleX }[verdict] ?? TrendingUp;
  return (
    <Badge tone={v.tone} icon={<Icon className={size === "md" ? "size-3.5" : "size-3"} />} className={size === "md" ? "px-2.5 py-1 text-sm" : ""}>
      {verdictLabel(verdict)}
    </Badge>
  );
}

const STATUS: Record<string, ReactNode> = {
  PASS: <CircleCheck className="size-4 text-emerald-500" />,
  ok: <CircleCheck className="size-4 text-emerald-500" />,
  WARN: <TriangleAlert className="size-4 text-amber-500" />,
  risk: <TriangleAlert className="size-4 text-amber-500" />,
  FAIL: <CircleX className="size-4 text-rose-500" />,
  dealbreaker: <CircleX className="size-4 text-rose-500" />,
  "N/A": <CircleMinus className="size-4 text-faint" />,
};
export const statusIcon = (s: string) => STATUS[s] ?? STATUS["N/A"];

export function ChecksTable({ rows }: { rows: CheckRow[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-line text-start text-xs font-medium tracking-wide text-faint uppercase">
            <th className="w-8 py-2 pe-2" />
            <th className="py-2 pe-4">{t("Check")}</th>
            <th className="py-2 pe-4 text-end">{t("Points")}</th>
            <th className="py-2">{t("Detail")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((r) => (
            <tr key={r.check} className="align-top">
              <td className="py-2.5 pe-2">{statusIcon(r.status)}</td>
              <td className="py-2.5 pe-4 font-medium whitespace-nowrap text-fg">{t(r.check)}</td>
              <td className="py-2.5 pe-4 text-end tabular-nums whitespace-nowrap text-muted">
                {r.max ? `${Number.isInteger(r.points) ? r.points : r.points.toFixed(1)}/${r.max}` : "–"}
              </td>
              <td className="py-2.5 text-muted">{tx(r.detail)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function IssueList({ issues, empty }: { issues?: Issue[]; empty?: string }) {
  if (!issues?.length)
    return (
      <p className="flex items-center gap-2 text-sm text-emerald-600 dark:text-emerald-400">
        <CircleCheck className="size-4" /> {empty ?? t("No language or punctuation issue.")}
      </p>
    );
  return (
    <ul className="space-y-2.5">
      {issues.map((i, k) => (
        <li key={k} className="rounded-lg border border-line bg-subtle/50 px-3 py-2.5 text-sm">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={i.severity === "error" ? "danger" : "warning"}>{t(i.severity)}</Badge>
            <span className="font-medium text-fg">{tx(i.where)}</span>
          </div>
          <p className="mt-1 text-muted">{t(i.message)}</p>
          {i.excerpt && <p className="mt-1 font-mono text-xs break-words text-faint">{i.excerpt}</p>}
        </li>
      ))}
    </ul>
  );
}

export function Chips({ items, tone }: { items?: string[]; tone: "success" | "danger" | "neutral" }) {
  if (!items?.length) return <p className="text-sm text-faint">{t("None")}</p>;
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((w) => (
        <Badge key={w} tone={tone}>{w}</Badge>
      ))}
    </div>
  );
}

/** A collapsible section (closed by default). */
export function Collapsible({ title, meta, children, defaultOpen = false }: { title: ReactNode; meta?: ReactNode; children: ReactNode; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="rounded-xl border border-line">
      <button onClick={() => setOpen((o) => !o)} className="flex w-full items-center justify-between gap-3 px-4 py-3 text-start">
        <span className="text-sm font-semibold text-fg">{title}</span>
        <span className="flex items-center gap-3 text-sm text-muted">
          {meta}
          <ChevronDown className={cn("size-4 transition-transform", open && "rotate-180")} />
        </span>
      </button>
      {open && <div className="border-t border-line px-4 py-4">{children}</div>}
    </div>
  );
}

export function PdfFrame({ src, title, className }: { src: string; title: string; className?: string }) {
  return (
    <div className="overflow-hidden rounded-xl border border-line bg-subtle">
      <iframe src={`${src}#navpanes=0&view=FitH`} title={title} className={cn("block h-[80vh] min-h-[560px] w-full bg-white", className)} />
    </div>
  );
}
