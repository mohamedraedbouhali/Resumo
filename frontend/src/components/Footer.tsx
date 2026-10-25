import { Link } from "react-router-dom";
import { Logo } from "./Navbar";
import { t } from "../i18n";

/** Footer of every signed-in page (the sign-in and sign-up pages have their own layout). */
export function Footer() {
  return (
    <footer className="border-t border-line bg-surface/60">
      <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-8 sm:px-6 md:flex-row md:items-start md:justify-between lg:px-8">
        <div className="max-w-md">
          <Link to="/" className="brand inline-flex items-center gap-2 rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-brand/40" aria-label={t("Resumo, home")}>
            <Logo />
            <span className="inline-flex items-baseline font-display text-[1.2rem] leading-none font-extrabold tracking-[-0.04em]">
              <span className="brand-wordmark pb-0.5">Resumo</span>
              <span className="brand-dot" />
            </span>
          </Link>
          <p className="mt-3 text-sm leading-relaxed text-muted">
            {t("Your job-application assistant. Resumo checks whether an offer suits you, then writes a tailored one-page CV and a motivation letter from your real facts only, tested for ATS parsers and recruiters.")}
          </p>
        </div>
        <p className="text-xs text-faint md:mt-2 md:text-end">
          © {new Date().getFullYear()} Resumo
          <br />
          {t("Your data stays in your own database.")}
        </p>
      </div>
    </footer>
  );
}
