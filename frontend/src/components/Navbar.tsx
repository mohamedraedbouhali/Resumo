import { useEffect, useRef, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { Briefcase, ChevronDown, Crown, DatabaseZap, Loader2, LogOut, Menu, Pencil, Settings, UserRound, Users, X } from "lucide-react";
import { ThemeToggle } from "./ThemeToggle";
import { useApp } from "../context/AppContext";
import { useAuth } from "../context/AuthContext";
import { cn, formatDate } from "../lib/format";
import { t } from "../i18n";
import { LanguageSwitcher } from "./LanguageSwitcher";
import { Avatar } from "./Avatar";
import { Badge } from "./ui";

const LINKS = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/profile", label: "Profile" },
  { to: "/apply", label: "New application" },
  { to: "/applications", label: "Applications" },
];
/** The administrator only manages users: no CV pages. */
const ADMIN_LINKS = [{ to: "/", label: "Users", end: true }];

/** Rocket mark: floats while idle, launches when its parent `.brand` link is hovered (see index.css). */
export function Logo({ className }: { className?: string }) {
  return (
    <span className={cn("brand-rocket size-10 shrink-0", className)} aria-hidden="true">
      <img src="/logo-mark.png" alt="" className="size-9 object-contain" draggable={false} />
    </span>
  );
}

function RunningJob() {
  const { jobs, status } = useApp();
  const running = Object.values(jobs).filter((j) => j.status === "running");
  const job = running[running.length - 1] ?? status?.jobs?.[0];
  if (!job) return null;
  const to = job.kind === "extract" ? "/profile/upload" : "/apply";
  return (
    <Link to={to} className="hidden items-center gap-2 rounded-full border border-brand/25 bg-brand-soft py-1 pe-3 ps-2 text-xs font-medium text-brand-ink transition-colors hover:border-brand/50 sm:inline-flex">
      <Loader2 className="size-3.5 animate-spin" />
      <span className="max-w-[11rem] truncate">{job.meta.company || (job.title ? t(job.title) : t("Working"))}</span>
      <span className="tabular-nums opacity-70">{job.progress}%</span>
    </Link>
  );
}

/** Free CVs left, or the plan's end date: opens the plans window. */
function PlanPill() {
  const { user } = useAuth();
  const { openPlans } = useApp();
  const b = user?.billing;
  if (!user || user.role === "admin" || !b) return null;
  const label = b.active && b.plan?.until ? t("Plan until {date}", { date: formatDate(b.plan.until) })
    : b.free_left > 0 ? t("{n} free CVs left", { n: b.free_left }) : t("No free CVs left");
  return (
    <button onClick={openPlans} title={t("Plans")}
      className={cn("hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium transition-colors lg:inline-flex",
        b.active ? "border-emerald-500/30 text-emerald-700 hover:bg-emerald-50 dark:text-emerald-400 dark:hover:bg-emerald-500/10"
          : b.free_left > 0 ? "border-line text-muted hover:bg-subtle hover:text-fg"
            : "border-amber-500/40 text-amber-700 hover:bg-amber-50 dark:text-amber-400 dark:hover:bg-amber-500/10")}>
      <Crown className="size-3.5" /> {label}
    </button>
  );
}

function UserMenu() {
  const { user, signOut } = useAuth();
  const { openPlans } = useApp();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const outside = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", outside);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", outside); document.removeEventListener("keydown", esc); };
  }, [open]);
  if (!user) return null;
  const item = "flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm text-fg hover:bg-subtle";
  return (
    <div ref={box} className="relative">
      <button onClick={() => setOpen((o) => !o)} className="flex items-center gap-1 rounded-full p-0.5 pe-1.5 transition-colors hover:bg-subtle" aria-label={t("Account menu")} aria-expanded={open}>
        <Avatar user={user} />
        <ChevronDown className={cn("size-3.5 text-faint transition-transform", open && "rotate-180")} />
      </button>
      {open && (
        <div className="absolute end-0 z-50 mt-2 w-64 animate-slide-up rounded-xl border border-line bg-surface p-1.5 shadow-lg shadow-black/10">
          <Link to="/account" onClick={() => setOpen(false)} className="group flex items-center gap-3 rounded-lg px-3 py-2.5 hover:bg-subtle" title={t("Edit my account")}>
            <Avatar user={user} className="size-10 text-sm" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-fg">{user.name}</p>
              <p className="truncate text-xs text-muted">{user.email}</p>
              {user.role === "admin" && <Badge tone="brand" className="mt-1.5">{t("Administrator")}</Badge>}
            </div>
            <Pencil className="size-3.5 shrink-0 text-faint opacity-0 transition-opacity group-hover:opacity-100" />
          </Link>
          <div className="my-1 h-px bg-line" />
          <Link to="/account" onClick={() => setOpen(false)} className={item}><Settings className="size-4 text-faint" /> {t("My account")}</Link>
          {user.role === "admin" ? (
            <Link to="/" onClick={() => setOpen(false)} className={item}><Users className="size-4 text-faint" /> {t("Users and payments")}</Link>
          ) : (
            <>
              <Link to="/profile" onClick={() => setOpen(false)} className={item}><UserRound className="size-4 text-faint" /> {t("My CV profile")}</Link>
              <Link to="/applications" onClick={() => setOpen(false)} className={item}><Briefcase className="size-4 text-faint" /> {t("My applications")}</Link>
              <button onClick={() => { setOpen(false); openPlans(); }} className={item}><Crown className="size-4 text-faint" /> {t("Plans")}</button>
            </>
          )}
          <div className="my-1 h-px bg-line" />
          <button onClick={async () => { setOpen(false); await signOut(); navigate("/signin", { replace: true }); }}
            className={cn(item, "text-rose-600 dark:text-rose-400")}>
            <LogOut className="size-4" /> {t("Sign out")}
          </button>
        </div>
      )}
    </div>
  );
}

export function Navbar() {
  const { status } = useApp();
  const links = useAuth().user?.role === "admin" ? ADMIN_LINKS : LINKS;
  const [open, setOpen] = useState(false);
  const loc = useLocation();
  useEffect(() => { setOpen(false); }, [loc.pathname]);
  const dbDown = status && !status.database.connected;

  return (
    <header className="sticky top-0 z-40 border-b border-line bg-surface/80 backdrop-blur-lg supports-[backdrop-filter]:bg-surface/70">
      <div className="mx-auto flex h-16 max-w-7xl items-center gap-4 px-4 sm:px-6 lg:px-8">
        <Link to="/" className="brand flex shrink-0 items-center gap-2 rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-brand/40" aria-label={t("Resumo, home")}>
          <Logo />
          <span className="inline-flex items-baseline font-display text-[1.35rem] leading-none font-extrabold tracking-[-0.04em]">
            <span className="brand-wordmark pb-0.5">Resumo</span>
            <span className="brand-dot" />
          </span>
        </Link>

        <nav className="ms-4 hidden items-center gap-0.5 md:flex">
          {links.map((l) => (
            <NavLink
              key={l.to}
              to={l.to}
              end={l.end}
              className={({ isActive }) =>
                cn("rounded-lg px-3 py-1.5 text-sm font-medium transition-colors",
                  isActive ? "bg-subtle text-fg" : "text-muted hover:text-fg")
              }
            >
              {t(l.label)}
            </NavLink>
          ))}
        </nav>

        <div className="ms-auto flex items-center gap-1.5 sm:gap-2">
          <RunningJob />
          {dbDown && (
            <span className="hidden items-center gap-1.5 rounded-full bg-rose-50 px-2.5 py-1 text-xs font-medium text-rose-700 ring-1 ring-rose-600/15 sm:inline-flex dark:bg-rose-500/10 dark:text-rose-400">
              <DatabaseZap className="size-3.5" /> {t("Database offline")}
            </span>
          )}
          <PlanPill />
          <LanguageSwitcher />
          <ThemeToggle />
          <UserMenu />
          <button className="grid size-9 place-items-center rounded-lg text-muted hover:bg-subtle md:hidden" onClick={() => setOpen((o) => !o)} aria-label={t("Menu")}>
            {open ? <X className="size-5" /> : <Menu className="size-5" />}
          </button>
        </div>
      </div>

      {open && (
        <nav className="border-t border-line px-4 py-3 md:hidden">
          {links.map((l) => (
            <NavLink
              key={l.to}
              to={l.to}
              end={l.end}
              className={({ isActive }) => cn("block rounded-lg px-3 py-2 text-sm font-medium", isActive ? "bg-subtle text-fg" : "text-muted")}
            >
              {t(l.label)}
            </NavLink>
          ))}
        </nav>
      )}
    </header>
  );
}
