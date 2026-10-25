import { useCallback, useEffect, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft, Calendar, CircleCheck, Clock, Copy, Download, ExternalLink, FileText, FileType, Gauge, Languages, Lightbulb,
  ListChecks, Mail, MapPin, MessageSquareQuote, Route, Sparkles, Target, Trash2, TriangleAlert,
} from "lucide-react";
import { api, downloadUrl, exportUrl } from "../lib/api";
import type { Application } from "../lib/types";
import { copyText, formatDate, languageName, scoreTone, timeAgo, VERDICTS } from "../lib/format";
import { t, tx } from "../i18n";
import { useApp, useJob } from "../context/AppContext";
import { useToast } from "../components/Toast";
import { Alert, Badge, Button, ButtonA, Card, CardHeader, EmptyState, List, PageLoader, SectionLabel } from "../components/ui";
import { ScoreBar, ScoreRing, Stat } from "../components/Score";
import { Tabs, useTab } from "../components/Tabs";
import { Chips, ChecksTable, Collapsible, IssueList, PdfFrame, statusIcon, VerdictBadge } from "../components/Report";
import { JobProgress } from "../components/JobProgress";
import { Dialog } from "../components/Dialog";
import { ExportMenu } from "../components/ExportMenu";

function Meta({ icon, children }: { icon: ReactNode; children: ReactNode }) {
  return <span className="inline-flex items-center gap-1.5 text-sm text-muted"><span className="text-faint">{icon}</span>{children}</span>;
}

function KeyValues({ rows }: { rows: Array<[string, ReactNode]> }) {
  return (
    <dl className="divide-y divide-line">
      {rows.filter(([, v]) => v !== undefined && v !== null && v !== "").map(([k, v]) => (
        <div key={k} className="grid grid-cols-5 gap-3 py-2.5 text-sm">
          <dt className="col-span-2 text-muted">{t(k)}</dt>
          <dd className="col-span-3 font-medium text-fg">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

/* ----------------------------------------------------------------- tabs ---- */
function Overview({ a, metrics }: { a: Application["assessment"]; metrics: Application["metrics"] }) {
  const m = a.metrics ?? {};
  const mb = (metrics ?? {}) as Record<string, unknown>;
  // measured values ("internship", "hybrid", "not stated"...) are shown in the interface language
  const s = (v: unknown) => (Array.isArray(v) ? v.map((x) => t(String(x))).join(", ") : v == null ? "" : t(String(v)));
  const deadline = s(m.deadline || mb.deadline);
  const daysLeft = typeof mb.days_left === "number" ? mb.days_left : null;
  const flags = [...new Set([...(Array.isArray(m.red_flags) ? m.red_flags : []), ...((mb.red_flags as string[]) ?? [])])];
  const risky = a.hard_criteria.filter((h) => h.status !== "ok");
  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title={t("The offer at a glance")} icon={<FileText className="size-4" />} />
          <div className="px-5 pt-2 pb-4 sm:px-6">
            <KeyValues rows={[
              ["Contract", s(m.contract || mb.contract)], ["Duration", s(m.duration || mb.duration)], ["Start", s(m.start || mb.start)],
              ["Location", s(m.location || mb.location)], ["Work mode", s(m.work_mode)], ["Languages", s(m.languages)],
              ["Experience", s(m.experience_required)], ["Education", s(m.education)],
              ["Deadline", deadline ? <span>{deadline}{daysLeft != null && <Badge tone={daysLeft <= 7 ? "danger" : "neutral"} className="ms-2">{t("{n} days left", { n: daysLeft })}</Badge>}</span> : ""],
              ["Pay", s(m.salary || mb.stipend)],
              ["Red flags", flags.length ? <span className="text-rose-600 dark:text-rose-400">{flags.map((f) => t(f)).join(", ")}</span> : t("none")],
            ]} />
          </div>
        </Card>
        <Card>
          <CardHeader title={t("Fit score: {n}/100", { n: a.score })} description={a.automatic_score != null && a.automatic_score !== a.score ? t("Quick estimate {n}, then checked against the proof in your CV.", { n: a.automatic_score }) : undefined} icon={<Gauge className="size-4" />} />
          <div className="space-y-4 px-5 pt-4 pb-5 sm:px-6">
            {a.dimensions.map((d) => <ScoreBar key={d.name} label={t(d.name)} points={d.points} max={d.max} why={d.why} />)}
          </div>
        </Card>
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title={t("Why it fits")} icon={<CircleCheck className="size-4" />} />
          <div className="px-5 pt-4 pb-5 sm:px-6"><List items={a.strengths} /></div>
        </Card>
        <Card>
          <CardHeader title={t("Watch out")} icon={<TriangleAlert className="size-4" />} />
          <div className="space-y-3 px-5 pt-4 pb-5 sm:px-6">
            {risky.map((h) => (
              <div key={h.criterion} className="flex gap-2.5 text-sm">
                <span className="mt-0.5">{statusIcon(h.status)}</span>
                <span><b className="font-semibold text-fg">{t(h.criterion)}{t(":")}</b> <span className="text-muted">{h.comment || h.offer_says}</span></span>
              </div>
            ))}
            {a.gaps.map((g) => (
              <div key={g.gap} className="flex gap-2.5 text-sm">
                <span className="mt-2 size-1.5 shrink-0 rounded-full bg-amber-500" />
                <span><b className="font-semibold text-fg">{g.gap}</b>{g.how_to_handle && <span className="text-muted">: {g.how_to_handle}</span>}</span>
              </div>
            ))}
            {!risky.length && !a.gaps.length && <p className="text-sm text-faint">{t("No risk or gap found.")}</p>}
          </div>
        </Card>
      </div>
      <Card>
        <CardHeader title={t("Requirements vs your evidence")} icon={<ListChecks className="size-4" />} />
        <div className="overflow-x-auto px-5 pt-3 pb-4 sm:px-6">
          <table className="w-full text-sm">
            <thead><tr className="border-b border-line text-start text-xs font-medium tracking-wide text-faint uppercase">
              <th className="py-2 pe-4">{t("Requirement")}</th><th className="py-2 pe-4">{t("Type")}</th><th className="py-2 pe-4">{t("Evidence in your profile")}</th><th className="py-2">{t("Match")}</th>
            </tr></thead>
            <tbody className="divide-y divide-line">
              {a.requirements.map((r, i) => (
                <tr key={i} className="align-top">
                  <td className="py-2.5 pe-4 font-medium text-fg">{r.requirement}</td>
                  <td className="py-2.5 pe-4"><Badge tone={r.type === "must" ? "brand" : "neutral"}>{t(r.type)}</Badge></td>
                  <td className="py-2.5 pe-4 text-muted">{r.evidence_text || t(r.evidence)}</td>
                  <td className="py-2.5"><Badge tone={r.match === "strong" ? "success" : r.match === "partial" || r.match === "related" ? "warning" : "danger"}>{t(r.match)}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title={t("Hard criteria")} />
          <ul className="divide-y divide-line px-5 pt-2 pb-3 sm:px-6">
            {a.hard_criteria.map((h) => (
              <li key={h.criterion} className="flex gap-3 py-2.5 text-sm">
                <span className="mt-0.5">{statusIcon(h.status)}</span>
                <div><p className="font-medium text-fg">{t(h.criterion)}</p><p className="text-muted">{h.offer_says}{h.comment && ` · ${h.comment}`}</p></div>
              </li>
            ))}
          </ul>
        </Card>
        <Card>
          <CardHeader title={t("Questions to ask the recruiter")} />
          <div className="px-5 pt-4 pb-5 sm:px-6"><List items={a.questions_for_recruiter} ordered /></div>
        </Card>
      </div>
    </div>
  );
}

function CvTab({ app }: { app: Application }) {
  const cv = app.cv!;
  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <div className="lg:col-span-2"><PdfFrame src={cv.pdf} title={t("Tailored CV")} /></div>
      <div className="space-y-6">
        <Card className="p-5">
          <div className="flex gap-2">
            <ButtonA href={downloadUrl(cv.pdf)} variant="primary" className="flex-1" icon={<Download className="size-4" />}>{t("Download PDF")}</ButtonA>
            <ButtonA href={cv.pdf} target="_blank" rel="noreferrer" variant="secondary" icon={<ExternalLink className="size-4" />} aria-label={t("Open the PDF in a new tab")} />
          </div>
          <ButtonA href={exportUrl.docx(app.slug, "cv")} variant="secondary" className="mt-2 w-full" icon={<FileType className="size-4" />}>{t("Download Word (.docx)")}</ButtonA>
          <p className="mt-3 truncate text-xs text-faint" title={cv.file}>{cv.file}</p>
          <dl className="mt-4 grid grid-cols-3 gap-2 text-center">
            {[["Pages", cv.pages], ["Layout", `${Math.round(cv.scale * 100)}%`], ["Fix rounds", cv.rounds]].map(([k, v]) => (
              <div key={String(k)} className="rounded-lg bg-subtle py-2"><dd className="text-sm font-semibold text-fg">{v}</dd><dt className="text-xs text-faint">{t(String(k))}</dt></div>
            ))}
          </dl>
        </Card>
        {cv.layout_warnings?.length > 0 && <Alert tone="warning" title={t("Layout")}>{cv.layout_warnings.map(tx).join(" · ")}</Alert>}
        {cv.trimmed?.length > 0 && <Alert tone="info" title={t("Removed to fit one page")}>{cv.trimmed.map(tx).join(" · ")}</Alert>}
        <Card>
          <CardHeader title={t("Tailored for this offer")} icon={<Sparkles className="size-4" />} />
          <div className="px-5 pt-4 pb-5 sm:px-6"><List items={cv.changes} empty={t("No change listed.")} /></div>
        </Card>
        <Card>
          <CardHeader title={t("Not on your CV")} description={t("Requirements you don't have. Never invented.")} icon={<TriangleAlert className="size-4" />} />
          <div className="px-5 pt-4 pb-5 sm:px-6"><Chips items={cv.gaps_not_added} tone="neutral" /></div>
        </Card>
      </div>
    </div>
  );
}

function LetterTab({ app }: { app: Application }) {
  const toast = useToast();
  const l = app.letter!;
  const lt = app.tests!.letter;
  const d = l.data;
  const rtl = app.language === "ar";
  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <Card className="lg:col-span-2">
        <div dir={rtl ? "rtl" : "ltr"} className={`mx-auto max-w-2xl px-6 py-10 text-[1.02rem] leading-relaxed text-fg sm:px-12 ${rtl ? "font-sans" : "font-serif"}`}>
          {d.recipient?.length > 0 && <div className="mb-6 text-muted">{d.recipient.map((r) => <p key={r}>{r}</p>)}</div>}
          <p className="mb-6 font-semibold">{d.subject}</p>
          <p className="mb-4">{d.greeting}</p>
          {d.paragraphs.map((p, i) => <p key={i} className="mb-4 text-justify">{p}</p>)}
          <p className="mt-6">{d.closing}</p>
          <p className="mt-6 font-semibold">{d.signature}</p>
        </div>
      </Card>
      <div className="space-y-6">
        <Card className="space-y-2 p-5">
          <ButtonA href={downloadUrl(l.pdf)} variant="primary" className="w-full" icon={<Download className="size-4" />}>{t("Download PDF")}</ButtonA>
          <ButtonA href={exportUrl.docx(app.slug, "letter")} variant="secondary" className="w-full" icon={<FileType className="size-4" />}>{t("Download Word (.docx)")}</ButtonA>
          <Button variant="secondary" className="w-full" icon={<Copy className="size-4" />}
            onClick={async () => toast(await copyText(l.text) ? { kind: "success", title: t("Letter copied") } : { kind: "error", title: t("Copy failed") })}>
            {t("Copy the text")}
          </Button>
        </Card>
        <div className="grid grid-cols-2 gap-4">
          <Stat label={t("Words")} value={lt.words ?? "–"} sub={t("aim 220-350")} />
          <Stat label={t("Language errors")} value={lt.errors} tone={lt.errors ? "danger" : "success"} sub={t("{n} fix round(s)", { n: lt.rounds ?? 0 })} />
        </div>
        <Card>
          <CardHeader title={t("Language check")} />
          <div className="px-5 pt-4 pb-5 sm:px-6"><IssueList issues={lt.issues} /></div>
        </Card>
      </div>
    </div>
  );
}

function TestsTab({ app }: { app: Application }) {
  const tests = app.tests!;
  const k = tests.ats.keywords;
  const b = tests.ats.bullets;
  const bt = tests.ats.base_vs_tailored;
  const pct = (x: number, n: number) => (n ? `${Math.round((100 * x) / n)}%` : "–");
  return (
    <div className="space-y-6">
      <Alert tone={tests.passed ? "success" : "warning"} title={tests.passed ? t("All tests passed") : t("Some checks need attention")}>
        {tests.passed ? t("One page, ATS and recruiter scores of 85 or more, and no language error.") : t("See the details below. Gaps you really have are never hidden by adding keywords.")}
      </Alert>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label={t("ATS compatibility")} value={`${tests.ats.score}/100`} tone={scoreTone(tests.ats.score)} sub={t("how parsers read the PDF")} />
        <Stat label={t("Recruiter checks")} value={`${tests.recruiter.score}/100`} tone={scoreTone(tests.recruiter.score)} sub={t("human screener rules")} />
        <Stat label={t("Must-have keywords")} value={bt ? `${pct(bt.must[0], bt.must[2])} → ${pct(bt.must[1], bt.must[2])}` : `${k.must_found.length}/${k.must_found.length + k.must_missing.length}`} sub={t("your base CV → tailored CV")} tone="brand" />
        <Stat label={t("Language errors")} value={`${tests.text.errors} · ${tests.letter.errors}`} sub={t("CV · letter")} tone={tests.text.errors + tests.letter.errors ? "danger" : "success"} />
      </div>
      <Card>
        <CardHeader title={t("Keywords")} description={t("Matched literally, as an ATS does.")} />
        <div className="grid gap-6 px-5 pt-4 pb-5 sm:px-6 md:grid-cols-2">
          <div className="space-y-2"><SectionLabel>{t("Must-have found")}</SectionLabel><Chips items={k.must_found} tone="success" /></div>
          <div className="space-y-2"><SectionLabel>{t("Must-have missing (true gaps)")}</SectionLabel><Chips items={k.must_missing} tone="danger" /></div>
          <div className="space-y-2"><SectionLabel>{t("Nice-to-have found")}</SectionLabel><Chips items={k.nice_found} tone="success" /></div>
          <div className="space-y-2"><SectionLabel>{t("Nice-to-have missing")}</SectionLabel><Chips items={k.nice_missing} tone="neutral" /></div>
        </div>
        {b && b.count > 0 && (
          <div className="flex flex-wrap gap-x-6 gap-y-1 border-t border-line px-5 py-3 text-sm text-muted sm:px-6">
            <span><b className="text-fg">{b.count}</b> {t("bullets")}</span>
            <span><b className="text-fg">{Math.round(b.action_ratio * 100)}%</b> {t("start with an action verb")}</span>
            <span><b className="text-fg">{Math.round(b.quantified_ratio * 100)}%</b> {t("have a number")}</span>
            <span><b className="text-fg">{Math.round(b.avg_words)}</b> {t("words on average")}</span>
          </div>
        )}
      </Card>
      <div className="space-y-3">
        <Collapsible title={t("ATS checks")} meta={`${tests.ats.score}/100`}><ChecksTable rows={tests.ats.checks} /></Collapsible>
        <Collapsible title={t("Recruiter checks")} meta={`${tests.recruiter.score}/100`}>
          <ChecksTable rows={tests.recruiter.checks} />
          {Object.entries(tests.recruiter.notes ?? {}).map(([title, lines]) => (
            <div key={title} className="mt-4"><SectionLabel className="mb-2">{t(title)}</SectionLabel><List items={lines} /></div>
          ))}
        </Collapsible>
        <Collapsible title={t("Language and punctuation")} meta={t("CV {a} · letter {b}", { a: tests.text.errors, b: tests.letter.errors })}>
          <SectionLabel className="mb-2">{t("CV")}</SectionLabel>
          <IssueList issues={tests.text.issues} />
          <SectionLabel className="mt-5 mb-2">{t("Letter")}</SectionLabel>
          <IssueList issues={tests.letter.issues} />
        </Collapsible>
      </div>
    </div>
  );
}

function FeedbackTab({ app }: { app: Application }) {
  const toast = useToast();
  const f = app.feedback!;
  const oddsTone = f.shortlist_odds === "High" ? "success" : f.shortlist_odds === "Medium" ? "warning" : "danger";
  const note = f.linkedin_note_check ?? { errors: 0, characters: f.linkedin_note.length };
  return (
    <div className="space-y-6">
      <Card className="p-5 sm:p-6">
        <div className="flex flex-col gap-6 sm:flex-row sm:items-center">
          <ScoreRing value={f.document_score} size={104} />
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap gap-2">
              <Badge tone={scoreTone(f.document_score)} className="px-2.5 py-1 text-sm">{t("Document: {v}", { v: t(f.document_verdict) })}</Badge>
              <Badge tone={oddsTone} className="px-2.5 py-1 text-sm">{t("Shortlist odds: {v}", { v: t(f.shortlist_odds) })}</Badge>
            </div>
            <p className="mt-3 text-sm text-fg">{f.odds_reason}</p>
            {f.pitch && <p className="mt-2 text-sm text-muted"><span className="font-medium text-fg">{t("Your pitch:")}</span> {f.pitch}</p>}
          </div>
        </div>
      </Card>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title={t("Recruiter scorecard")} icon={<Gauge className="size-4" />} />
          <div className="space-y-4 px-5 pt-4 pb-5 sm:px-6">{f.scorecard.map((d) => <ScoreBar key={d.dimension} label={t(d.dimension)} points={d.points} max={d.max} why={d.why} />)}</div>
        </Card>
        <div className="space-y-6">
          <Card><CardHeader title={t("What works")} icon={<CircleCheck className="size-4" />} /><div className="px-5 pt-4 pb-5 sm:px-6"><List items={f.what_works} /></div></Card>
          <Card><CardHeader title={t("What could still be better")} icon={<Lightbulb className="size-4" />} /><div className="px-5 pt-4 pb-5 sm:px-6"><List items={f.improvements.map(tx)} /></div></Card>
          <Card><CardHeader title={t("Risks")} icon={<TriangleAlert className="size-4" />} /><div className="px-5 pt-4 pb-5 sm:px-6"><List items={f.risks} /></div></Card>
        </div>
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card><CardHeader title={t("Interview questions to prepare")} icon={<MessageSquareQuote className="size-4" />} /><div className="px-5 pt-4 pb-5 sm:px-6"><List items={f.interview_questions} ordered /></div></Card>
        <Card>
          <CardHeader title={t("LinkedIn note")} description={t("{n}/300 characters · {e} language error(s)", { n: note.characters ?? f.linkedin_note.length, e: note.errors })} icon={<Mail className="size-4" />}
            actions={<Button size="sm" variant="secondary" icon={<Copy className="size-4" />}
              onClick={async () => toast(await copyText(f.linkedin_note) ? { kind: "success", title: t("Note copied") } : { kind: "error", title: t("Copy failed") })}>{t("Copy")}</Button>} />
          <div className="px-5 pt-4 pb-5 sm:px-6">
            <blockquote dir={app.language === "ar" ? "rtl" : "ltr"} className="rounded-xl border border-line bg-subtle/60 p-4 text-sm leading-relaxed text-fg">{f.linkedin_note || t("No note.")}</blockquote>
          </div>
        </Card>
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <Card><CardHeader title={t("Best way to apply")} icon={<Route className="size-4" />} /><p className="px-5 pt-4 pb-5 text-sm leading-relaxed text-fg sm:px-6">{f.application_route || "–"}</p></Card>
        <Card><CardHeader title={t("Next steps")} icon={<Target className="size-4" />} /><div className="px-5 pt-4 pb-5 sm:px-6"><List items={f.next_steps} /></div></Card>
        <Card><CardHeader title={t("Questions for you")} description={t("True facts that would make the CV stronger.")} icon={<Lightbulb className="size-4" />} /><div className="px-5 pt-4 pb-5 sm:px-6"><List items={f.questions_for_you} /></div></Card>
      </div>
    </div>
  );
}

/* ----------------------------------------------------------------- page ---- */
export default function ApplicationPage() {
  const { slug = "" } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const { trackJob } = useApp();
  const [app, setApp] = useState<Application | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const job = useJob(jobId);

  const load = useCallback(() => api.application(slug).then(setApp).catch((e) => setError(e.message)), [slug]);
  useEffect(() => { setApp(null); setError(null); load(); }, [load]);
  useEffect(() => { if (job?.status === "done") { load(); setJobId(null); } }, [job?.status, load]);

  const complete = !!app?.cv;
  const tabs = [
    { id: "overview", label: t("Overview") },
    ...(complete ? [
      { id: "cv", label: t("CV") },
      { id: "letter", label: t("Motivation letter") },
      { id: "tests", label: t("Tests"), count: app?.tests?.passed ? t("passed") : undefined },
      { id: "feedback", label: t("Recruiter feedback") },
    ] : []),
    { id: "offer", label: t("Offer") },
  ];
  const [tab, setTab] = useTab(tabs, "overview");

  if (error) return <Card><EmptyState icon={<FileText className="size-5" />} title={t("Application not found")} description={error} action={<Link to="/applications" className="text-sm font-medium text-brand-ink hover:underline">{t("Back to applications")}</Link>} /></Card>;
  if (!app) return <PageLoader />;
  const a = app.assessment;
  const v = VERDICTS[a.verdict];

  const generate = async () => {
    setBusy(true);
    try {
      const { job_id } = await api.continueApplication(app.slug);
      trackJob(job_id);
      setJobId(job_id);
    } catch (e) {
      toast({ kind: "error", title: t("Could not start"), description: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };
  const remove = async () => {
    setBusy(true);
    try {
      await api.deleteApplication(app.slug);
      toast({ kind: "success", title: t("Application deleted") });
      navigate("/applications");
    } catch (e) {
      toast({ kind: "error", title: t("Could not delete"), description: (e as Error).message });
      setBusy(false);
    }
  };
  const deadline = (app.metrics as { deadline?: string } | null)?.deadline;

  return (
    <div>
      <Link to="/applications" className="mb-5 inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-fg">
        <ArrowLeft className="size-4 rtl:-scale-x-100" /> {t("Applications")}
      </Link>

      {/* no overflow-hidden: the Export menu opens below the card */}
      <Card className="relative">
        <div className="absolute inset-y-0 start-0 w-1 rounded-s-2xl" style={{ background: v.color }} />
        <div className="flex flex-col gap-6 p-5 sm:p-6 lg:flex-row lg:items-center">
          <ScoreRing value={a.score} color={v.color} size={108} label={t("fit")} />
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <VerdictBadge verdict={a.verdict} size="md" />
              {app.tests?.passed && <Badge tone="success" icon={<CircleCheck className="size-3" />}>{t("Tests passed")}</Badge>}
              {app.stopped && <Badge tone="neutral">{t("No documents yet")}</Badge>}
            </div>
            <h1 className="mt-2.5 text-2xl font-semibold tracking-tight text-fg">{a.company}</h1>
            <p className="text-base text-muted">{a.role}</p>
            <p className="mt-3 max-w-3xl text-sm leading-relaxed text-fg">{a.summary}</p>
            <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2">
              <Meta icon={<Calendar className="size-4" />}>{formatDate(app.created)}</Meta>
              <Meta icon={<Languages className="size-4" />}>{t("{lang} documents", { lang: languageName(app.language) })}</Meta>
              {typeof a.metrics?.location === "string" && a.metrics.location && <Meta icon={<MapPin className="size-4" />}>{a.metrics.location}</Meta>}
              {deadline && deadline !== "not stated" && <Meta icon={<Clock className="size-4" />}>{t("Deadline {date}", { date: deadline })}</Meta>}
              {app.offer_url && <a href={app.offer_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-sm font-medium text-brand-ink hover:underline"><ExternalLink className="size-4" />{t("Original offer")}</a>}
            </div>
          </div>
          <div className="flex shrink-0 flex-wrap gap-2 lg:flex-col">
            {complete && <ExportMenu app={app} />}
            <Button variant="ghost" icon={<Trash2 className="size-4" />} onClick={() => setDeleteOpen(true)}>{t("Delete")}</Button>
          </div>
        </div>
        {app.stopped && !job && (
          <div className="rounded-b-2xl border-t border-line bg-subtle/50 px-5 py-4 sm:px-6">
            <Alert tone="warning" title={t("Stopped after the assessment")}
              action={<Button variant="primary" size="sm" icon={<Sparkles className="size-4" />} loading={busy} onClick={generate}>{t("Generate anyway")}</Button>}>
              {t("This offer does not look suitable, so no CV or letter was written. You can still generate them.")}
            </Alert>
          </div>
        )}
      </Card>

      {job && <div className="mt-6"><JobProgress job={job} title={t("Writing your CV and letter")} /></div>}

      <Tabs tabs={tabs} value={tab} onChange={setTab} className="mt-8" />
      <div className="mt-6">
        {tab === "overview" && <Overview a={a} metrics={app.metrics} />}
        {tab === "cv" && complete && <CvTab app={app} />}
        {tab === "letter" && complete && <LetterTab app={app} />}
        {tab === "tests" && complete && <TestsTab app={app} />}
        {tab === "feedback" && complete && <FeedbackTab app={app} />}
        {tab === "offer" && (
          <Card>
            <CardHeader title={t("Original offer")} description={app.offer_url ? app.offer_url : t("Pasted text")} icon={<FileText className="size-4" />} />
            <pre dir="auto" className="mx-5 my-5 max-h-[70vh] overflow-auto rounded-xl bg-subtle/60 p-5 font-sans text-sm leading-relaxed whitespace-pre-wrap text-fg sm:mx-6">{app.offer_markdown || t("Not stored.")}</pre>
          </Card>
        )}
      </div>

      {app.usage?.calls ? (
        <p className="mt-8 text-xs text-faint">
          {app.model} · {t("{n} AI calls", { n: app.usage.calls })} · {t("updated {when}", { when: timeAgo(app.completed ?? app.created) })}
        </p>
      ) : null}

      <Dialog open={deleteOpen} onClose={() => setDeleteOpen(false)} size="sm" icon={<Trash2 className="size-5" />}
        title={t("Delete this application?")} description={t("{offer}. Its CV, letter and reports are deleted.", { offer: `${a.company} – ${a.role}` })}
        footer={<>
          <Button variant="ghost" onClick={() => setDeleteOpen(false)}>{t("Cancel")}</Button>
          <Button variant="danger" loading={busy} onClick={remove} icon={<Trash2 className="size-4" />} data-autofocus>{t("Delete")}</Button>
        </>} />
    </div>
  );
}
