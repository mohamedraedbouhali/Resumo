import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Briefcase, CircleHelp, Download, ExternalLink, FileText, Globe, Languages, Mail, MapPin, Phone, Plus, RefreshCw, Save, Trash2, Upload, UserRound } from "lucide-react";
import { api } from "../lib/api";
import type { ContactItem, CvContent, Preferences, Profile } from "../lib/types";
import { bytes, cn, formatDate, initials, scoreTone, timeAgo } from "../lib/format";
import { useApp } from "../context/AppContext";
import { t, tx } from "../i18n";
import { useToast } from "../components/Toast";
import { Alert, Badge, Button, ButtonA, ButtonLink, Card, CardHeader, EmptyState, PageLoader, SectionLabel } from "../components/ui";
import { Field, Input, MonthTags, Segmented, Select, Switch, TagInput, Textarea } from "../components/forms";
import { Stat } from "../components/Score";
import { Tabs, useTab } from "../components/Tabs";
import { PdfFrame } from "../components/Report";

const CEFR = ["A1", "A2", "B1", "B2", "C1", "C2"];
const EMPTY_PREFS: Preferences = {
  contract: "", start_window: [], start_negotiable: [], duration_months: { ideal: null, min: null, max: null },
  target_roles: [], acceptable_roles: [], not_interested: [], home_city: "", home_country: "", home_cities: [],
  open_to_remote: true, open_to_abroad: false, languages: {}, dealbreakers: [], notes: "",
};

function contactIcon(item: ContactItem) {
  const u = item.url ?? "";
  if (u.startsWith("mailto:")) return <Mail className="size-3.5" />;
  if (u.startsWith("tel:")) return <Phone className="size-3.5" />;
  if (!u) return <MapPin className="size-3.5" />;
  return <Globe className="size-3.5" />;
}

function toConfirm(md: string): string[] {
  const part = md.split(/^## To confirm.*$/m)[1] ?? "";
  return part.split("\n").map((l) => l.replace(/^\s*(\d+\.|-)\s*/, "").trim()).filter((l) => l && l !== "nothing yet" && !l.startsWith("#"));
}

function Section({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <div className="grid gap-x-10 gap-y-4 border-b border-line py-7 first:pt-2 last:border-0 lg:grid-cols-3">
      <div>
        <h3 className="text-sm font-semibold text-fg">{t(title)}</h3>
        {description && <p className="mt-1 text-sm text-muted">{t(description)}</p>}
      </div>
      <div className="space-y-4 lg:col-span-2">{children}</div>
    </div>
  );
}

type LangRow = [string, string];
const toRecord = (rows: LangRow[]) => Object.fromEntries(rows.filter(([k]) => k.trim()));

/** Rows live locally (so a half-typed or empty row survives); the parent gets the clean record. */
function LanguagesEditor({ value, onChange }: { value: Record<string, string>; onChange: (v: Record<string, string>) => void }) {
  const [rows, setRows] = useState<LangRow[]>(() => Object.entries(value));
  useEffect(() => {
    // the parent changed it (load, discard): start again from its value
    setRows((cur) => (JSON.stringify(toRecord(cur)) === JSON.stringify(value) ? cur : Object.entries(value)));
  }, [value]);
  const set = (next: LangRow[]) => {
    setRows(next);
    onChange(toRecord(next));
  };
  return (
    <div className="space-y-2">
      {rows.map(([name, level], i) => (
        <div key={i} className="flex items-center gap-2">
          <div className="min-w-0 flex-1">
            <Input value={name} placeholder={t("e.g. english")} onChange={(e) => set(rows.map((r, j) => (j === i ? [e.target.value, r[1]] : r)))} />
          </div>
          <div className="w-36 shrink-0">
            <Select value={level} onChange={(e) => set(rows.map((r, j) => (j === i ? [r[0], e.target.value] : r)))}>
              {CEFR.map((c) => <option key={c} value={c}>{c}{c === "C2" ? ` / ${t("native")}` : ""}</option>)}
            </Select>
          </div>
          <button type="button" onClick={() => set(rows.filter((_, j) => j !== i))} className="grid w-9.5 shrink-0 place-items-center rounded-lg text-faint hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-500/10" aria-label={t("Remove language")}>
            <Trash2 className="size-4" />
          </button>
        </div>
      ))}
      <Button size="sm" variant="ghost" icon={<Plus className="size-4" />} onClick={() => set([...rows, ["", "B2"]])}>
        {t("Add a language")}
      </Button>
    </div>
  );
}

function PreferencesForm({ value, onChange }: { value: Preferences; onChange: (p: Preferences) => void }) {
  const up = <K extends keyof Preferences>(k: K, v: Preferences[K]) => onChange({ ...value, [k]: v });
  const dur = value.duration_months ?? { ideal: null, min: null, max: null };
  const num = (s: string) => (s === "" ? null : Number(s));
  const homeKey = value.home_city.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
  return (
    <div>
      <Section title="What you are looking for" description="Contract, start and duration: the first things a recruiter checks.">
        <Field label={t("Contract")} hint={t("e.g. 6-month end-of-study internship, permanent position, apprenticeship")}>
          <Input value={value.contract} onChange={(e) => up("contract", e.target.value)} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("Start months")}><MonthTags value={value.start_window} onChange={(v) => up("start_window", v)} /></Field>
          <Field label={t("Also acceptable")}><MonthTags value={value.start_negotiable} onChange={(v) => up("start_negotiable", v)} /></Field>
        </div>
        <div className="grid grid-cols-3 gap-3">
          <Field label={t("Ideal duration")}><Input type="number" min={0} value={dur.ideal ?? ""} placeholder={t("months")} onChange={(e) => up("duration_months", { ...dur, ideal: num(e.target.value) })} /></Field>
          <Field label={t("Minimum")}><Input type="number" min={0} value={dur.min ?? ""} onChange={(e) => up("duration_months", { ...dur, min: num(e.target.value) })} /></Field>
          <Field label={t("Maximum")}><Input type="number" min={0} value={dur.max ?? ""} onChange={(e) => up("duration_months", { ...dur, max: num(e.target.value) })} /></Field>
        </div>
      </Section>
      <Section title="Roles" description="Used to score how well each offer matches what you want.">
        <Field label={t("Target roles")} hint={t("Press Enter or comma to add.")}><TagInput value={value.target_roles} onChange={(v) => up("target_roles", v)} placeholder="Data Engineer, ML Engineer…" /></Field>
        <Field label={t("Also acceptable")}><TagInput value={value.acceptable_roles} onChange={(v) => up("acceptable_roles", v)} /></Field>
        <Field label={t("Not interested in")}><TagInput value={value.not_interested} onChange={(v) => up("not_interested", v)} /></Field>
      </Section>
      <Section title="Location" description="Where you can work.">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("Home city")}><Input value={value.home_city} onChange={(e) => up("home_city", e.target.value)} /></Field>
          <Field label={t("Country")}><Input value={value.home_country} onChange={(e) => up("home_country", e.target.value)} /></Field>
        </div>
        <Field label={t("Other acceptable cities")}>
          <TagInput value={value.home_cities.filter((c) => c !== homeKey)} onChange={(v) => up("home_cities", v)} placeholder={t("nearby cities")} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Switch checked={value.open_to_remote} onChange={(v) => up("open_to_remote", v)} label={t("Full remote is fine")} />
          <Switch checked={value.open_to_abroad} onChange={(v) => up("open_to_abroad", v)} label={t("Open to working abroad")} description={t("Visa and internship-agreement steps are flagged.")} />
        </div>
      </Section>
      <Section title="Languages" description="CEFR levels, compared with what each offer requires.">
        <LanguagesEditor value={value.languages} onChange={(v) => up("languages", v)} />
      </Section>
      <Section title="Deal-breakers and notes" description="Anything that makes an offer a clear no.">
        <Field label={t("Deal-breakers")} hint={t("One per line.")}>
          <Textarea rows={3} value={value.dealbreakers.join("\n")} onChange={(e) => up("dealbreakers", e.target.value.split("\n"))} />
        </Field>
        <Field label={t("Notes")}><Textarea rows={2} value={value.notes} onChange={(e) => up("notes", e.target.value)} /></Field>
      </Section>
    </div>
  );
}

function JsonEditor({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const valid = useMemo(() => { try { JSON.parse(value); return true; } catch { return value.trim() === ""; } }, [value]);
  return (
    <div>
      <div className="mb-2 flex justify-end">
        <Badge tone={valid ? "success" : "danger"}>{value.trim() === "" ? t("Empty") : valid ? t("Valid JSON") : t("Invalid JSON")}</Badge>
      </div>
      <Textarea value={value} onChange={(e) => onChange(e.target.value)} spellCheck={false} dir="ltr" className="h-[60vh] min-h-96 font-mono text-[0.8rem] leading-relaxed whitespace-pre" />
    </div>
  );
}

export default function ProfilePage() {
  const { refreshStatus } = useApp();
  const toast = useToast();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [prefs, setPrefs] = useState<Preferences>(EMPTY_PREFS);
  const [master, setMaster] = useState("");
  const [jsonFr, setJsonFr] = useState("");
  const [jsonEn, setJsonEn] = useState("");
  const [jsonAr, setJsonAr] = useState("");
  const [lang, setLang] = useState<"fr" | "en" | "ar">("en");
  const [rawLang, setRawLang] = useState<"fr" | "en" | "ar">("en");
  const [saving, setSaving] = useState(false);
  const [checking, setChecking] = useState(false);

  const load = (p: Profile) => {
    setProfile(p);
    setPrefs({ ...EMPTY_PREFS, ...p.preferences });
    setMaster(p.master_profile);
    setJsonFr(JSON.stringify(p.cv_fr, null, 2));
    setJsonEn(JSON.stringify(p.cv_en, null, 2));
    setJsonAr(p.cv_ar ? JSON.stringify(p.cv_ar, null, 2) : "");
  };
  useEffect(() => { api.profile().then(load).catch((e) => setLoadError(e.message)); }, []);

  const dirty = !!profile && (
    JSON.stringify(prefs) !== JSON.stringify({ ...EMPTY_PREFS, ...profile.preferences }) ||
    master !== profile.master_profile ||
    jsonFr !== JSON.stringify(profile.cv_fr, null, 2) ||
    jsonEn !== JSON.stringify(profile.cv_en, null, 2) ||
    jsonAr !== (profile.cv_ar ? JSON.stringify(profile.cv_ar, null, 2) : "")
  );

  const confirmList = toConfirm(profile?.master_profile ?? "");
  const tabs = [
    { id: "preferences", label: t("Preferences") },
    { id: "previews", label: t("CV previews") },
    { id: "facts", label: t("Fact sheet"), count: confirmList.length ? t("{n} to confirm", { n: confirmList.length }) : undefined },
    { id: "data", label: t("Raw data") },
    { id: "files", label: t("Uploaded files") },
  ];
  const [tab, setTab] = useTab(tabs, "preferences");

  if (loadError) return <Alert tone="danger" title={t("Could not load the profile")}>{loadError}</Alert>;
  if (!profile) return <PageLoader />;
  if (!profile.status.ready)
    return (
      <Card>
        <EmptyState icon={<UserRound className="size-5" />} title={t("No profile yet")} description={t("Upload your CVs: your information is extracted into a profile you can review here.")}
          action={<ButtonLink to="/profile/upload" variant="primary" icon={<Upload className="size-4" />}>{t("Upload my CVs")}</ButtonLink>} />
      </Card>
    );

  const cv = (profile.cv_en ?? profile.cv_fr) as CvContent;
  const checks = profile.checks ?? {};
  const langs = (["fr", "en", "ar"] as const).filter((l) => l !== "ar" || checks.ar);
  const both = (fn: (c: NonNullable<Profile["checks"]["fr"]>) => number | undefined | null) =>
    langs.map((l) => (checks[l] ? fn(checks[l]!) : undefined));
  const ats = both((c) => c.uploaded_ats?.score);
  const rec = both((c) => c.recruiter?.score);
  const errs = both((c) => c.text?.errors);
  const pair = (v: Array<number | null | undefined>) => v.map((x, i) => `${langs[i].toUpperCase()} ${x ?? "–"}`).join(" · ");
  const worst = (v: Array<number | null | undefined>) => {
    const n = v.filter((x): x is number => typeof x === "number");
    return n.length ? Math.min(...n) : null;
  };

  const save = async () => {
    let cvFr: CvContent, cvEn: CvContent, cvAr: CvContent | null;
    try {
      cvFr = JSON.parse(jsonFr);
      cvEn = JSON.parse(jsonEn);
      cvAr = jsonAr.trim() ? JSON.parse(jsonAr) : null;
    } catch (e) {
      setTab("data");
      toast({ kind: "error", title: t("The CV data is not valid JSON"), description: (e as Error).message });
      return;
    }
    setSaving(true);
    try {
      const clean = { ...prefs, dealbreakers: prefs.dealbreakers.map((d) => d.trim()).filter(Boolean) };
      const r = await api.saveProfile({ cv_fr: cvFr, cv_en: cvEn, cv_ar: cvAr, master_profile: master, preferences: clean });
      load(r.profile);
      await refreshStatus();
      toast({ kind: "success", title: t("Profile saved"), description: t("Stored in MongoDB. Your CVs were tested again.") });
    } catch (e) {
      toast({ kind: "error", title: t("Could not save"), description: (e as Error).message });
    } finally {
      setSaving(false);
    }
  };
  const recheck = async () => {
    setChecking(true);
    try {
      const c = await api.refreshChecks();
      setProfile({ ...profile, checks: c });
    } finally {
      setChecking(false);
    }
  };

  return (
    <div className={cn(dirty && "pb-24")}>
      <Card className="overflow-hidden">
        <div className="h-20 bg-gradient-to-r from-blue-600/15 via-violet-500/10 to-transparent" />
        <div className="-mt-10 flex flex-col gap-5 px-5 pb-6 sm:flex-row sm:items-end sm:justify-between sm:px-6">
          <div className="flex items-end gap-4">
            <div className="grid size-20 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-blue-600 to-sky-500 text-2xl font-semibold text-white shadow-lg ring-4 ring-surface">
              {initials(cv.name)}
            </div>
            <div className="min-w-0 pb-1">
              <h1 className="text-2xl font-semibold tracking-tight text-fg">{cv.name}</h1>
              <p className="text-sm text-muted">{cv.headline}</p>
            </div>
          </div>
          <div className="flex gap-2">
            <ButtonLink to="/profile/upload" variant="secondary" icon={<Upload className="size-4" />}>{t("Replace CVs")}</ButtonLink>
            <Button variant="primary" icon={<Save className="size-4" />} onClick={save} loading={saving} disabled={!dirty}>{t("Save changes")}</Button>
          </div>
        </div>
        <div className="flex flex-wrap gap-x-5 gap-y-2 border-t border-line px-5 py-3.5 text-sm sm:px-6">
          {cv.contact.flat().map((c) => (
            <span key={c.text} className="inline-flex items-center gap-1.5 text-muted">
              <span className="text-faint">{contactIcon(c)}</span>
              {c.url && !c.url.startsWith("tel:") ? <a href={c.url} target="_blank" rel="noreferrer" className="hover:text-fg hover:underline">{c.text}</a> : c.text}
            </span>
          ))}
          <span className="ms-auto text-xs text-faint">{t("Updated {when}", { when: timeAgo(profile.updated_at) })}</span>
        </div>
      </Card>

      <div className="mt-6 grid gap-4 sm:grid-cols-3">
        <Stat label={t("ATS score of your uploaded CVs")} value={ats.some((x) => x != null) ? pair(ats) : "–"} sub={t("how parsers read your current PDFs")} tone={scoreTone(worst(ats))} />
        <Stat label={t("Recruiter checks")} value={pair(rec)} sub={t("6-second scan, bullets, clichés, skills")} tone={scoreTone(worst(rec))} />
        <Stat label={t("Language & punctuation errors")} value={pair(errs)} sub={t("in your current CVs")} tone={errs.some((e) => (e ?? 0) > 0) ? "warning" : "success"} />
      </div>

      {(confirmList.length > 0 || (profile.extraction.warnings ?? []).length > 0) && (
        <div className="mt-6 space-y-3">
          {(profile.extraction.warnings ?? []).length > 0 && (
            <Alert tone="warning" title={t("Check these points")}>
              <ul className="mt-1 list-disc space-y-0.5 ps-4">{profile.extraction.warnings!.map((w) => <li key={w}>{tx(w)}</li>)}</ul>
            </Alert>
          )}
          {confirmList.length > 0 && (
            <Alert tone="info" title={t("{n} fact(s) to confirm", { n: confirmList.length })}
              action={<Button size="sm" variant="secondary" icon={<CircleHelp className="size-4" />} onClick={() => setTab("facts")}>{t("Open fact sheet")}</Button>}>
              {t("Unclear or conflicting facts are never used on your CVs until you fix them in the fact sheet.")}
            </Alert>
          )}
        </div>
      )}

      <Tabs tabs={tabs} value={tab} onChange={setTab} className="mt-8" />

      <div className="mt-6">
        {tab === "preferences" && (
          <Card>
            <CardHeader title={t("Job-search preferences")} description={t("Used to judge each offer: contract, dates, roles, location and languages.")} icon={<Briefcase className="size-4" />} />
            <div className="px-5 pb-2 sm:px-6"><PreferencesForm value={prefs} onChange={setPrefs} /></div>
          </Card>
        )}

        {tab === "previews" && (
          <Card>
            <CardHeader title={t("Your CVs, rebuilt from the extracted data")}
              description={t("If something is missing or wrong here, fix it in Raw data or the fact sheet.")}
              actions={
                <>
                  <Segmented value={lang} onChange={setLang} options={[{ value: "fr", label: t("French") }, { value: "en", label: t("English") }, { value: "ar", label: t("Arabic") }]} />
                  {profile.previews[lang] && <ButtonA href={profile.previews[lang]} target="_blank" rel="noreferrer" variant="ghost" size="sm" icon={<ExternalLink className="size-4" />}>{t("Open")}</ButtonA>}
                </>
              } />
            <div className="p-5 sm:p-6">
              {profile.previews[lang] ? <PdfFrame key={lang} src={profile.previews[lang]!} title={t("CV preview")} /> : <p className="text-sm text-faint">{lang === "ar" ? t("No Arabic CV yet: upload one (Replace CVs) to make CVs in Arabic.") : t("No CV in this language.")}</p>}
            </div>
          </Card>
        )}

        {tab === "facts" && (
          <div className="grid gap-6 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader title={t("Fact sheet")} description={t("Every fact merged from both CVs, in Markdown. The only source your CVs and letters may use.")} icon={<FileText className="size-4" />} />
              <div className="p-5 sm:p-6">
                <Textarea value={master} onChange={(e) => setMaster(e.target.value)} spellCheck={false} dir="auto" className="h-[65vh] min-h-96 font-mono text-[0.8rem] leading-relaxed" />
              </div>
            </Card>
            <Card className="h-fit">
              <CardHeader title={t("To confirm")} description={t("Answer these by editing the fact sheet, then remove the line.")} icon={<CircleHelp className="size-4" />} />
              <div className="px-5 pt-4 pb-5 sm:px-6">
                {confirmList.length ? (
                  <ol className="space-y-3 text-sm">
                    {confirmList.map((c, i) => (
                      <li key={i} className="flex gap-2.5">
                        <span className="grid size-5 shrink-0 place-items-center rounded-full bg-sky-100 text-[0.7rem] font-semibold text-sky-700 dark:bg-sky-500/15 dark:text-sky-400">{i + 1}</span>
                        <span className="text-fg">{c}</span>
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p className="text-sm text-faint">{t("Nothing to confirm.")}</p>
                )}
              </div>
            </Card>
          </div>
        )}

        {tab === "data" && (
          <Card>
            <CardHeader title={t("Raw CV data")} description={t("The exact JSON used to build your CVs (cv_builder.py schema).")}
              actions={<Segmented value={rawLang} onChange={setRawLang} options={[{ value: "fr", label: t("French") }, { value: "en", label: t("English") }, { value: "ar", label: t("Arabic") }]} />} />
            <div className="p-5 sm:p-6">
              {rawLang === "fr" ? <JsonEditor value={jsonFr} onChange={setJsonFr} /> : rawLang === "en" ? <JsonEditor value={jsonEn} onChange={setJsonEn} /> : <JsonEditor value={jsonAr} onChange={setJsonAr} />}
            </div>
          </Card>
        )}

        {tab === "files" && (
          <Card>
            <CardHeader title={t("Uploaded files")} description={t("The originals, stored in MongoDB (GridFS).")}
              actions={<Button size="sm" variant="secondary" icon={<RefreshCw className="size-4" />} loading={checking} onClick={recheck}>{t("Re-run checks")}</Button>} />
            <ul className="mt-4 divide-y divide-line border-t border-line">
              {(["fr", "en", "ar"] as const).map((l) => {
                const u = profile.uploads[l];
                return (
                  <li key={l} className="flex items-center gap-4 px-5 py-4 sm:px-6">
                    <div className="grid size-10 place-items-center rounded-xl bg-subtle text-xs font-bold text-muted ring-1 ring-line">{l.toUpperCase()}</div>
                    <div className="min-w-0 flex-1">
                      {u ? (
                        <>
                          <p className="truncate text-sm font-medium text-fg">{u.filename}</p>
                          <p className="text-xs text-faint">{bytes(u.size)} · {t("uploaded {date}", { date: formatDate(u.uploaded_at) })}</p>
                        </>
                      ) : (
                        <p className="text-sm text-faint">{l === "fr" ? t("No French file: a copy of the English CV with French titles.") : l === "en" ? t("No English file: a copy of the French CV with English titles.") : t("No Arabic file (optional).")}</p>
                      )}
                    </div>
                    {u && profile.upload_urls[l] && (
                      <ButtonA href={profile.upload_urls[l]} target="_blank" rel="noreferrer" variant="secondary" size="sm" icon={<Download className="size-4" />}>{t("Open")}</ButtonA>
                    )}
                  </li>
                );
              })}
            </ul>
            <div className="px-5 py-5 sm:px-6">
              <SectionLabel className="mb-3">{t("Languages in your CV")}</SectionLabel>
              <div className="flex flex-wrap gap-1.5">
                {Object.entries(prefs.languages).map(([k, v]) => <Badge key={k} tone="brand" icon={<Languages className="size-3" />}>{k} {v}</Badge>)}
              </div>
            </div>
          </Card>
        )}
      </div>

      {dirty && (
        <div className="fixed inset-x-0 bottom-0 z-30 animate-slide-up border-t border-line bg-surface/90 backdrop-blur-lg">
          <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
            <p className="text-sm text-muted">{t("You have unsaved changes.")}</p>
            <div className="flex gap-2">
              <Button variant="ghost" onClick={() => load(profile)}>{t("Discard")}</Button>
              <Button variant="primary" icon={<Save className="size-4" />} onClick={save} loading={saving}>{t("Save changes")}</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
