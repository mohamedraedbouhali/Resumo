import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ClipboardList, Crown, FileCheck2, Gauge, Link2, ListChecks, MessageSquareQuote, PenLine, Sparkles, Upload } from "lucide-react";
import { useApp, useJob } from "../context/AppContext";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import { formatDate, monthLabel } from "../lib/format";
import { t } from "../i18n";
import { Alert, Button, ButtonLink, Card, CardHeader, PageHeader } from "../components/ui";
import { Field, Input, Segmented, Select, Switch, Textarea } from "../components/forms";
import { JobProgress } from "../components/JobProgress";

export default function ApplyPage() {
  const { status, trackJob, jobs, openPlans } = useApp();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<"text" | "url">("text");
  const [text, setText] = useState("");
  const [url, setUrl] = useState("");
  const [language, setLanguage] = useState("auto");
  const [stop, setStop] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [prefs, setPrefs] = useState<{ contract: string; start: string } | null>(null);
  const [jobId, setJobId] = useState<string | null>(
    () => Object.values(jobs).filter((j) => j.kind === "apply" && j.status === "running").pop()?.id
      ?? status?.jobs.find((j) => j.kind === "apply")?.id ?? null,
  );
  const job = useJob(jobId);
  const running = job?.status === "running";
  const b = user?.billing;
  const noCredit = !!b && !b.active && b.free_left <= 0;

  useEffect(() => {
    if (job?.status === "done" && job.meta.slug) navigate(`/applications/${job.meta.slug}`);
  }, [job?.status, job?.meta.slug, navigate]);

  useEffect(() => {
    if (!status?.profile.ready) return;
    api.profile().then((p) => setPrefs({
      contract: p.preferences.contract,
      start: (p.preferences.start_window ?? []).map(monthLabel).join(", "),
    })).catch(() => null);
  }, [status?.profile.ready]);

  const pipeline = [
    { icon: <ClipboardList className="size-4" />, title: t("Read and measure the offer"), text: t("Contract, dates, location, languages, deadline, skills.") },
    { icon: <Gauge className="size-4" />, title: t("Fit verdict"), text: t("Scored /100 on 8 dimensions, with gaps and red flags.") },
    { icon: <PenLine className="size-4" />, title: t("CV and motivation letter"), text: t("One page, in the offer's language, from your facts only.") },
    { icon: <ListChecks className="size-4" />, title: t("Tested and fixed"), text: t("ATS, recruiter checks and language, fixed up to 2 rounds.") },
    { icon: <MessageSquareQuote className="size-4" />, title: t("Recruiter feedback"), text: t("Shortlist odds, interview questions, LinkedIn note.") },
  ];

  const submit = async () => {
    setError(null);
    if (noCredit) return openPlans();
    if (mode === "text" && text.trim().length < 200) return setError(t("Paste the full offer text: at least a few lines (title, missions, profile)."));
    if (mode === "url" && !/^https?:\/\//i.test(url.trim())) return setError(t("Paste a link that starts with http:// or https://"));
    setStarting(true);
    try {
      const { job_id } = await api.apply({
        offer_text: mode === "text" ? text : "",
        offer_url: mode === "url" ? url.trim() : "",
        language,
        stop_if_unsuitable: stop,
      });
      trackJob(job_id);
      setJobId(job_id);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setStarting(false);
    }
  };

  const ready = status?.profile.ready;
  const credit = !b ? null : b.active && b.plan?.until
    ? t("Plan active until {date}", { date: formatDate(b.plan.until) })
    : b.free_left > 0 ? t("{n} of {total} free CVs left", { n: b.free_left, total: b.free_limit }) : t("No free CVs left");

  return (
    <div>
      <PageHeader title={t("New application")} description={t("Paste an offer. Resumo checks whether it suits you, then writes a tailored one-page CV and a motivation letter from your own facts, in a few seconds.")} />

      {status && !ready && (
        <Alert tone="warning" title={t("Upload your CVs first")} className="mb-6" action={<ButtonLink to="/profile/upload" size="sm" variant="secondary" icon={<Upload className="size-4" />}>{t("Upload CVs")}</ButtonLink>}>
          {t("The CV and the letter are written from your profile.")}
        </Alert>
      )}
      {ready && noCredit && (
        <Alert tone="warning" title={t("You have used your {n} free CVs", { n: b?.free_limit ?? 3 })} className="mb-6"
          action={<Button size="sm" variant="primary" icon={<Crown className="size-4" />} onClick={openPlans}>{t("See the plans")}</Button>}>
          {t("Choose a plan to keep creating tailored CVs and letters.")}
        </Alert>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader title={t("The offer")} description={t("Pasting the text is the most reliable: LinkedIn and Indeed often block robots.")}
              actions={<Segmented value={mode} onChange={setMode} options={[{ value: "text", label: <><ClipboardList className="size-4" /> {t("Paste text")}</> }, { value: "url", label: <><Link2 className="size-4" /> {t("Link")}</> }]} />} />
            <div className="space-y-5 p-5 sm:p-6">
              {mode === "text" ? (
                <Field hint={<span className="flex justify-between gap-3"><span>{t("Title, company, location, missions, profile, how to apply.")}</span><span className="tabular-nums">{t("{n} characters", { n: text.length.toLocaleString() })}</span></span>}>
                  <Textarea value={text} onChange={(e) => setText(e.target.value)} rows={14} disabled={running} dir="auto"
                    placeholder={t("Data Engineer Intern – Acme Analytics\nParis, hybrid · 6 months from February 2027\n\nYour missions\n- …\n\nProfile\n- …")} />
                </Field>
              ) : (
                <Field label={t("Link to the offer")} hint={t("Job boards with structured data (Welcome to the Jungle, company career pages, Greenhouse, Lever…) work best.")}>
                  <Input type="url" dir="ltr" value={url} onChange={(e) => setUrl(e.target.value)} disabled={running} placeholder="https://…" />
                </Field>
              )}
              <div className="grid gap-5 border-t border-line pt-5 sm:grid-cols-2">
                <Field label={t("Language of the CV and letter")} hint={language === "ar" && !status?.profile.has_ar ? t("Upload your Arabic CV first (Upload CVs).") : undefined}>
                  <Select value={language} onChange={(e) => setLanguage(e.target.value)} disabled={running}>
                    <option value="auto">{t("Same as the offer")}</option>
                    <option value="fr">{t("French")}</option>
                    <option value="en">{t("English")}</option>
                    <option value="ar">{t("Arabic")}</option>
                  </Select>
                </Field>
                <div className="sm:pt-7">
                  <Switch checked={stop} onChange={setStop} label={t("Stop if the offer is not suitable")} description={t("Skips the documents for an unsuitable offer. You can still generate them afterwards.")} />
                </div>
              </div>
              {error && <Alert tone="danger">{error}</Alert>}
            </div>
            <div className="flex items-center justify-end gap-3 border-t border-line px-5 py-4 sm:px-6">
              {credit && (
                <button type="button" onClick={openPlans} className="me-auto inline-flex items-center gap-1.5 text-xs text-faint hover:text-fg">
                  <Crown className="size-3.5" /> {credit}
                </button>
              )}
              <Button variant="primary" size="lg" icon={noCredit ? <Crown className="size-4.5" /> : <Sparkles className="size-4.5" />} onClick={submit} loading={starting}
                disabled={running || !ready || (language === "ar" && !status?.profile.has_ar)}>
                {noCredit ? t("See the plans") : t("Generate CV and letter")}
              </Button>
            </div>
          </Card>

          {job && <JobProgress job={job} title={job.meta.company ? `${job.meta.company} – ${job.meta.role}` : t("New application")} hint={t("you can leave this page, it keeps running")} />}
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader title={t("What happens")} icon={<FileCheck2 className="size-4" />} />
            <ol className="space-y-4 px-5 pt-4 pb-5 sm:px-6">
              {pipeline.map((p, i) => (
                <li key={p.title} className="flex gap-3">
                  <div className="grid size-8 shrink-0 place-items-center rounded-lg bg-subtle text-muted ring-1 ring-line">{p.icon}</div>
                  <div>
                    <p className="text-sm font-medium text-fg"><span className="text-faint">{i + 1}.</span> {p.title}</p>
                    <p className="text-xs text-muted">{p.text}</p>
                  </div>
                </li>
              ))}
            </ol>
          </Card>
          {prefs && (
            <Card>
              <CardHeader title={t("Judged against your preferences")} />
              <dl className="space-y-2 px-5 pt-3 pb-5 text-sm sm:px-6">
                <div className="flex justify-between gap-3"><dt className="text-muted">{t("Contract")}</dt><dd className="text-end font-medium text-fg">{prefs.contract || t("not set")}</dd></div>
                <div className="flex justify-between gap-3"><dt className="text-muted">{t("Start")}</dt><dd className="text-end font-medium text-fg">{prefs.start || t("not set")}</dd></div>
              </dl>
              <div className="px-5 pb-5 sm:px-6"><ButtonLink to="/profile?tab=preferences" size="sm" variant="secondary" className="w-full">{t("Edit preferences")}</ButtonLink></div>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
