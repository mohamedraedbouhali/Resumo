import { createContext, Fragment, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { fr } from "./fr";
import { ar } from "./ar";

/** Interface languages. The English text is the key: fr.ts and ar.ts map it to the translation. */
export type Lang = "en" | "fr" | "ar";
export const LANGS: Array<{ code: Lang; label: string; short: string }> = [
  { code: "en", label: "English", short: "EN" },
  { code: "fr", label: "Français", short: "FR" },
  { code: "ar", label: "العربية", short: "ع" },
];
const DICTS: Record<Lang, Record<string, string>> = { en: {}, fr, ar };
const STORE = "resumo.lang";

export type Vars = Record<string, string | number | null | undefined>;
export type T = (text: string, vars?: Vars) => string;

function fill(text: string, vars?: Vars): string {
  if (!vars) return text;
  return text.replace(/\{(\w+)\}/g, (m, k: string) => (vars[k] === undefined || vars[k] === null ? m : String(vars[k])));
}

interface Pattern {
  rx: RegExp;
  names: string[];
  key: string;
}
const PATTERNS: Partial<Record<Lang, Pattern[]>> = {};
/** Placeholders that may hold a list or a sentence (with commas). */
const LONG_VALUES = new Set(["items", "words", "text", "x", "title", "name", "exc", "detail", "comment", "where", "org",
  "role", "t", "offer", "email", "file", "slug", "uri", "label", "list", "langs"]);

/** Keys with {placeholders} also match the texts the server builds ("Apply before 2026-12-20 (57 days left)"). */
function patterns(lang: Lang): Pattern[] {
  let list = PATTERNS[lang];
  if (!list) {
    list = Object.keys(DICTS[lang])
      .filter((k) => /\{\w+\}/.test(k) && k.replace(/\{\w+\}/g, "").replace(/[^A-Za-z]/g, "").length >= 4)
      .map((key) => {
        const names: string[] = [];
        const src = key
          .split(/(\{\w+\})/)
          .map((part) => {
            const m = /^\{(\w+)\}$/.exec(part);
            if (m) {
              names.push(m[1]);
              // a number or a mark never spans the pieces of a text ("5 bullets, 100% quantified"); a list may
              return LONG_VALUES.has(m[1]) ? "(.+?)" : "((?:(?!, |; | · ).)+?)";
            }
            return part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
          })
          .join("");
        return { rx: new RegExp(`^${src}$`, "s"), names, key };
      });
    PATTERNS[lang] = list;
  }
  return list;
}

/** Translate outside React (the language currently shown). */
export function translate(lang: Lang, text: string, vars?: Vars): string {
  const dict = DICTS[lang];
  const hit = dict[text];
  if (hit !== undefined || lang === "en" || vars || typeof text !== "string") return fill(hit ?? text, vars);
  for (const p of patterns(lang)) {
    const m = p.rx.exec(text);
    if (m) {
      const found: Vars = {};
      p.names.forEach((n, i) => (found[n] = dict[m[i + 1]] ?? m[i + 1]));
      return fill(dict[p.key], found);
    }
  }
  return text;
}

function initialLang(): Lang {
  try {
    const saved = localStorage.getItem(STORE);
    if (saved === "en" || saved === "fr" || saved === "ar") return saved;
  } catch {
    /* private mode */
  }
  const nav = (navigator.language || "en").slice(0, 2).toLowerCase();
  return nav === "fr" ? "fr" : nav === "ar" ? "ar" : "en";
}

/** Locale for dates and numbers (Latin digits everywhere, Tunisian Arabic month names). */
export const LOCALE: Record<Lang, string> = { en: "en-GB", fr: "fr-FR", ar: "ar-TN-u-nu-latn" };

let current: Lang = initialLang();
export function currentLang(): Lang {
  return current;
}

/** Translate in the language on screen. The whole app is re-mounted when the language changes, so
 * calling t() during render (even in helpers) always gives the right language. */
export const t: T = (text, vars) => translate(current, text, vars);

/** A technical text the server builds from pieces ("5 bullets, 100% quantified · ATS 95/100"): the whole
 * text when it is known, else each piece (split at " · ", then "; ", then ", "). Unknown pieces stay as
 * they are, and a text with no known piece is returned unchanged. */
export function tx(text: string | null | undefined): string {
  if (!text || current === "en") return text ?? "";
  const whole = translate(current, text);
  if (whole !== text) return whole;
  let changed = false;
  const comma = current === "ar" ? "، " : ", ";
  const piece = (p: string) => {
    const r = translate(current, p);
    if (r !== p) changed = true;
    return r;
  };
  const out = text.split(/( · |; )/).map((part, i) => {
    if (i % 2) return part;
    const r = piece(part);
    if (r !== part) return r;
    return part.split(", ").map(piece).join(comma);
  }).join("");
  return changed ? out : text;
}

interface I18n {
  lang: Lang;
  dir: "ltr" | "rtl";
  setLang: (l: Lang) => void;
  t: T;
}

const Ctx = createContext<I18n | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(current);
  const dir = lang === "ar" ? "rtl" : "ltr";

  useEffect(() => {
    current = lang;
    document.documentElement.lang = lang;
    document.documentElement.dir = dir;
    try {
      localStorage.setItem(STORE, lang);
    } catch {
      /* private mode */
    }
  }, [lang, dir]);

  const setLang = useCallback((l: Lang) => {
    current = l;
    setLangState(l);
  }, []);
  const tr = useCallback<T>((text, vars) => translate(lang, text, vars), [lang]);
  const value = useMemo(() => ({ lang, dir, setLang, t: tr }), [lang, dir, setLang, tr]) as I18n;
  return (
    <Ctx.Provider value={value}>
      <Fragment key={lang}>{children}</Fragment>
    </Ctx.Provider>
  );
}

export function useI18n(): I18n {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useI18n outside I18nProvider");
  return ctx;
}

export function useT(): T {
  return useI18n().t;
}
