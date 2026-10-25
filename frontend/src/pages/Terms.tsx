import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { FileText, LogOut, ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import type { Billing } from "../lib/types";
import { t } from "../i18n";
import { Alert, Button } from "../components/ui";
import { LanguageSwitcher } from "../components/LanguageSwitcher";
import { ThemeToggle } from "../components/ThemeToggle";

/** The terms, in the language on screen. Prices and the number of free CVs come from the server. */
export function termsSections(b?: Pick<Billing, "free_limit" | "plans" | "currency"> | null) {
  const monthly = b?.plans.find((p) => p.id === "monthly")?.price ?? 15;
  const yearly = b?.plans.find((p) => p.id === "yearly")?.price ?? 140;
  const vars = { free: b?.free_limit ?? 3, monthly, yearly, cur: b?.currency ?? "DT" };
  return [
    { title: t("What Resumo does"), text: t("Resumo reads the CVs you upload, compares them with the job offers you paste, and writes tailored CVs and motivation letters from your own information. The verdicts and scores are estimates to help you decide: they do not guarantee an interview or a job.") },
    { title: t("Your information"), text: t("You are responsible for the information in your profile and for the documents you send. Resumo never adds experience, skills or numbers that are not in your profile: check every document before sending it.") },
    { title: t("Your data"), text: t("Your CVs, profile and applications are stored in this service's database and are only used to make your documents. They are not sold or shared. You can delete your account and all your data at any time from My account.") },
    { title: t("Free CVs and plans"), text: t("Your first {free} CVs are free. After that, choose a plan: {monthly} {cur} for one month or {yearly} {cur} for one year, with unlimited CVs and letters during the plan. The plan starts when the administrator confirms your payment. A plan that has started is not refunded.", vars) },
    { title: t("Your account"), text: t("Keep your password secret and use one account per person. Accounts used for fake information, impersonation or abuse can be suspended.") },
    { title: t("Changes"), text: t("These terms can change. If they do, you will be asked to accept the new version before continuing.") },
  ];
}

/** Shown once, before the dashboard of a user who has not accepted the current terms. */
export function TermsGate() {
  const { user, updateUser, signOut } = useAuth();
  const navigate = useNavigate();
  const [billing, setBilling] = useState<Billing | null>(null);
  const [checked, setChecked] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { api.billing().then(setBilling).catch(() => null); }, []);

  const accept = async () => {
    setError(null);
    setBusy(true);
    try {
      const r = await api.acceptTerms();
      updateUser(r.user);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };
  const decline = async () => {
    await signOut();
    navigate("/signin", { replace: true });
  };

  return (
    <div className="min-h-dvh bg-canvas px-4 py-8 sm:py-12">
      <div className="mx-auto w-full max-w-2xl">
        <div className="mb-6 flex items-center justify-between">
          <img src="/logo-mark.png" alt="" className="size-10" />
          <div className="flex items-center gap-1">
            <LanguageSwitcher />
            <ThemeToggle />
          </div>
        </div>
        <div className="rounded-2xl border border-line bg-surface shadow-xs">
          <div className="flex items-start gap-3 border-b border-line px-6 py-5">
            <div className="grid size-10 shrink-0 place-items-center rounded-xl bg-brand-soft text-brand-ink"><FileText className="size-5" /></div>
            <div>
              <h1 className="text-xl font-semibold tracking-tight text-fg">{t("Terms of use")}</h1>
              <p className="mt-1 text-sm text-muted">
                {t("Welcome, {name}. Before you start, read and accept these terms. They explain what Resumo does with your information and how the plans work.", { name: user?.name ?? "" })}
              </p>
            </div>
          </div>
          <ol className="max-h-[52dvh] space-y-4 overflow-y-auto px-6 py-5">
            {termsSections(billing).map((s, i) => (
              <li key={s.title} className="flex gap-3">
                <span className="mt-0.5 grid size-6 shrink-0 place-items-center rounded-full bg-brand-soft text-xs font-semibold text-brand-ink">{i + 1}</span>
                <div>
                  <h2 className="text-sm font-semibold text-fg">{s.title}</h2>
                  <p className="mt-1 text-sm leading-relaxed text-muted">{s.text}</p>
                </div>
              </li>
            ))}
          </ol>
          <div className="space-y-4 border-t border-line px-6 py-5">
            <label className="flex cursor-pointer items-start gap-3 text-sm text-fg">
              <input type="checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} className="mt-0.5 size-4 accent-[var(--color-brand)]" data-testid="accept-terms" />
              <span>{t("I have read and I accept the terms of use.")}</span>
            </label>
            {error && <Alert tone="danger">{error}</Alert>}
            <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-between">
              <Button variant="ghost" icon={<LogOut className="size-4" />} onClick={decline}>{t("Decline and sign out")}</Button>
              <Button variant="primary" icon={<ShieldCheck className="size-4" />} disabled={!checked} loading={busy} onClick={accept}>
                {t("Accept and continue")}
              </Button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
