import type { ReactNode } from "react";
import { CircleCheck, CircleMinus, CircleX, Circle, LoaderCircle } from "lucide-react";
import type { Job, JobStep } from "../lib/types";
import { cn, duration } from "../lib/format";
import { Alert, Card } from "./ui";
import { t, tx } from "../i18n";

const ICON: Record<JobStep["state"], ReactNode> = {
  pending: <Circle className="size-5 text-line-strong" />,
  running: <LoaderCircle className="size-5 animate-spin text-brand" />,
  done: <CircleCheck className="size-5 text-emerald-500" />,
  skipped: <CircleMinus className="size-5 text-faint" />,
  error: <CircleX className="size-5 text-rose-500" />,
};

export function JobProgress({ job, title, hint }: { job: Job; title?: string; hint?: string }) {
  const steps = job.steps ?? [];
  const running = job.status === "running";
  return (
    <Card className="animate-slide-up overflow-hidden">
      <div className="flex items-start justify-between gap-4 px-5 pt-5 sm:px-6">
        <div>
          <h3 className="text-[0.95rem] font-semibold tracking-tight text-fg">{title ?? (job.title ? t(job.title) : t("Working"))}</h3>
          <p className="mt-0.5 text-sm text-muted">
            {job.status === "done" ? t("Finished") : job.status === "error" ? t("Stopped with an error") : job.current ? t(job.current) : t("Starting…")}
            {running && hint && <span className="text-faint"> · {hint}</span>}
          </p>
        </div>
        <div className="text-end">
          <p className="text-sm font-semibold tabular-nums text-fg">{job.progress}%</p>
          <p className="text-xs tabular-nums text-faint">{duration(job.elapsed)}</p>
        </div>
      </div>
      <div className="px-5 pt-4 sm:px-6">
        <div className="h-1.5 overflow-hidden rounded-full bg-subtle">
          <div
            className={cn("h-full rounded-full transition-[width] duration-700", job.status === "error" ? "bg-rose-500" : job.status === "done" ? "bg-emerald-500" : "bg-brand")}
            style={{ width: `${Math.max(job.progress, running ? 4 : 0)}%` }}
          />
        </div>
      </div>
      <ol className="px-5 py-5 sm:px-6">
        {steps.map((s, i) => (
          <li key={s.key} className="relative flex gap-3 pb-4 last:pb-0">
            {i < steps.length - 1 && <span className={cn("absolute top-6 start-2.5 h-[calc(100%-1.25rem)] w-px", s.state === "done" ? "bg-emerald-500/40" : "bg-line")} />}
            <span className="relative z-10 bg-surface">{ICON[s.state]}</span>
            <div className="min-w-0 pt-px">
              <p className={cn("text-sm font-medium", s.state === "pending" ? "text-faint" : "text-fg")}>{t(s.label)}</p>
              {s.detail && <p className="mt-0.5 text-xs leading-relaxed text-muted">{tx(s.detail)}</p>}
            </div>
          </li>
        ))}
      </ol>
      {job.error && (
        <div className="px-5 pb-5 sm:px-6">
          <Alert tone="danger" title={t("Something went wrong")}>{t(job.error)}</Alert>
        </div>
      )}
    </Card>
  );
}
