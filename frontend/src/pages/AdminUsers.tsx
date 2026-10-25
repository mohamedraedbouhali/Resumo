import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { Ban, Briefcase, Check, Crown, Lock, Pencil, RefreshCw, Search, Settings2, ShieldCheck, Trash2, UserCheck, UserPlus, Users, UserX, Wallet, X } from "lucide-react";
import { api } from "../lib/api";
import type { AdminUser, BillingSettings, Payment, Plan } from "../lib/types";
import { cn, formatDate, timeAgo } from "../lib/format";
import { t } from "../i18n";
import { useToast } from "../components/Toast";
import { Avatar } from "../components/Avatar";
import { Dialog } from "../components/Dialog";
import { Field, Input, Segmented, Textarea } from "../components/forms";
import { Stat } from "../components/Score";
import { Alert, Badge, Button, Card, CardHeader, EmptyState, PageHeader, Skeleton } from "../components/ui";
import { METHOD_LABEL, planName } from "../components/PlansDialog";

type Filter = "all" | "active" | "suspended";

function StatusBadge({ u }: { u: AdminUser }) {
  if (u.disabled) return <Badge tone="danger" icon={<Ban className="size-3" />}>{t("Suspended")}</Badge>;
  if (u.sessions > 0) return <Badge tone="success">{t("Signed in")}</Badge>;
  return <Badge tone="neutral">{t("Active")}</Badge>;
}

function PlanBadge({ u }: { u: AdminUser }) {
  const b = u.billing;
  if (u.role === "admin" || !b) return <span className="text-faint">–</span>;
  if (b.active && b.plan) return <Badge tone="success" icon={<Crown className="size-3" />}>{t("Until {date}", { date: formatDate(b.plan.until) })}</Badge>;
  return <span className="text-xs text-muted">{t("{used}/{limit} free CVs", { used: Math.min(b.used, b.free_limit), limit: b.free_limit })}</span>;
}

/** Create an account, or change the name, email or password of one. */
function UserDialog({ target, onClose, onSaved }: {
  target: AdminUser | "new" | null; onClose: () => void; onSaved: (u: AdminUser, created: boolean) => void;
}) {
  const isNew = target === "new";
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!target) return;
    setName(target === "new" ? "" : target.name);
    setEmail(target === "new" ? "" : target.email);
    setPassword("");
    setError(null);
  }, [target]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!target) return;
    setBusy(true);
    setError(null);
    try {
      if (target === "new") {
        onSaved((await api.adminCreateUser({ name, email, password })).user, true);
      } else {
        const body: { name?: string; email?: string; password?: string } = {};
        if (name.trim() !== target.name) body.name = name;
        if (email.trim().toLowerCase() !== target.email) body.email = email;
        if (password) body.password = password;
        onSaved(Object.keys(body).length ? (await api.adminUpdateUser(target.id, body)).user : target, false);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={!!target} onClose={onClose} icon={isNew ? <UserPlus className="size-5" /> : <Pencil className="size-5" />}
      title={isNew ? t("Add a user") : t("Edit the account")}
      description={isNew ? t("The new account can sign in right away and build its own CVs.") : target ? target.email : ""}>
      <form id="user-form" onSubmit={submit} className="space-y-4">
        {error && <Alert tone="danger">{error}</Alert>}
        <Field label={t("Name")} htmlFor="u-name">
          <Input id="u-name" value={name} onChange={(e) => setName(e.target.value)} required minLength={2} maxLength={80} autoComplete="off" />
        </Field>
        <Field label={t("Email")} htmlFor="u-email">
          <Input id="u-email" type="email" dir="ltr" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="off" />
        </Field>
        <Field label={isNew ? t("Password") : t("New password")} htmlFor="u-pass"
          hint={isNew
            ? t("At least 4 characters. Give it to the user: they can change it in My account.")
            : t("Leave empty to keep the current password. A new password signs the user out everywhere.")}>
          <Input id="u-pass" value={password} onChange={(e) => setPassword(e.target.value)} required={isNew} minLength={4}
            autoComplete="new-password" spellCheck={false} placeholder={isNew ? "" : t("Unchanged")} />
        </Field>
      </form>
      <div className="mt-5 -mx-6 flex flex-wrap items-center justify-end gap-2 rounded-b-2xl border-t border-line bg-subtle/60 px-6 py-4">
        <Button variant="ghost" onClick={onClose}>{t("Cancel")}</Button>
        <Button variant="primary" type="submit" form="user-form" loading={busy}
          icon={isNew ? <UserPlus className="size-4" /> : undefined}>{isNew ? t("Add user") : t("Save")}</Button>
      </div>
    </Dialog>
  );
}

/** Give a plan without a request (paid in cash...), extend it, or remove it. */
function PlanGiftDialog({ target, onClose, onSaved }: { target: AdminUser | null; onClose: () => void; onSaved: (u: AdminUser) => void }) {
  const toast = useToast();
  const [busy, setBusy] = useState<string | null>(null);
  const give = async (plan: Plan["id"] | null) => {
    if (!target) return;
    setBusy(plan ?? "none");
    try {
      const r = await api.adminGivePlan(target.id, plan);
      onSaved(r.user);
      toast({ kind: "success", title: plan ? t("Plan given") : t("Plan removed"), description: target.email });
      onClose();
    } catch (e) {
      toast({ kind: "error", title: t("Could not change the plan"), description: (e as Error).message });
    } finally {
      setBusy(null);
    }
  };
  const b = target?.billing;
  return (
    <Dialog open={!!target} onClose={onClose} size="sm" icon={<Crown className="size-5" />} title={t("Plan of {name}", { name: target?.name ?? "" })}
      description={b?.active && b.plan ? t("Active until {date}. A new plan is added after it.", { date: formatDate(b.plan.until) }) : t("No active plan.")}
      footer={<Button variant="ghost" onClick={onClose}>{t("Close")}</Button>}>
      <div className="space-y-2">
        <Button variant="secondary" className="w-full" loading={busy === "monthly"} onClick={() => give("monthly")}>{t("Give a month")}</Button>
        <Button variant="secondary" className="w-full" loading={busy === "yearly"} onClick={() => give("yearly")}>{t("Give a year")}</Button>
        {b?.plan && <Button variant="ghost" className="w-full text-rose-600 dark:text-rose-400" loading={busy === "none"} onClick={() => give(null)}>{t("Remove the plan")}</Button>}
      </div>
    </Dialog>
  );
}

/** Free CVs, prices, currency and where to pay: what the users see in the plans window. */
function PlanSettingsCard({ onSaved }: { onSaved: () => void }) {
  const toast = useToast();
  const [saved, setSaved] = useState<BillingSettings | null>(null);
  const [form, setForm] = useState<BillingSettings | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api.adminBillingSettings().then((b) => { setSaved(b); setForm(b); }).catch((e) => setError((e as Error).message));
  }, []);
  if (!form || !saved) return error ? <Alert tone="danger" className="mb-6">{error}</Alert> : null;
  const up = <K extends keyof BillingSettings>(k: K, v: BillingSettings[K]) => setForm({ ...form, [k]: v });
  const num = (v: string) => (v.trim() === "" ? 0 : Math.max(0, Math.floor(Number(v)) || 0));
  const changed = JSON.stringify(form) !== JSON.stringify(saved);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const b = await api.adminSaveBillingSettings(form);
      setSaved(b);
      setForm(b);
      toast({ kind: "success", title: t("Plans saved"), description: t("Users see the new prices and payment details at once.") });
      onSaved();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="mb-6">
      <CardHeader title={t("Plans and payment details")} description={t("What users see in the plans window: free CVs, prices and where to pay you.")}
        icon={<Settings2 className="size-4" />} />
      <form onSubmit={save} className="space-y-4 px-5 pt-4 pb-5 sm:px-6">
        <div className="grid gap-4 sm:grid-cols-4">
          <Field label={t("Free CVs per account")} htmlFor="set-free">
            <Input id="set-free" type="number" min={0} max={100} value={form.free_cvs} onChange={(e) => up("free_cvs", num(e.target.value))} />
          </Field>
          <Field label={t("Monthly price")} htmlFor="set-month">
            <Input id="set-month" type="number" min={0} value={form.price_monthly} onChange={(e) => up("price_monthly", num(e.target.value))} />
          </Field>
          <Field label={t("Yearly price")} htmlFor="set-year">
            <Input id="set-year" type="number" min={0} value={form.price_yearly} onChange={(e) => up("price_yearly", num(e.target.value))} />
          </Field>
          <Field label={t("Currency")} htmlFor="set-cur">
            <Input id="set-cur" value={form.currency} maxLength={8} onChange={(e) => up("currency", e.target.value)} />
          </Field>
        </div>
        <Field label={t("Where to pay")} htmlFor="set-details" hint={t("Your D17 number, your bank account (RIB) or where to bring cash. Shown to users in the plans window.")}>
          <Textarea id="set-details" rows={3} maxLength={600} value={form.payment_details} onChange={(e) => up("payment_details", e.target.value)}
            placeholder={t("D17: 00 000 000 · RIB: 00 000 0000000000000 00")} />
        </Field>
        {!form.payment_details.trim() && <Alert tone="warning">{t("No payment details yet: users do not know where to pay.")}</Alert>}
        {error && <Alert tone="danger">{error}</Alert>}
        <div className="flex justify-end gap-2">
          {changed && <Button variant="ghost" size="sm" onClick={() => setForm(saved)}>{t("Cancel")}</Button>}
          <Button type="submit" variant="primary" size="sm" loading={busy} disabled={!changed}>{t("Save")}</Button>
        </div>
      </form>
    </Card>
  );
}

function PaymentsCard({ onChanged }: { onChanged: () => void }) {
  const toast = useToast();
  const [state, setState] = useState<Payment["status"]>("pending");
  const [items, setItems] = useState<Payment[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const load = useCallback(() => {
    api.adminPayments(state).then((r) => setItems(r.payments)).catch(() => setItems([]));
  }, [state]);
  useEffect(() => { setItems(null); load(); }, [load]);

  const decide = async (p: Payment, action: "approve" | "reject") => {
    setBusy(p.id + action);
    try {
      await api.adminDecidePayment(p.id, action);
      toast({ kind: "success", title: action === "approve" ? t("Payment approved: plan started") : t("Payment rejected"), description: p.email });
      load();
      onChanged();
    } catch (e) {
      toast({ kind: "error", title: t("Could not handle the payment"), description: (e as Error).message });
    } finally {
      setBusy(null);
    }
  };

  return (
    <Card className="mb-6">
      <CardHeader title={t("Payments")} description={t("Users who say they paid. Check the money arrived, then approve: the plan starts at once.")} icon={<Wallet className="size-4" />}
        actions={<Segmented value={state} onChange={setState} options={[{ value: "pending", label: t("Waiting") }, { value: "approved", label: t("Approved") }, { value: "rejected", label: t("Rejected") }]} />} />
      <div className="mt-3 pb-2">
        {items === null ? (
          <div className="space-y-3 p-5">{[0, 1].map((i) => <Skeleton key={i} className="h-12" />)}</div>
        ) : items.length === 0 ? (
          <p className="px-5 py-6 text-sm text-faint sm:px-6">{state === "pending" ? t("No payment waiting.") : t("Nothing here.")}</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line text-start text-xs font-medium tracking-wide text-faint uppercase">
                  <th className="px-5 py-3">{t("User")}</th><th className="px-3 py-3">{t("Plan")}</th><th className="px-3 py-3">{t("Amount")}</th>
                  <th className="px-3 py-3">{t("Payment method")}</th><th className="px-3 py-3">{t("Payment reference")}</th><th className="px-3 py-3">{t("Sent")}</th>
                  <th className="px-5 py-3 text-end">{state === "pending" ? t("Actions") : t("Status")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {items.map((p) => (
                  <tr key={p.id}>
                    <td className="px-5 py-3"><p className="font-medium text-fg">{p.name}</p><p className="text-xs text-muted">{p.email}</p></td>
                    <td className="px-3 py-3">{planName(p.plan)}</td>
                    <td className="px-3 py-3 font-semibold tabular-nums">{p.amount} {p.currency}</td>
                    <td className="px-3 py-3">{t(METHOD_LABEL[p.method])}</td>
                    <td className="px-3 py-3 font-mono text-xs">{p.reference}</td>
                    <td className="px-3 py-3 whitespace-nowrap text-muted">{timeAgo(p.created_at)}</td>
                    <td className="px-5 py-3">
                      {p.status === "pending" ? (
                        <div className="flex justify-end gap-1.5">
                          <Button size="xs" variant="primary" icon={<Check className="size-3.5" />} loading={busy === p.id + "approve"} onClick={() => decide(p, "approve")}>{t("Approve")}</Button>
                          <Button size="xs" variant="ghost" icon={<X className="size-3.5" />} loading={busy === p.id + "reject"} onClick={() => decide(p, "reject")}>{t("Reject")}</Button>
                        </div>
                      ) : (
                        <div className="text-end"><Badge tone={p.status === "approved" ? "success" : "danger"}>{t(p.status === "approved" ? "Approved" : "Rejected")}</Badge></div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Card>
  );
}

export default function AdminUsersPage() {
  const toast = useToast();
  const [users, setUsers] = useState<AdminUser[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [editing, setEditing] = useState<AdminUser | "new" | null>(null);
  const [planFor, setPlanFor] = useState<AdminUser | null>(null);
  const [toDelete, setToDelete] = useState<AdminUser | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setUsers((await api.adminUsers()).users);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const replace = (u: AdminUser) => setUsers((xs) => (xs ?? []).map((x) => (x.id === u.id ? u : x)));
  const members = (users ?? []).filter((u) => u.role !== "admin");

  const shown = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return (users ?? []).filter((u) =>
      (filter === "all" || (filter === "suspended" ? u.disabled : !u.disabled)) &&
      (!needle || `${u.name} ${u.email}`.toLowerCase().includes(needle)));
  }, [users, q, filter]);

  const toggle = async (u: AdminUser) => {
    setBusyId(u.id);
    try {
      replace((await api.adminUpdateUser(u.id, { disabled: !u.disabled })).user);
      toast(u.disabled
        ? { kind: "success", title: t("Account reactivated"), description: t("{name} can sign in again.", { name: u.name }) }
        : { kind: "success", title: t("Account suspended"), description: t("{name} is signed out and cannot sign in.", { name: u.name }) });
    } catch (e) {
      toast({ kind: "error", title: t("Could not change the account"), description: (e as Error).message });
    } finally {
      setBusyId(null);
    }
  };

  const remove = async () => {
    if (!toDelete) return;
    setDeleting(true);
    try {
      const r = await api.adminDeleteUser(toDelete.id);
      setUsers((xs) => (xs ?? []).filter((x) => x.id !== toDelete.id));
      toast({ kind: "success", title: t("Account deleted"),
        description: t("{email}: {apps} application(s) and {files} file(s) deleted.", { email: r.email, apps: r.applications, files: r.files }) });
      setToDelete(null);
    } catch (e) {
      toast({ kind: "error", title: t("Could not delete"), description: (e as Error).message });
    } finally {
      setDeleting(false);
    }
  };

  const iconBtn = "rounded-lg p-2 text-faint transition-colors hover:bg-surface hover:text-fg disabled:pointer-events-none disabled:opacity-40";
  const paying = members.filter((u) => u.billing?.active).length;

  return (
    <div>
      <PageHeader title={t("Users and payments")} description={t("Every account on this installation. Edit, suspend or delete them, and confirm their payments.")}
        actions={<>
          <Button variant="secondary" icon={<RefreshCw className={cn("size-4", loading && "animate-spin")} />} onClick={load} disabled={loading}>{t("Refresh")}</Button>
          <Button variant="primary" icon={<UserPlus className="size-4" />} onClick={() => setEditing("new")}>{t("Add user")}</Button>
        </>} />

      {error && <Alert tone="danger" className="mb-6">{error}</Alert>}

      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label={t("Users")} value={users ? members.length : "–"} sub={t("accounts, without the administrator")} icon={<Users className="size-4" />} />
        <Stat label={t("With a plan")} value={users ? paying : "–"} sub={t("active plans")} tone="success" icon={<Crown className="size-4" />} />
        <Stat label={t("Suspended")} value={users ? members.filter((u) => u.disabled).length : "–"} sub={t("cannot sign in")} tone={members.some((u) => u.disabled) ? "danger" : "neutral"} icon={<UserX className="size-4" />} />
        <Stat label={t("Applications")} value={users ? members.reduce((n, u) => n + u.applications, 0) : "–"} sub={t("analysed offers, all users")} icon={<Briefcase className="size-4" />} />
      </div>

      <PaymentsCard onChanged={load} />
      <PlanSettingsCard onSaved={load} />

      <Card>
        <div className="flex flex-col gap-3 border-b border-line p-4 sm:flex-row sm:items-center sm:justify-between sm:px-5">
          <div className="relative w-full sm:max-w-xs">
            <Search className="pointer-events-none absolute top-1/2 start-3 size-4 -translate-y-1/2 text-faint" />
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("Search name or email")} className="ps-9" />
          </div>
          <Segmented value={filter} onChange={setFilter} className="overflow-x-auto"
            options={[
              { value: "all", label: `${t("All")} ${users ? users.length : ""}` },
              { value: "active", label: `${t("Active")} ${users ? users.filter((u) => !u.disabled).length : ""}` },
              { value: "suspended", label: `${t("Suspended")} ${users ? users.filter((u) => u.disabled).length : ""}` },
            ]} />
        </div>

        {users === null ? (
          <div className="space-y-3 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-14" />)}</div>
        ) : shown.length === 0 ? (
          <EmptyState icon={<Search className="size-5" />} title={t("No account matches")} description={t("Try another search or filter.")} />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-line text-start text-xs font-medium tracking-wide text-faint uppercase">
                  <th className="px-5 py-3">{t("User")}</th>
                  <th className="px-3 py-3">{t("Status")}</th>
                  <th className="px-3 py-3">{t("Plan")}</th>
                  <th className="px-3 py-3">{t("CV profile")}</th>
                  <th className="px-3 py-3">{t("Applications")}</th>
                  <th className="px-3 py-3">{t("Last sign-in")}</th>
                  <th className="px-3 py-3">{t("Created")}</th>
                  <th className="px-5 py-3 text-end">{t("Actions")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {shown.map((u) => {
                  const isAdmin = u.role === "admin";
                  return (
                    <tr key={u.id} className={cn("transition-colors hover:bg-subtle/60", u.disabled && "opacity-70")}>
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-3">
                          <Avatar user={u} className="size-9" />
                          <div className="min-w-0">
                            <div className="flex items-center gap-2">
                              <p className="max-w-[14rem] truncate font-semibold text-fg">{u.name}</p>
                              {isAdmin && <Badge tone="brand" icon={<ShieldCheck className="size-3" />}>{t("Admin")}</Badge>}
                              {u.is_self && <Badge tone="neutral">{t("You")}</Badge>}
                            </div>
                            <p className="max-w-[16rem] truncate text-muted">{u.email}</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-3 py-3.5"><StatusBadge u={u} /></td>
                      <td className="px-3 py-3.5 whitespace-nowrap"><PlanBadge u={u} /></td>
                      <td className="px-3 py-3.5">
                        {isAdmin ? <span className="text-faint">–</span> : u.has_profile ? <Badge tone="success">{t("Ready")}</Badge> : <span className="text-faint">{t("Not yet")}</span>}
                      </td>
                      <td className="px-3 py-3.5 tabular-nums text-fg">{isAdmin ? <span className="text-faint">–</span> : u.applications}</td>
                      <td className="px-3 py-3.5 whitespace-nowrap text-muted" title={u.last_login ?? ""}>{u.last_login ? timeAgo(u.last_login) : t("Never")}</td>
                      <td className="px-3 py-3.5 whitespace-nowrap text-muted">{formatDate(u.created_at)}</td>
                      <td className="px-5 py-3.5">
                        <div className="flex justify-end gap-1">
                          <button onClick={() => setEditing(u)} className={iconBtn} title={t("Edit name, email or password")} aria-label={t("Edit {name}", { name: u.name })}>
                            <Pencil className="size-4" />
                          </button>
                          {isAdmin ? (
                            <span className="inline-flex w-[6.5rem] items-center justify-center gap-1 text-xs font-medium text-faint"
                              title={t("The administrator account cannot be suspended or deleted.")}>
                              <Lock className="size-3.5" /> {t("Protected")}
                            </span>
                          ) : (
                            <>
                              <button onClick={() => setPlanFor(u)} className={cn(iconBtn, "hover:text-brand")} title={t("Give or remove a plan")} aria-label={t("Plan of {name}", { name: u.name })}>
                                <Crown className="size-4" />
                              </button>
                              <button onClick={() => toggle(u)} disabled={busyId === u.id}
                                className={cn(iconBtn, u.disabled ? "hover:text-emerald-600" : "hover:text-amber-600")}
                                title={u.disabled ? t("Reactivate") : t("Suspend (signs out, blocks sign-in)")}
                                aria-label={t(u.disabled ? "Reactivate {name}" : "Suspend {name}", { name: u.name })}>
                                {u.disabled ? <UserCheck className="size-4" /> : <Ban className="size-4" />}
                              </button>
                              <button onClick={() => setToDelete(u)}
                                className={cn(iconBtn, "hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-500/10")}
                                title={t("Delete the account and all its data")} aria-label={t("Delete {name}", { name: u.name })}>
                                <Trash2 className="size-4" />
                              </button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <UserDialog target={editing} onClose={() => setEditing(null)}
        onSaved={(u, created) => {
          setUsers((xs) => (created ? [...(xs ?? []), u] : (xs ?? []).map((x) => (x.id === u.id ? u : x))));
          toast({ kind: "success", title: created ? t("User added") : t("Account saved"), description: u.email });
          setEditing(null);
        }} />

      <PlanGiftDialog target={planFor} onClose={() => setPlanFor(null)} onSaved={replace} />

      <Dialog open={!!toDelete} onClose={() => setToDelete(null)} size="sm" icon={<Trash2 className="size-5" />}
        title={t("Delete {name}?", { name: toDelete?.name ?? "" })}
        description={toDelete
          ? t("{email}: the account, its CV profile, {apps} application(s) and every CV and letter are deleted for good.", { email: toDelete.email, apps: toDelete.applications })
          : ""}
        footer={<>
          <Button variant="ghost" onClick={() => setToDelete(null)}>{t("Cancel")}</Button>
          <Button variant="danger" icon={<Trash2 className="size-4" />} loading={deleting} onClick={remove} data-autofocus>{t("Delete")}</Button>
        </>} />
    </div>
  );
}
