import { useEffect, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Camera, Crown, Globe, KeyRound, LockKeyhole, Mail, ShieldCheck, Trash2, TriangleAlert, UserRound } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useApp } from "../context/AppContext";
import { api } from "../lib/api";
import { cn, formatDate } from "../lib/format";
import { LANGS, t, useI18n, type Lang } from "../i18n";
import { Avatar } from "../components/Avatar";
import { Alert, Badge, Button, Card, CardHeader, PageHeader } from "../components/ui";
import { Field, Input, PasswordInput, PasswordRules, passwordOk } from "../components/forms";
import { useToast } from "../components/Toast";
import { planName } from "../components/PlansDialog";

const PICTURE_TYPES = "image/png,image/jpeg,image/webp,image/gif";
const PICTURE_MAX = 5 * 1024 * 1024;

function PictureCard() {
  const { user, updateUser } = useAuth();
  const toast = useToast();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState<"upload" | "remove" | null>(null);
  const [error, setError] = useState<string | null>(null);
  if (!user) return null;

  const upload = async (file: File | undefined) => {
    if (!file) return;
    setError(null);
    if (file.size > PICTURE_MAX) return setError(t("The picture is larger than 5 MB."));
    setBusy("upload");
    try {
      const r = await api.uploadAvatar(file);
      updateUser(r.user);
      toast({ kind: "success", title: t("Profile picture updated") });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
      if (input.current) input.current.value = "";
    }
  };

  const remove = async () => {
    setError(null);
    setBusy("remove");
    try {
      const r = await api.deleteAvatar();
      updateUser(r.user);
      toast({ kind: "info", title: t("Profile picture removed") });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  return (
    <Card>
      <CardHeader title={t("Profile picture")} description={t("Shown in the top bar. JPG, PNG, WebP or GIF, up to 5 MB.")} icon={<Camera className="size-4" />} />
      <div className="flex flex-col gap-5 px-5 pt-5 pb-6 sm:flex-row sm:items-center sm:px-6">
        <button type="button" onClick={() => input.current?.click()} className="group relative shrink-0 self-start rounded-full outline-none focus-visible:ring-4 focus-visible:ring-brand/30"
          aria-label={t("Choose a new picture")}>
          <Avatar user={user} className="size-24 text-2xl" />
          <span className="absolute inset-0 grid place-items-center rounded-full bg-black/45 text-white opacity-0 transition-opacity group-hover:opacity-100">
            <Camera className="size-6" />
          </span>
        </button>
        <div className="space-y-3">
          <div className="flex flex-wrap gap-2">
            <Button variant="primary" size="sm" icon={<Camera className="size-4" />} loading={busy === "upload"} onClick={() => input.current?.click()}>
              {user.avatar_url ? t("Change picture") : t("Upload a picture")}
            </Button>
            {user.avatar_url && (
              <Button variant="ghost" size="sm" icon={<Trash2 className="size-4" />} loading={busy === "remove"} onClick={remove}>{t("Remove")}</Button>
            )}
          </div>
          <p className="text-xs text-faint">{t("It is cropped to a square and resized to 256 px. Without a picture, your initials are shown.")}</p>
          {error && <Alert tone="danger">{error}</Alert>}
        </div>
        <input ref={input} type="file" accept={PICTURE_TYPES} className="hidden" data-testid="avatar-input"
          onChange={(e) => upload(e.target.files?.[0])} />
      </div>
    </Card>
  );
}

function DetailsCard() {
  const { user, updateUser } = useAuth();
  const { refreshStatus } = useApp();
  const toast = useToast();
  const [name, setName] = useState(user?.name ?? "");
  const [phone, setPhone] = useState(user?.phone ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { setName(user?.name ?? ""); setPhone(user?.phone ?? ""); }, [user?.name, user?.phone]);
  if (!user) return null;
  const changed = name.trim().replace(/\s+/g, " ") !== user.name || phone.trim() !== (user.phone ?? "");

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const r = await api.updateAccount({ name, phone });
      updateUser(r.user);
      await refreshStatus();
      toast({ kind: "success", title: t("Saved") });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <CardHeader title={t("Personal details")} description={t("The name of your account. The name on your CVs comes from your CV profile.")} icon={<UserRound className="size-4" />} />
      <form onSubmit={save} className="space-y-4 px-5 pt-5 pb-6 sm:px-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("Name")} htmlFor="account-name">
            <Input id="account-name" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" required maxLength={80} />
          </Field>
          <Field label={t("Phone (optional)")} htmlFor="account-phone">
            <Input id="account-phone" type="tel" dir="ltr" value={phone} onChange={(e) => setPhone(e.target.value)} autoComplete="tel" maxLength={20} placeholder="+216 …" />
          </Field>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-sm text-muted">
          <Badge tone={user.role === "admin" ? "brand" : "neutral"} icon={<ShieldCheck className="size-3" />}>
            {user.role === "admin" ? t("Administrator") : t("User")}
          </Badge>
          {user.created_at && <span>{t("Member since {date}", { date: formatDate(user.created_at) })}</span>}
        </div>
        {error && <Alert tone="danger">{error}</Alert>}
        <div className="flex justify-end">
          <Button type="submit" variant="primary" size="sm" loading={busy} disabled={!changed || name.trim().length < 2}>{t("Save")}</Button>
        </div>
      </form>
    </Card>
  );
}

function EmailCard() {
  const { user, updateUser } = useAuth();
  const toast = useToast();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!user) return null;

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const r = await api.changeEmail(email, password);
      updateUser(r.user);
      setEmail("");
      setPassword("");
      toast({ kind: "success", title: t("Email changed"), description: t("Sign in with {email} from now on.", { email: r.user.email }) });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <CardHeader title={t("Email")} description={t("The email you sign in with: {email}", { email: user.email })} icon={<Mail className="size-4" />} />
      <form onSubmit={save} className="space-y-4 px-5 pt-5 pb-6 sm:px-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("New email")} htmlFor="new-email">
            <Input id="new-email" type="email" dir="ltr" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required />
          </Field>
          <Field label={t("Your password")} htmlFor="email-password">
            <PasswordInput id="email-password" value={password} onChange={setPassword} autoComplete="current-password" className="h-9.5" />
          </Field>
        </div>
        {error && <Alert tone="danger">{error}</Alert>}
        <div className="flex justify-end">
          <Button type="submit" variant="primary" size="sm" loading={busy} disabled={!email.trim() || !password}>{t("Change email")}</Button>
        </div>
      </form>
    </Card>
  );
}

function LanguageCard() {
  const { user, updateUser } = useAuth();
  const { lang, setLang } = useI18n();
  const choose = (code: Lang) => {
    if (code === lang) return;
    if (user) {
      updateUser({ ...user, language: code });
      api.updateAccount({ language: code }).catch(() => null);
    }
    setLang(code);
  };
  return (
    <Card>
      <CardHeader title={t("Language")} description={t("The language of the site. Each CV and letter is written in the language of its offer, or the one you choose.")} icon={<Globe className="size-4" />} />
      <div className="grid gap-2 px-5 pt-5 pb-6 sm:grid-cols-3 sm:px-6">
        {LANGS.map((l) => (
          <button key={l.code} type="button" onClick={() => choose(l.code)} dir={l.code === "ar" ? "rtl" : "ltr"}
            className={cn("rounded-xl border px-4 py-3 text-start text-sm font-medium transition-colors",
              l.code === lang ? "border-brand bg-brand-soft/60 text-fg ring-2 ring-brand/25" : "border-line text-muted hover:border-line-strong hover:text-fg")}>
            {l.label}
          </button>
        ))}
      </div>
    </Card>
  );
}

function PlanCard() {
  const { user } = useAuth();
  const { openPlans } = useApp();
  const b = user?.billing;
  if (!user || user.role === "admin" || !b) return null;
  return (
    <Card>
      <CardHeader title={t("Plan")} description={t("Your first {n} CVs are free, then a plan gives unlimited CVs and letters.", { n: b.free_limit })}
        icon={<Crown className="size-4" />} actions={<Button size="sm" variant={b.active ? "secondary" : "primary"} onClick={openPlans}>{b.active ? t("Extend") : t("See the plans")}</Button>} />
      <div className="grid gap-3 px-5 pt-5 pb-6 sm:grid-cols-2 sm:px-6">
        <div className="rounded-xl bg-subtle px-4 py-3">
          <p className="text-xs text-faint">{t("Free CVs used")}</p>
          <p className="mt-1 text-lg font-semibold text-fg tabular-nums">{Math.min(b.used, b.free_limit)} / {b.free_limit}</p>
        </div>
        <div className="rounded-xl bg-subtle px-4 py-3">
          <p className="text-xs text-faint">{t("Current plan")}</p>
          <p className="mt-1 text-lg font-semibold text-fg">
            {b.active && b.plan ? planName(b.plan.kind) : t("No plan")}
          </p>
          {b.active && b.plan?.until && <p className="text-xs text-muted">{t("Until {date}", { date: formatDate(b.plan.until) })}</p>}
        </div>
      </div>
    </Card>
  );
}

function PasswordCard() {
  const { user } = useAuth();
  const toast = useToast();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const mismatch = confirm.length > 0 && confirm !== next;

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setDone(null);
    if (!passwordOk(next)) return setError(t("Choose a stronger password (see the rules below the field)."));
    if (next !== confirm) return setError(t("The two new passwords are not the same."));
    setBusy(true);
    try {
      const r = await api.changePassword(current, next);
      setCurrent(""); setNext(""); setConfirm("");
      const others = r.other_sessions_signed_out;
      setDone(others ? t("Password changed. {n} other session(s) signed out.", { n: others }) : t("Password changed."));
      toast({ kind: "success", title: t("Password changed") });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <CardHeader title={t("Password")} description={t("Other devices signed in to this account are signed out when you change it.")} icon={<LockKeyhole className="size-4" />} />
      <form onSubmit={save} className="space-y-4 px-5 pt-5 pb-6 sm:px-6">
        {user?.default_password && (
          <Alert tone="warning" title={t("You still use the default password")}>
            {t("Anyone who knows the default accounts can sign in as you. Choose your own password below.")}
          </Alert>
        )}
        <Field label={t("Current password")} htmlFor="current-password">
          <PasswordInput id="current-password" value={current} onChange={setCurrent} autoComplete="current-password" className="h-9.5" />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("New password")} htmlFor="new-password">
            <PasswordInput id="new-password" value={next} onChange={setNext} autoComplete="new-password" className="h-9.5" />
            <PasswordRules password={next} />
          </Field>
          <Field label={t("Confirm the new password")} htmlFor="confirm-password" hint={mismatch ? <span className="text-rose-600 dark:text-rose-400">{t("Not the same as the new password.")}</span> : undefined}>
            <PasswordInput id="confirm-password" value={confirm} onChange={setConfirm} autoComplete="new-password" className="h-9.5" />
          </Field>
        </div>
        {error && <Alert tone="danger">{error}</Alert>}
        {done && <Alert tone="success">{done}</Alert>}
        <div className="flex justify-end">
          <Button type="submit" variant="primary" size="sm" icon={<KeyRound className="size-4" />} loading={busy}
            disabled={!current || !next || !confirm}>
            {t("Change password")}
          </Button>
        </div>
      </form>
    </Card>
  );
}

function DeleteCard() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [sure, setSure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!user || user.role === "admin") return null;

  const remove = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await api.deleteAccount(password);
      await signOut();
      navigate("/signin", { replace: true });
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  return (
    <Card className="border-rose-200 dark:border-rose-500/30">
      <CardHeader title={t("Delete my account")} description={t("Deletes your account, your CVs, your profile and every application. This cannot be undone.")}
        icon={<TriangleAlert className="size-4" />} />
      <form onSubmit={remove} className="space-y-4 px-5 pt-5 pb-6 sm:px-6">
        <Field label={t("Your password")} htmlFor="delete-password">
          <PasswordInput id="delete-password" value={password} onChange={setPassword} autoComplete="current-password" className="h-9.5" />
        </Field>
        <label className="flex cursor-pointer items-center gap-2 text-sm text-fg">
          <input type="checkbox" checked={sure} onChange={(e) => setSure(e.target.checked)} className="size-4" />
          {t("I understand that all my data will be deleted.")}
        </label>
        {error && <Alert tone="danger">{error}</Alert>}
        <div className="flex justify-end">
          <Button type="submit" variant="danger" size="sm" icon={<Trash2 className="size-4" />} loading={busy} disabled={!password || !sure}>
            {t("Delete my account")}
          </Button>
        </div>
      </form>
    </Card>
  );
}

export default function AccountPage() {
  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title={t("My account")} description={t("Your picture, name, email, password, language and plan.")} />
      <div className="space-y-6">
        <PictureCard />
        <DetailsCard />
        <EmailCard />
        <LanguageCard />
        <PlanCard />
        <PasswordCard />
        <DeleteCard />
      </div>
    </div>
  );
}
