import { useEffect, useState } from "react";
import { BadgeCheck, CalendarDays, Clock, Crown, Sparkles, X } from "lucide-react";
import { useApp } from "../context/AppContext";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import type { Billing, Payment, Plan } from "../lib/types";
import { cn, formatDate } from "../lib/format";
import { t } from "../i18n";
import { Dialog } from "./Dialog";
import { Field, Input, Select } from "./forms";
import { Alert, Badge, Button } from "./ui";
import { useToast } from "./Toast";

export const METHOD_LABEL: Record<Payment["method"], string> = {
  d17: "D17 (La Poste)", bank: "Bank transfer", cash: "Cash", other: "Other",
};

/** "15 DT / month" in the language on screen. */
export function planPrice(p: Plan, currency: string): string {
  return t(p.id === "monthly" ? "{price} {cur} / month" : "{price} {cur} / year", { price: p.price, cur: currency });
}

export function planName(id: Plan["id"]): string {
  return id === "monthly" ? t("Monthly plan") : t("Yearly plan");
}

/** The plans window: free CVs left, the two plans, how to pay, and the payment reference to send. */
export function PlansDialog() {
  const { plansOpen, closePlans } = useApp();
  const { user, updateUser } = useAuth();
  const toast = useToast();
  const [billing, setBilling] = useState<Billing | null>(null);
  const [plan, setPlan] = useState<Plan["id"]>("yearly");
  const [method, setMethod] = useState<Payment["method"]>("d17");
  const [reference, setReference] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!plansOpen) return;
    setError(null);
    setReference("");
    api.billing().then((b) => {
      setBilling(b);
      if (user) updateUser({ ...user, billing: { used: b.used, free_limit: b.free_limit, free_left: b.free_left, active: b.active, admin: b.admin, plan: b.plan } });
    }).catch((e) => setError((e as Error).message));
  }, [plansOpen]); // eslint-disable-line react-hooks/exhaustive-deps

  const send = async () => {
    setError(null);
    if (reference.trim().length < 3) return setError(t("Enter the payment reference (transaction number, receipt or the name used)."));
    setBusy(true);
    try {
      setBilling(await api.requestPayment(plan, method, reference.trim()));
      toast({ kind: "success", title: t("Payment sent for confirmation"), description: t("Your plan starts as soon as the administrator confirms it.") });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const cancel = async () => {
    setBusy(true);
    try {
      setBilling(await api.cancelPayment());
    } finally {
      setBusy(false);
    }
  };

  const b = billing;
  const monthly = b?.plans.find((p) => p.id === "monthly");
  const yearly = b?.plans.find((p) => p.id === "yearly");
  const saving = monthly && yearly ? monthly.price * 12 - yearly.price : 0;

  return (
    <Dialog open={plansOpen} onClose={closePlans} size="lg" icon={<Crown className="size-5" />} title={t("Choose a plan")}
      description={!b ? t("Loading…") : b.active
        ? t("Your plan is active until {date}. You can extend it now.", { date: formatDate(b.plan?.until) })
        : b.free_left > 0
          ? t("{left} of your {n} free CVs left. A plan gives unlimited CVs and letters.", { left: b.free_left, n: b.free_limit })
          : t("You have used your {n} free CVs. Choose a plan to keep creating tailored CVs and letters.", { n: b.free_limit })}
      footer={<Button variant="secondary" size="sm" onClick={closePlans}>{t("Close")}</Button>}>
      {!b ? (
        error ? <Alert tone="danger">{error}</Alert> : <div className="h-40" />
      ) : (
        <div className="space-y-5">
          {b.pending && (
            <Alert tone="info" title={t("Waiting for confirmation")}
              action={<Button size="sm" variant="ghost" icon={<X className="size-4" />} onClick={cancel} loading={busy}>{t("Cancel")}</Button>}>
              {planName(b.pending.plan)} · {b.pending.amount} {b.pending.currency} · {t(METHOD_LABEL[b.pending.method])} · {t("reference")} {b.pending.reference}
              <br />
              {t("Sent {date}. Your plan starts as soon as the administrator confirms the payment.", { date: formatDate(b.pending.created_at) })}
            </Alert>
          )}

          <div className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label={t("Plans")}>
            {b.plans.map((p) => (
              <button key={p.id} type="button" role="radio" aria-checked={plan === p.id} onClick={() => setPlan(p.id)}
                className={cn("relative rounded-2xl border p-4 text-start transition-colors",
                  plan === p.id ? "border-brand bg-brand-soft/60 ring-2 ring-brand/30" : "border-line hover:border-line-strong")}>
                {p.id === "yearly" && saving > 0 && (
                  <Badge tone="success" className="absolute end-3 top-3">{t("Save {n} {cur}", { n: saving, cur: b.currency })}</Badge>
                )}
                <div className="flex items-center gap-2 text-sm font-semibold text-fg">
                  {p.id === "monthly" ? <CalendarDays className="size-4 text-brand" /> : <Sparkles className="size-4 text-brand" />}
                  {planName(p.id)}
                </div>
                <p className="mt-2 text-2xl font-semibold tracking-tight text-fg">{planPrice(p, b.currency)}</p>
                <p className="mt-1 text-xs text-muted">{t("{days} days of unlimited CVs and letters", { days: p.days })}</p>
              </button>
            ))}
          </div>

          <div className="rounded-2xl border border-line bg-subtle/50 p-4">
            <p className="flex items-center gap-2 text-sm font-semibold text-fg"><BadgeCheck className="size-4 text-brand" /> {t("How to pay")}</p>
            <ol className="mt-2 list-decimal space-y-1 ps-5 text-sm text-muted">
              <li>{t("Pay {amount} {cur} to the administrator of this site.", { amount: b.plans.find((p) => p.id === plan)?.price ?? "", cur: b.currency })}
                {b.payment_details ? <span className="mt-1 block text-xs font-medium whitespace-pre-line break-words text-fg">{b.payment_details}</span> : null}</li>
              <li>{t("Enter how you paid and the payment reference below, then send.")}</li>
              <li>{t("Your plan starts as soon as the administrator confirms the payment.")}</li>
            </ol>
          </div>

          <div className="grid gap-4 sm:grid-cols-[12rem_1fr]">
            <Field label={t("Payment method")} htmlFor="pay-method">
              <Select id="pay-method" value={method} onChange={(e) => setMethod(e.target.value as Payment["method"])}>
                {b.methods.map((m) => <option key={m} value={m}>{t(METHOD_LABEL[m])}</option>)}
              </Select>
            </Field>
            <Field label={t("Payment reference")} htmlFor="pay-ref" hint={t("Transaction number, receipt number, or the name used for the transfer.")}>
              <Input id="pay-ref" value={reference} onChange={(e) => setReference(e.target.value)} maxLength={120} />
            </Field>
          </div>
          {error && <Alert tone="danger">{error}</Alert>}
          <div className="flex items-center justify-between gap-3">
            <p className="flex items-center gap-1.5 text-xs text-faint"><Clock className="size-3.5" /> {t("Confirmed by the administrator, usually within a day.")}</p>
            <Button variant="primary" onClick={send} loading={busy} disabled={reference.trim().length < 3}>
              {b.pending ? t("Replace my request") : t("I have paid: send")}
            </Button>
          </div>
        </div>
      )}
    </Dialog>
  );
}
