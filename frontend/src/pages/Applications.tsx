import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Briefcase, FileArchive, FileText, Mail, Plus, Search, Trash2 } from "lucide-react";
import { api, downloadUrl, exportUrl } from "../lib/api";
import type { ApplicationSummary, Verdict } from "../lib/types";
import { formatDate, initials, VERDICTS, verdictLabel } from "../lib/format";
import { t } from "../i18n";
import { useApp } from "../context/AppContext";
import { useToast } from "../components/Toast";
import { Alert, Badge, Button, ButtonLink, Card, EmptyState, PageHeader, Skeleton } from "../components/ui";
import { Input, Segmented } from "../components/forms";
import { MiniBar } from "../components/Score";
import { VerdictBadge } from "../components/Report";
import { Dialog } from "../components/Dialog";

type Filter = "all" | Verdict;

export default function ApplicationsPage() {
  const toast = useToast();
  const navigate = useNavigate();
  const { jobs } = useApp();
  const [apps, setApps] = useState<ApplicationSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [toDelete, setToDelete] = useState<ApplicationSummary | null>(null);
  const [deleting, setDeleting] = useState(false);
  const finished = Object.values(jobs).filter((j) => j.status === "done").length;

  useEffect(() => {
    api.applications().then((r) => setApps(r.applications)).catch((e) => setError(e.message));
  }, [finished]);

  const shown = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return (apps ?? []).filter((a) =>
      (filter === "all" || a.verdict === filter) &&
      (!needle || `${a.company} ${a.role} ${a.location ?? ""}`.toLowerCase().includes(needle)));
  }, [apps, q, filter]);

  const remove = async () => {
    if (!toDelete) return;
    setDeleting(true);
    try {
      await api.deleteApplication(toDelete.slug);
      setApps((xs) => (xs ?? []).filter((x) => x.slug !== toDelete.slug));
      toast({ kind: "success", title: t("Application deleted"), description: `${toDelete.company} – ${toDelete.role}` });
      setToDelete(null);
    } catch (e) {
      toast({ kind: "error", title: t("Could not delete"), description: (e as Error).message });
    } finally {
      setDeleting(false);
    }
  };

  const counts = (v: Verdict) => (apps ?? []).filter((a) => a.verdict === v).length;

  return (
    <div>
      <PageHeader title={t("Applications")} description={t("Every offer you analysed, with its verdict, scores and documents.")}
        actions={<ButtonLink to="/apply" variant="primary" icon={<Plus className="size-4" />}>{t("New application")}</ButtonLink>} />

      {error && <Alert tone="danger" className="mb-6">{error}</Alert>}

      <Card>
        <div className="flex flex-col gap-3 border-b border-line p-4 sm:flex-row sm:items-center sm:justify-between sm:px-5">
          <div className="relative w-full sm:max-w-xs">
            <Search className="pointer-events-none absolute top-1/2 start-3 size-4 -translate-y-1/2 text-faint" />
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("Search company, role, city")} className="ps-9" />
          </div>
          <Segmented value={filter} onChange={setFilter} className="overflow-x-auto"
            options={[{ value: "all", label: `${t("All")} ${apps ? apps.length : ""}` },
              ...(Object.keys(VERDICTS) as Verdict[]).map((v) => ({ value: v, label: `${verdictLabel(v, true)} ${apps ? counts(v) : ""}` }))]} />
        </div>

        {apps === null ? (
          <div className="space-y-3 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-14" />)}</div>
        ) : apps.length === 0 ? (
          <EmptyState icon={<Briefcase className="size-5" />} title={t("No application yet")} description={t("Analyse your first offer: you get a verdict, a tailored CV and a letter.")}
            action={<ButtonLink to="/apply" variant="primary" icon={<Plus className="size-4" />}>{t("New application")}</ButtonLink>} />
        ) : shown.length === 0 ? (
          <EmptyState icon={<Search className="size-5" />} title={t("No match")} description={t("Try another search or filter.")} />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line text-start text-xs font-medium tracking-wide text-faint uppercase">
                  <th className="px-5 py-3">{t("Offer")}</th>
                  <th className="px-3 py-3">{t("Verdict")}</th>
                  <th className="px-3 py-3">{t("Fit")}</th>
                  <th className="px-3 py-3">ATS</th>
                  <th className="px-3 py-3">{t("Recruiter")}</th>
                  <th className="px-3 py-3">{t("Deadline")}</th>
                  <th className="px-3 py-3">{t("Created")}</th>
                  <th className="px-5 py-3 text-end">{t("Documents")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {shown.map((a) => (
                  <tr key={a.slug} className="group cursor-pointer transition-colors hover:bg-subtle/60" onClick={() => navigate(`/applications/${a.slug}`)}>
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-3">
                        <div className="grid size-9 shrink-0 place-items-center rounded-lg bg-subtle text-xs font-semibold text-muted ring-1 ring-line">{initials(a.company)}</div>
                        <div className="min-w-0">
                          <Link to={`/applications/${a.slug}`} onClick={(e) => e.stopPropagation()} className="block max-w-[16rem] truncate font-semibold text-fg hover:underline">{a.company}</Link>
                          <p className="max-w-[16rem] truncate text-muted">{a.role}</p>
                        </div>
                      </div>
                    </td>
                    <td className="px-3 py-3.5"><VerdictBadge verdict={a.verdict} /></td>
                    <td className="px-3 py-3.5"><MiniBar value={a.score} /></td>
                    <td className="px-3 py-3.5"><MiniBar value={a.ats} /></td>
                    <td className="px-3 py-3.5"><MiniBar value={a.recruiter} /></td>
                    <td className="px-3 py-3.5 whitespace-nowrap">
                      {typeof a.days_left === "number" && a.days_left >= 0 ? (
                        <Badge tone={a.days_left <= 7 ? "danger" : a.days_left <= 21 ? "warning" : "neutral"}>{t("{n} days", { n: a.days_left })}</Badge>
                      ) : <span className="text-faint">–</span>}
                    </td>
                    <td className="px-3 py-3.5 whitespace-nowrap text-muted">{formatDate(a.created)}</td>
                    <td className="px-5 py-3.5" onClick={(e) => e.stopPropagation()}>
                      <div className="flex justify-end gap-1">
                        {a.cv ? (
                          <>
                            <a href={downloadUrl(a.cv)} className="rounded-lg p-2 text-faint hover:bg-surface hover:text-fg" title={t("Download the CV")}><FileText className="size-4" /></a>
                            {a.letter && <a href={downloadUrl(a.letter)} className="rounded-lg p-2 text-faint hover:bg-surface hover:text-fg" title={t("Download the letter")}><Mail className="size-4" /></a>}
                            {a.letter && <a href={exportUrl.zip(a.slug)} className="rounded-lg p-2 text-faint hover:bg-surface hover:text-fg" title={t("Download everything (.zip): CV and letter as PDF and Word")}><FileArchive className="size-4" /></a>}
                          </>
                        ) : (
                          <Badge tone="neutral">{a.stopped ? t("stopped") : t("no documents")}</Badge>
                        )}
                        <button onClick={() => setToDelete(a)} className="rounded-lg p-2 text-faint hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-500/10" title={t("Delete")}>
                          <Trash2 className="size-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Dialog open={!!toDelete} onClose={() => setToDelete(null)} size="sm" icon={<Trash2 className="size-5" />}
        title={t("Delete this application?")}
        description={toDelete ? t("{offer}. Its CV, letter and reports are deleted.", { offer: `${toDelete.company} – ${toDelete.role}` }) : ""}
        footer={<>
          <Button variant="ghost" onClick={() => setToDelete(null)}>{t("Cancel")}</Button>
          <Button variant="danger" icon={<Trash2 className="size-4" />} loading={deleting} onClick={remove} data-autofocus>{t("Delete")}</Button>
        </>} />
    </div>
  );
}
