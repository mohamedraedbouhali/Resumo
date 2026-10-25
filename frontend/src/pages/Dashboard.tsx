import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Briefcase, CircleCheck, FileText, Gauge, Plus, Sparkles, Target, Upload, UserRound } from "lucide-react";
import { useApp } from "../context/AppContext";
import { api } from "../lib/api";
import type { ApplicationSummary } from "../lib/types";
import { firstName, formatDate, initials, scoreTone, timeAgo } from "../lib/format";
import { t } from "../i18n";
import { Badge, ButtonLink, Card, CardHeader, EmptyState, PageHeader, PageLoader } from "../components/ui";
import { MiniBar, Stat } from "../components/Score";
import { VerdictBadge } from "../components/Report";
import RocketHero from "../components/RocketHero";

function Onboarding() {
  const { status } = useApp();
  const steps = [
    { icon: <Upload className="size-5" />, title: t("Upload your CVs"), text: t("Your French and English CVs (and Arabic if you have one). Every fact is extracted into your profile, with your own wording.") },
    { icon: <UserRound className="size-5" />, title: t("Check your profile"), text: t("Review what was extracted and say what you are looking for.") },
    { icon: <Sparkles className="size-5" />, title: t("Apply to offers"), text: t("Paste an offer: get a verdict, a one-page CV and a letter, tested and fixed.") },
  ];
  return (
    <div className="space-y-8">
      <Card className="group relative overflow-hidden">
        <div className="pointer-events-none absolute -top-24 -end-24 size-72 rounded-full bg-gradient-to-br from-blue-600/20 to-sky-500/10 blur-3xl" />
        <RocketHero className="absolute top-1/2 end-12 hidden size-60 -translate-y-1/2 lg:block" />
        <div className="relative px-6 py-10 sm:px-10 sm:py-14">
          <div className="flex flex-wrap items-center gap-3">
            {status?.user && <span className="text-sm font-medium text-muted">{t("Welcome, {name}", { name: firstName(status.user.name) })}</span>}
          </div>
          <h1 className="mt-4 max-w-2xl text-3xl font-semibold tracking-tight text-fg sm:text-4xl">
            {t("Turn your CV into tailored applications")}
          </h1>
          <p className="mt-3 max-w-xl text-base text-muted">
            {t("One-page CVs and motivation letters written from your real experience only, checked like an ATS and a senior recruiter would, in the language of each offer.")}
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <ButtonLink to="/profile/upload" variant="primary" size="lg" icon={<Upload className="size-4.5" />}>{t("Upload my CVs")}</ButtonLink>
          </div>
        </div>
      </Card>
      <div className="grid gap-4 md:grid-cols-3">
        {steps.map((s, i) => (
          <Card key={s.title} className="p-5">
            <div className="flex items-center gap-3">
              <div className="grid size-10 place-items-center rounded-xl bg-brand-soft text-brand-ink">{s.icon}</div>
              <span className="text-xs font-semibold tracking-wider text-faint uppercase">{t("Step {n}", { n: i + 1 })}</span>
            </div>
            <h3 className="mt-4 font-semibold text-fg">{s.title}</h3>
            <p className="mt-1 text-sm text-muted">{s.text}</p>
          </Card>
        ))}
      </div>
    </div>
  );
}

export default function Dashboard() {
  const { status } = useApp();
  const [apps, setApps] = useState<ApplicationSummary[] | null>(null);

  useEffect(() => {
    if (status?.profile.ready) api.applications().then((r) => setApps(r.applications)).catch(() => setApps([]));
  }, [status?.profile.ready]);

  if (!status) return <PageLoader />;
  if (!status.profile.ready) return <Onboarding />;

  const done = (apps ?? []).filter((a) => a.status === "complete");
  const fits = (apps ?? []).filter((a) => a.verdict === "STRONG FIT" || a.verdict === "GOOD FIT").length;
  const avg = (xs: Array<number | null | undefined>) => {
    const v = xs.filter((x): x is number => typeof x === "number");
    return v.length ? Math.round(v.reduce((a, b) => a + b, 0) / v.length) : null;
  };
  const avgFit = avg((apps ?? []).map((a) => a.score));
  const avgAts = avg(done.map((a) => a.ats));
  const upcoming = (apps ?? []).filter((a) => typeof a.days_left === "number" && a.days_left >= 0).sort((a, b) => (a.days_left ?? 0) - (b.days_left ?? 0));
  const cvs: Array<[string, boolean | undefined, boolean]> = [
    [t("French CV"), status.profile.has_fr, false],
    [t("English CV"), status.profile.has_en, false],
    [t("Arabic CV"), status.profile.has_ar, true],
  ];

  return (
    <div>
      <PageHeader
        title={t("Welcome back, {name}", { name: firstName(status.profile.name) })}
        description={status.profile.headline || t("Your applications at a glance.")}
        actions={<ButtonLink to="/apply" variant="primary" icon={<Plus className="size-4" />}>{t("New application")}</ButtonLink>}
      />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label={t("Applications")} value={apps ? apps.length : "–"} sub={t("{n} with CV and letter", { n: done.length })} icon={<Briefcase className="size-4" />} />
        <Stat label={t("Good or strong fits")} value={apps ? fits : "–"} sub={t("worth applying to")} tone="success" icon={<Target className="size-4" />} />
        <Stat label={t("Average fit score")} value={avgFit ?? "–"} sub={t("out of 100")} tone={scoreTone(avgFit)} icon={<Gauge className="size-4" />} />
        <Stat label={t("Average ATS score")} value={avgAts ?? "–"} sub={t("of the generated CVs")} tone={scoreTone(avgAts)} icon={<CircleCheck className="size-4" />} />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2 lg:self-start">
          <CardHeader title={t("Recent applications")} description={t("The latest offers you analysed.")}
            actions={apps && apps.length > 0 ? <Link to="/applications" className="text-sm font-medium text-brand-ink hover:underline">{t("View all")}</Link> : null} />
          <div className="mt-3 pb-2">
            {apps === null ? (
              <div className="px-6 py-10 text-center text-sm text-faint">{t("Loading…")}</div>
            ) : apps.length === 0 ? (
              <EmptyState icon={<FileText className="size-5" />} title={t("No application yet")}
                description={t("Paste your first offer to get a verdict, a tailored CV and a letter.")}
                action={<ButtonLink to="/apply" variant="primary" icon={<Plus className="size-4" />}>{t("New application")}</ButtonLink>} />
            ) : (
              <ul className="divide-y divide-line">
                {apps.slice(0, 6).map((a) => (
                  <li key={a.slug}>
                    <Link to={`/applications/${a.slug}`} className="group flex items-center gap-4 px-5 py-3.5 transition-colors hover:bg-subtle/60 sm:px-6">
                      <div className="grid size-10 shrink-0 place-items-center rounded-xl bg-subtle text-sm font-semibold text-muted ring-1 ring-line">
                        {initials(a.company)}
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-semibold text-fg">{a.company}</p>
                        <p className="truncate text-sm text-muted">{a.role}</p>
                      </div>
                      <div className="hidden sm:block"><VerdictBadge verdict={a.verdict} /></div>
                      <div className="hidden md:block"><MiniBar value={a.score} /></div>
                      <span className="hidden w-20 text-end text-xs text-faint lg:block">{timeAgo(a.created)}</span>
                      <ArrowRight className="size-4 text-faint transition-transform group-hover:translate-x-0.5 rtl:group-hover:-translate-x-0.5 rtl:-scale-x-100" />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Card>

        <div className="space-y-6">
          <Card>
            <CardHeader title={t("Your profile")} description={status.profile.updated ? t("Updated {when}", { when: timeAgo(status.profile.updated) }) : undefined} />
            <div className="px-5 pt-4 pb-5 sm:px-6">
              <div className="flex items-center gap-3">
                <div className="grid size-12 place-items-center rounded-full bg-gradient-to-br from-blue-600 to-sky-500 text-base font-semibold text-white">
                  {initials(status.profile.name)}
                </div>
                <div className="min-w-0">
                  <p className="truncate font-semibold text-fg">{status.profile.name}</p>
                  <p className="truncate text-sm text-muted">{status.profile.headline}</p>
                </div>
              </div>
              <ul className="mt-4 space-y-2 text-sm">
                {cvs.map(([label, ok, optional]) => (
                  <li key={label} className="flex items-center justify-between">
                    <span className="text-muted">{label}</span>
                    <Badge tone={ok ? "success" : optional ? "neutral" : "warning"}>{ok ? t("Ready") : optional ? t("Optional") : t("Missing")}</Badge>
                  </li>
                ))}
              </ul>
              <div className="mt-5 flex gap-2">
                <ButtonLink to="/profile" variant="secondary" size="sm" className="flex-1">{t("Review profile")}</ButtonLink>
                <ButtonLink to="/profile/upload" variant="ghost" size="sm">{t("Replace CVs")}</ButtonLink>
              </div>
            </div>
          </Card>

          <Card>
            <CardHeader title={t("Upcoming deadlines")} />
            <div className="px-5 pt-3 pb-5 sm:px-6">
              {upcoming.length ? (
                <ul className="space-y-3">
                  {upcoming.slice(0, 4).map((a) => (
                    <li key={a.slug} className="flex items-center justify-between gap-3 text-sm">
                      <Link to={`/applications/${a.slug}`} className="min-w-0 truncate font-medium text-fg hover:underline">{a.company}</Link>
                      <Badge tone={(a.days_left ?? 0) <= 7 ? "danger" : (a.days_left ?? 0) <= 21 ? "warning" : "neutral"}>
                        {a.days_left === 0 ? t("today") : t("{n} days", { n: a.days_left })} · {formatDate(a.deadline)}
                      </Badge>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-faint">{t("No deadline found in your offers.")}</p>
              )}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
