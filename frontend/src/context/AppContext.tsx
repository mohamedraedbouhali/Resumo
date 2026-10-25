import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { api, PAYMENT_EVENT } from "../lib/api";
import { t } from "../i18n";
import type { Job, Status } from "../lib/types";
import { useToast } from "../components/Toast";
import { useAuth } from "./AuthContext";

interface AppState {
  status: Status | null;
  statusError: string | null;
  refreshStatus: () => Promise<Status | null>;
  /** the plans window (free CVs used, plans, payment) */
  plansOpen: boolean;
  openPlans: () => void;
  closePlans: () => void;
  jobs: Record<string, Job>;
  trackJob: (id: string) => void;
}

const Ctx = createContext<AppState | null>(null);

export function useApp(): AppState {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useApp outside AppProvider");
  return ctx;
}

/** Live state of one job (polled by the provider while it runs). */
export function useJob(id: string | null | undefined): Job | null {
  const { jobs } = useApp();
  return id ? jobs[id] ?? null : null;
}

export function AppProvider({ children }: { children: ReactNode }) {
  const toast = useToast();
  const { updateUser } = useAuth();
  const [status, setStatus] = useState<Status | null>(null);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [jobs, setJobs] = useState<Record<string, Job>>({});
  const [plansOpen, setPlansOpen] = useState(false);
  useEffect(() => {
    const open = () => setPlansOpen(true);
    window.addEventListener(PAYMENT_EVENT, open);
    return () => window.removeEventListener(PAYMENT_EVENT, open);
  }, []);
  const jobsRef = useRef<Record<string, Job>>({}); // same data, readable outside renders
  const watching = useRef<Set<string>>(new Set());

  const commitJobs = useCallback((next: Record<string, Job>) => {
    jobsRef.current = next;
    setJobs(next);
  }, []);

  const refreshStatus = useCallback(async () => {
    try {
      const s = await api.status();
      setStatus(s);
      setStatusError(null);
      if (s.user) updateUser(s.user); // free CVs left, plan, name: always the server's latest
      for (const j of s.jobs) watching.current.add(j.id); // resume jobs started before a reload
      return s;
    } catch (e) {
      setStatusError((e as Error).message);
      return null;
    }
  }, [updateUser]);

  const trackJob = useCallback((id: string) => {
    watching.current.add(id);
    if (!jobsRef.current[id]) {
      const placeholder: Job = { id, kind: "apply", title: "", status: "running", meta: {}, progress: 0, current: "", error: null, elapsed: 0, steps: [] };
      commitJobs({ ...jobsRef.current, [id]: placeholder });
    }
  }, [commitJobs]);

  // poll every running job; announce the end of each one
  useEffect(() => {
    let busy = false;
    const tick = async () => {
      const ids = [...watching.current];
      if (!ids.length || busy) return;
      busy = true;
      const results = await Promise.all(ids.map((id) => api.job(id).catch(() => null)));
      busy = false;
      const prev = jobsRef.current;
      const next = { ...prev };
      const finished: Job[] = [];
      results.forEach((job, i) => {
        const id = ids[i];
        if (!job) {
          watching.current.delete(id);
          if (next[id]?.status === "running") next[id] = { ...next[id], status: "error", error: t("The server restarted: this job was lost.") };
          return;
        }
        if (job.status !== "running") {
          watching.current.delete(id);
          if (prev[id]?.status !== job.status) finished.push(job);
        }
        next[id] = job;
      });
      commitJobs(next);
      if (finished.length) {
        refreshStatus();
        for (const job of finished) {
          if (job.status === "error") toast({ kind: "error", title: t("{title} failed", { title: t(job.title || "Job") }), description: job.error ? t(job.error) : undefined });
          else if (job.kind === "extract") toast({ kind: "success", title: t("Your profile is ready"), description: t("Check what was extracted."), action: { label: t("Review profile"), to: "/profile" } });
          else if (job.meta.slug) {
            const r = job.result as { stopped?: boolean } | undefined;
            toast({
              kind: "success",
              title: r?.stopped ? t("Offer assessed: not suitable") : t("CV and letter ready"),
              description: [job.meta.company, job.meta.role].filter(Boolean).join(" – "),
              action: { label: t("Open"), to: `/applications/${job.meta.slug}` },
            });
          }
        }
      }
    };
    const timer = setInterval(tick, 1200);
    return () => clearInterval(timer);
  }, [refreshStatus, toast, commitJobs]);

  useEffect(() => {
    refreshStatus();
    const t = setInterval(refreshStatus, 15000);
    return () => clearInterval(t);
  }, [refreshStatus]);

  return (
    <Ctx.Provider
      value={{
        status, statusError, refreshStatus, jobs, trackJob,
        plansOpen, openPlans: () => setPlansOpen(true), closePlans: () => setPlansOpen(false),
      }}
    >
      {children}
    </Ctx.Provider>
  );
}
