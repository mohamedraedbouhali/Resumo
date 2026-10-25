import { useEffect, useRef, useState } from "react";
import { Navigate, Route, Routes, useLocation, useSearchParams } from "react-router-dom";
import { DatabaseZap, RefreshCw } from "lucide-react";
import { AppProvider, useApp } from "./context/AppContext";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { SignIn, SignUp } from "./pages/Auth";
import { TermsGate } from "./pages/Terms";
import { ToastProvider } from "./components/Toast";
import { Navbar } from "./components/Navbar";
import { Footer } from "./components/Footer";
import { PlansDialog } from "./components/PlansDialog";
import { Alert, Button } from "./components/ui";
import { api } from "./lib/api";
import { I18nProvider, t, useI18n } from "./i18n";
import Dashboard from "./pages/Dashboard";
import UploadPage from "./pages/Upload";
import ProfilePage from "./pages/Profile";
import ApplyPage from "./pages/Apply";
import ApplicationsPage from "./pages/Applications";
import ApplicationPage from "./pages/Application";
import AccountPage from "./pages/Account";
import AdminUsersPage from "./pages/AdminUsers";
import NotFound from "./pages/NotFound";

function SystemBanner() {
  const { status, statusError, refreshStatus } = useApp();
  const [busy, setBusy] = useState(false);
  if (statusError)
    return (
      <Alert tone="danger" title={t("The backend is not reachable")} className="mb-6"
        action={<Button size="sm" variant="secondary" icon={<RefreshCw className="size-4" />} onClick={() => refreshStatus()}>{t("Retry")}</Button>}>
        {t("Start it with")} <code className="rounded bg-rose-100 px-1 dark:bg-rose-500/20">python -m backend</code>{t(", then retry.")}
      </Alert>
    );
  if (status && !status.database.connected)
    return (
      <Alert tone="danger" title={t("MongoDB is offline")} className="mb-6"
        action={
          <Button size="sm" variant="secondary" loading={busy} icon={<DatabaseZap className="size-4" />}
            onClick={async () => { setBusy(true); await api.reconnect().catch(() => null); await refreshStatus(); setBusy(false); }}>
            {t("Reconnect")}
          </Button>
        }>
        {status.database.error ?? t("Cannot reach {uri}.", { uri: status.database.uri })}
      </Alert>
    );
  return null;
}

function Shell() {
  const { pathname } = useLocation();
  const isAdmin = useAuth().user?.role === "admin";
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]); // block body: scrollTo returns a Promise in recent Chrome

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:px-8 lg:py-10">
        <SystemBanner />
        {isAdmin ? (
          // the administrator only manages users and payments: no CV pages
          <Routes>
            <Route path="/" element={<AdminUsersPage />} />
            <Route path="/account" element={<AccountPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        ) : (
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/profile/upload" element={<UploadPage />} />
            <Route path="/apply" element={<ApplyPage />} />
            <Route path="/applications" element={<ApplicationsPage />} />
            <Route path="/applications/:slug" element={<ApplicationPage />} />
            <Route path="/account" element={<AccountPage />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        )}
      </main>
      <Footer />
      {!isAdmin && <PlansDialog />}
    </div>
  );
}

function Splash() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-canvas">
      <img src="/logo-mark.png" alt="" className="size-14 animate-pulse" />
    </div>
  );
}

/** Once signed in on /signin or /signup: go to ?next= (a local path only), else the dashboard. */
function AfterAuth() {
  const [params] = useSearchParams();
  const next = params.get("next") ?? "/";
  return <Navigate to={next.startsWith("/") && !next.startsWith("//") ? next : "/"} replace />;
}

/** The account's language wins when signing in; an account without one keeps this device's language. */
function LanguageSync() {
  const { user, updateUser } = useAuth();
  const { lang, setLang } = useI18n();
  const done = useRef<string | null>(null);
  useEffect(() => {
    if (!user) {
      done.current = null;
      return;
    }
    if (done.current === user.id) return;
    done.current = user.id;
    if (user.language && user.language !== lang) setLang(user.language);
    else if (!user.language) {
      updateUser({ ...user, language: lang });
      api.updateAccount({ language: lang }).catch(() => null);
    }
  }, [user, lang, setLang, updateUser]);
  return null;
}

/** Signed out: only the sign-in and sign-up pages. Signed in: the terms first (once), then the app. */
function Root() {
  const { user, loading } = useAuth();
  const { pathname, search } = useLocation();
  if (loading) return <Splash />;
  const next = encodeURIComponent(pathname + search);
  if (user && user.role !== "admin" && user.terms_accepted === false && pathname !== "/signin" && pathname !== "/signup")
    return <TermsGate />;
  return (
    <Routes>
      <Route path="/signin" element={user ? <AfterAuth /> : <SignIn />} />
      <Route path="/signup" element={user ? <AfterAuth /> : <SignUp />} />
      <Route path="/*" element={user
        ? <AppProvider key={user.id}><Shell /></AppProvider>
        : <Navigate to={pathname === "/" ? "/signin" : `/signin?next=${next}`} replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <AuthProvider>
        <I18nProvider>
          <LanguageSync />
          <ToastProvider>
            <Root />
          </ToastProvider>
        </I18nProvider>
      </AuthProvider>
    </ErrorBoundary>
  );
}
