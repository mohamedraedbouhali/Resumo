import { useEffect, useState, type CSSProperties, type FormEvent, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowRight, CircleCheck, FileText, Languages, Loader2, RefreshCw, ShieldCheck, Target, Zap } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { cn } from "../lib/format";
import { Alert, Button } from "../components/ui";
import { Field, Input, PasswordInput, PasswordRules, passwordOk } from "../components/forms";
import { ThemeToggle } from "../components/ThemeToggle";
import RocketMark from "../components/RocketMark";
import { LanguageSwitcher } from "../components/LanguageSwitcher";
import { t } from "../i18n";

const COMMAND = "python -m backend --reload";

const POINTS = [
  { icon: <Zap className="size-3.5" />, text: "Ready in seconds" },
  { icon: <ShieldCheck className="size-3.5" />, text: "Your real facts only" },
  { icon: <Languages className="size-3.5" />, text: "French, English or Arabic" },
];

/* --------------------------------------------------------- example card ---- */
/* Made-up offers for one made-up candidate: the card replays the app's work for each one. */
interface Example {
  role: string;
  company: string;
  place: string;
  lang: "EN" | "FR";
  verdict: "Strong fit" | "Good fit";
  score: number;
  ats: number;
  recruiter: number;
  typos: number; // found in the first draft, fixed to 0
  cv: string;
  letter: string;
}

const EXAMPLES: Example[] = [
  { role: "Data Engineer Intern", company: "Umbrella Analytics", place: "Paris · 6 months", lang: "EN", verdict: "Strong fit",
    score: 86, ats: 91, recruiter: 100, typos: 3, cv: "Sarah_MARTIN_umbrella-data-engineer.pdf", letter: "Sarah_MARTIN_cover_letter.pdf" },
  { role: "Stage PFE · Data Scientist", company: "Atelier Nova", place: "Lyon · 6 mois", lang: "FR", verdict: "Strong fit",
    score: 89, ats: 94, recruiter: 96, typos: 2, cv: "Sarah_MARTIN_atelier-nova-data-scientist.pdf", letter: "Sarah_MARTIN_lettre_motivation.pdf" },
  { role: "Machine Learning Intern", company: "Orbit Robotics", place: "Berlin · 5 months", lang: "EN", verdict: "Good fit",
    score: 78, ats: 88, recruiter: 92, typos: 4, cv: "Sarah_MARTIN_orbit-ml-intern.pdf", letter: "Sarah_MARTIN_cover_letter.pdf" },
  { role: "Alternance · Développeur IA", company: "Medina Labs", place: "Tunis · 12 mois", lang: "FR", verdict: "Good fit",
    score: 81, ats: 90, recruiter: 94, typos: 1, cv: "Sarah_MARTIN_medina-labs-developpeur-ia.pdf", letter: "Sarah_MARTIN_lettre_motivation.pdf" },
];

const VERDICT_STYLE: Record<Example["verdict"], { ring: string; badge: string }> = {
  "Strong fit": { ring: "#6ee7b7", badge: "bg-emerald-400/20 text-emerald-50 ring-emerald-300/40" },
  "Good fit": { ring: "#bef264", badge: "bg-lime-300/20 text-lime-50 ring-lime-200/40" },
};

const SHOW_MS = 6500; // how long each example stays
const SWAP_MS = 350; // fade between two examples

const reduceMotion = () => typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function useReducedMotion() {
  const [reduced, setReduced] = useState(reduceMotion);
  useEffect(() => {
    const m = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduced(m.matches);
    m.addEventListener("change", update);
    return () => m.removeEventListener("change", update);
  }, []);
  return reduced;
}

/** A number that counts from `from` to `to` (ease-out), after `delay` ms. */
function Count({ to, from = 0, delay = 0, ms = 900 }: { to: number; from?: number; delay?: number; ms?: number }) {
  const [value, setValue] = useState(() => (reduceMotion() ? to : from));
  useEffect(() => {
    if (reduceMotion()) return setValue(to);
    const start = performance.now() + delay;
    let frame = 0;
    const tick = (now: number) => {
      const t = Math.min(1, Math.max(0, (now - start) / ms));
      setValue(Math.round(from + (to - from) * (1 - (1 - t) ** 3)));
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [to, from, delay, ms]);
  return <>{value}</>;
}

/** What the app produces, replayed on a few made-up offers. Hover pauses it; the dots pick an example. */
function PreviewCard() {
  const [index, setIndex] = useState(0);
  const [leaving, setLeaving] = useState(false);
  const [paused, setPaused] = useState(false);
  const still = useReducedMotion();

  useEffect(() => {
    if (paused || still || leaving) return;
    const t = window.setTimeout(() => setLeaving(true), SHOW_MS);
    return () => window.clearTimeout(t);
  }, [index, paused, still, leaving]);
  useEffect(() => {
    if (!leaving) return;
    const t = window.setTimeout(() => { setIndex((i) => (i + 1) % EXAMPLES.length); setLeaving(false); }, SWAP_MS);
    return () => window.clearTimeout(t);
  }, [leaving]);

  const ex = EXAMPLES[index];
  const tone = VERDICT_STYLE[ex.verdict];
  const r = 26;
  const c = 2 * Math.PI * r;
  const files = [
    { name: ex.cv, doing: ex.lang === "FR" ? t("Writing the CV in French") : t("Writing the CV") },
    { name: ex.letter, doing: ex.lang === "FR" ? t("Writing the letter in French") : t("Writing the letter") },
  ];
  const stats = [
    { label: t("ATS score"), value: <Count to={ex.ats} delay={600} /> },
    { label: t("Recruiter"), value: <Count to={ex.recruiter} delay={800} /> },
    { label: t("Typos"), value: <Count from={ex.typos} to={0} delay={1300} ms={1100} /> },
  ];

  return (
    <div className="pc-float relative w-full max-w-md"
      onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)} onBlur={() => setPaused(false)}>
      <div className="relative rounded-2xl bg-white/[0.12] p-4 shadow-2xl shadow-blue-950/30 ring-1 ring-white/25 backdrop-blur-md">
        <span className="pointer-events-none absolute inset-0 overflow-hidden rounded-2xl">
          <span key={index} className="pc-sheen" />
        </span>
        <div className="absolute -top-2.5 start-5 flex items-center rounded-full bg-white px-1 shadow-sm">
          {EXAMPLES.map((e, n) => (
            <button key={n} type="button" onClick={() => { setLeaving(false); setIndex(n); }}
              aria-label={t("Example {n}: {role}", { n: n + 1, role: e.role })} aria-current={n === index}
              className="group/dot grid h-5 place-items-center px-0.5">
              <span className={cn("block h-1.5 rounded-full transition-all duration-300",
                n === index ? "w-4 bg-blue-600" : "w-1.5 bg-blue-200 group-hover/dot:bg-blue-400")} />
            </button>
          ))}
        </div>
        <span className="absolute -top-2.5 end-5 rounded-full bg-white px-2.5 py-0.5 text-[10px] font-bold tracking-wider text-blue-700 uppercase shadow-sm">
          {t("Example")}
        </span>

        <div key={index} className={leaving ? "pc-out" : "pc-in"}>
          <div className="flex items-center gap-4">
            <div className="relative size-16 shrink-0">
              <svg viewBox="0 0 64 64" className="-rotate-90">
                <circle cx="32" cy="32" r={r} fill="none" strokeWidth="6" className="stroke-white/20" />
                <circle cx="32" cy="32" r={r} fill="none" strokeWidth="6" strokeLinecap="round" stroke={tone.ring} className="pc-ring"
                  strokeDasharray={c} strokeDashoffset={c * (1 - ex.score / 100)} style={{ "--c": c } as CSSProperties} />
              </svg>
              <div className="absolute inset-0 grid place-items-center text-center leading-none">
                <div>
                  <p className="text-lg font-bold text-white tabular-nums"><Count to={ex.score} delay={250} ms={1300} /></p>
                  <p className="mt-0.5 text-[10px] text-blue-100">{t("fit")}</p>
                </div>
              </div>
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className={cn("pc-pop inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold ring-1", tone.badge)}>
                  <Target className="size-3" /> {t(ex.verdict)}
                </span>
                <span className="pc-pop inline-flex items-center gap-1 rounded-full bg-white/15 px-2 py-0.5 text-[11px] font-semibold text-white ring-1 ring-white/20"
                  style={{ animationDelay: "0.45s" }}>
                  <Languages className="size-3" /> {ex.lang === "FR" ? t("CV in French") : t("CV in English")}
                </span>
              </div>
              <p className="mt-1 truncate font-semibold text-white">{ex.role}</p>
              <p className="truncate text-sm text-blue-100">{ex.company} · {ex.place}</p>
            </div>
          </div>

          <div className="mt-3 grid grid-cols-3 gap-2">
            {stats.map((s, n) => (
              <div key={s.label} className="pc-rise rounded-xl bg-white/10 px-3 py-1.5 ring-1 ring-white/10" style={{ animationDelay: `${0.35 + n * 0.12}s` }}>
                <p className="text-base font-semibold text-white tabular-nums">{s.value}</p>
                <p className="text-[11px] text-blue-100">{s.label}</p>
              </div>
            ))}
          </div>

          <div className="mt-3 space-y-2">
            {files.map((f, n) => (
              <div key={n} className={cn("grid", n > 0 && "short:hidden")} style={{ "--d": `${0.5 + n * 0.6}s` } as CSSProperties}>
                <div className="pc-file flex items-center gap-2.5 rounded-xl bg-white px-3 py-1.5 shadow-sm [grid-area:1/1]">
                  <FileText className="size-4 shrink-0 text-blue-600" />
                  <span className="min-w-0 flex-1 truncate text-sm font-medium text-slate-800">{f.name}</span>
                  <CircleCheck className="pc-check size-4 shrink-0 text-emerald-500" />
                </div>
                <div aria-hidden="true" className="pc-work flex items-center gap-2.5 rounded-xl bg-white/90 px-3 py-1.5 [grid-area:1/1]">
                  <Loader2 className="size-4 shrink-0 animate-spin text-blue-600" />
                  <span className="min-w-0 flex-1 truncate text-sm text-slate-500">{f.doing}…</span>
                  <span className="relative h-1.5 w-16 shrink-0 overflow-hidden rounded-full bg-blue-100">
                    <span className="pc-bar absolute inset-y-0 start-0 rounded-full bg-blue-600" />
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

/** Exactly one screen tall on desktop: no scrolling; details drop out on short windows. */
function AuthLayout({ title, subtitle, children, footer }: { title: string; subtitle: string; children: ReactNode; footer: ReactNode }) {
  const { problem, recheck } = useAuth();
  const [checking, setChecking] = useState(false);
  return (
    <div className="flex min-h-dvh bg-canvas lg:h-dvh lg:overflow-hidden">
      <aside className="relative hidden w-[45%] max-w-[680px] shrink-0 flex-col justify-between overflow-hidden bg-gradient-to-br from-blue-700 via-blue-600 to-sky-500 px-10 py-8 lg:flex xl:px-14 short:py-6">
        <div className="pointer-events-none absolute -top-40 -start-24 size-[26rem] rounded-full bg-white/10 blur-3xl" />
        <div className="pointer-events-none absolute -end-32 -bottom-32 size-[30rem] rounded-full bg-sky-300/25 blur-3xl" />
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(rgba(255,255,255,0.10)_1px,transparent_1px)] [background-size:22px_22px]" />

        {/* rocket above the name: its take-off goes up-right, into empty space */}
        <div className="relative flex flex-col items-center gap-1">
          <span className="relative shrink-0">
            {/* soft light behind the rocket so its blues stand out on the blue panel */}
            <span className="pointer-events-none absolute -inset-3 rounded-full bg-white/20 blur-xl" />
            <RocketMark className="relative size-20 drop-shadow-[0_10px_14px_rgba(15,23,42,0.35)] short:size-14" />
          </span>
          <span className="rm-word text-3xl font-bold tracking-tight short:text-2xl">Resumo</span>
        </div>

        <div className="relative space-y-7 short:space-y-5">
          <div>
            <h2 className="max-w-md text-[2.1rem] leading-[1.15] font-semibold tracking-tight text-white xl:text-[2.4rem] short:text-[1.75rem]">
              {t("Your CV, tailored to every offer.")}
            </h2>
            <p className="mt-3 max-w-md text-[0.95rem] leading-relaxed text-blue-100 short:mt-2 short:text-sm tiny:hidden">
              {t("Paste a job offer: get a fit verdict, a one-page CV and a motivation letter, checked like an ATS and a senior recruiter would.")}
            </p>
          </div>
          <PreviewCard />
        </div>

        <div className="relative space-y-3">
          <ul className="flex flex-wrap gap-2 tiny:hidden">
            {POINTS.map((p) => (
              <li key={p.text} className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-medium text-white ring-1 ring-white/20">
                {p.icon} {t(p.text)}
              </li>
            ))}
          </ul>
          <p className="text-xs text-blue-100/80">{t("No AI, no API key · your data never leaves your computer.")}</p>
        </div>
      </aside>

      <main className="relative flex min-w-0 flex-1 flex-col lg:overflow-y-auto">
        <div className="absolute top-4 end-4 z-10 flex items-center gap-1 sm:top-5 sm:end-6">
          <LanguageSwitcher />
          <ThemeToggle />
        </div>
        <div className="flex flex-1 items-center justify-center px-5 py-12 sm:px-8 lg:py-8">
          <div className="w-full max-w-[400px]">
            <div className="mb-7 flex items-center gap-2.5 lg:hidden">
              <RocketMark takeOff={false} className="size-10" />
              <span className="text-lg font-bold tracking-tight text-fg">Resumo</span>
            </div>
            <h1 className="text-[1.65rem] font-semibold tracking-tight text-fg">{title}</h1>
            <p className="mt-1.5 text-sm text-muted">{subtitle}</p>
            {problem && (
              <Alert tone="warning" className="mt-5" title={t("Server problem")}
                action={
                  <Button size="xs" variant="secondary" icon={<RefreshCw className="size-3.5" />} loading={checking}
                    onClick={async () => { setChecking(true); await recheck(); setChecking(false); }}>
                    {t("Retry")}
                  </Button>
                }>
                {problem.split(COMMAND).map((part, i, all) => (
                  <span key={i}>
                    {part}
                    {i < all.length - 1 && (
                      <code className="rounded bg-black/10 px-1.5 py-0.5 font-mono text-[0.8rem] whitespace-nowrap dark:bg-white/10">{COMMAND}</code>
                    )}
                  </span>
                ))}
              </Alert>
            )}
            <div className="mt-6 short:mt-5">{children}</div>
            <p className="mt-6 text-center text-sm text-muted">{footer}</p>
          </div>
        </div>
        <p className="px-5 pb-5 text-center text-xs text-faint short:hidden">
          {t("Accounts stay on this computer: your CVs and applications are private to you.")}
        </p>
      </main>
    </div>
  );
}

function useNext() {
  const [params] = useSearchParams();
  const next = params.get("next") ?? "/";
  return next.startsWith("/") && !next.startsWith("//") ? next : "/"; // never redirect to another site
}

export function SignIn() {
  const { signIn } = useAuth();
  const next = useNext();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await signIn(email, password); // the /signin route then redirects to ?next=
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  return (
    <AuthLayout title={t("Welcome back")} subtitle={t("Sign in to continue to your applications.")}
      footer={<>{t("New to Resumo?")} <Link to={`/signup${next !== "/" ? `?next=${encodeURIComponent(next)}` : ""}`} className="font-semibold text-brand-ink hover:underline">{t("Create an account")}</Link></>}>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t("Email")} htmlFor="email">
          <Input id="email" type="email" dir="ltr" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required autoFocus className="h-10.5" placeholder="you@example.com" />
        </Field>
        <Field label={t("Password")} htmlFor="password">
          <PasswordInput id="password" value={password} onChange={setPassword} autoComplete="current-password" />
        </Field>
        {error && <Alert tone="danger">{error}</Alert>}
        <Button type="submit" variant="primary" size="lg" loading={busy} className="w-full">
          {t("Sign in")} <ArrowRight className="size-4 rtl:-scale-x-100" />
        </Button>
      </form>
    </AuthLayout>
  );
}

export function SignUp() {
  const { signUp } = useAuth();
  const next = useNext();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const valid = passwordOk(password);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!valid) return setError(t("Choose a stronger password (see the rules below the field)."));
    setBusy(true);
    try {
      await signUp(name, email, password); // the /signup route then redirects to ?next=
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  return (
    <AuthLayout title={t("Create your account")} subtitle={t("Your CVs, profile and applications stay private to your account.")}
      footer={<>{t("Already have an account?")} <Link to={`/signin${next !== "/" ? `?next=${encodeURIComponent(next)}` : ""}`} className="font-semibold text-brand-ink hover:underline">{t("Sign in")}</Link></>}>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t("Full name")} htmlFor="name">
          <Input id="name" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" required autoFocus className="h-10.5" placeholder={t("Jane Doe")} />
        </Field>
        <Field label={t("Email")} htmlFor="email">
          <Input id="email" type="email" dir="ltr" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required className="h-10.5" placeholder="you@example.com" />
        </Field>
        <Field label={t("Password")} htmlFor="password">
          <PasswordInput id="password" value={password} onChange={setPassword} autoComplete="new-password" />
          <PasswordRules password={password} />
        </Field>
        {error && <Alert tone="danger">{error}</Alert>}
        <Button type="submit" variant="primary" size="lg" loading={busy} className="w-full">
          {t("Create account")} <ArrowRight className="size-4 rtl:-scale-x-100" />
        </Button>
      </form>
    </AuthLayout>
  );
}
