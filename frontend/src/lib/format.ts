import type { Verdict } from "./types";
import { currentLang, LOCALE, t } from "../i18n";

/** Join class names, skipping falsy values (false, "", 0, null, undefined). */
export function cn(...parts: unknown[]): string {
  return parts.filter((p): p is string => typeof p === "string" && p.length > 0).join(" ");
}

export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  return ((words[0]?.[0] ?? "") + (words.length > 1 ? words[words.length - 1][0] : "")).toUpperCase() || "?";
}

export function firstName(name: string): string {
  return name.trim().split(/\s+/)[0] ?? "";
}

export function formatDate(iso?: string | null): string {
  if (!iso) return "–";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(LOCALE[currentLang()], { day: "numeric", month: "short", year: "numeric" });
}

export function timeAgo(iso?: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  const s = Math.round((Date.now() - d.getTime()) / 1000);
  if (Number.isNaN(s)) return "";
  if (s < 60) return t("just now");
  if (s < 3600) return t("{n} min ago", { n: Math.floor(s / 60) });
  if (s < 86400) return t("{n} h ago", { n: Math.floor(s / 3600) });
  if (s < 86400 * 7) return t("{n} d ago", { n: Math.floor(s / 86400) });
  return formatDate(iso);
}

export function duration(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  return `${Math.floor(seconds / 60)}m ${String(seconds % 60).padStart(2, "0")}s`;
}

export function bytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${Math.round(n / 1024)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export function monthLabel(ym: string): string {
  const [y, m] = ym.split("-").map(Number);
  if (!y || !m) return ym;
  return new Date(y, m - 1, 1).toLocaleDateString(LOCALE[currentLang()], { month: "short", year: "numeric" });
}

export type Tone = "neutral" | "brand" | "success" | "warning" | "danger" | "info";

/** Score colour: 85+ good, 70+ fair, below needs work. */
export function scoreTone(score?: number | null): Tone {
  if (score == null || Number.isNaN(score)) return "neutral";
  return score >= 85 ? "success" : score >= 70 ? "warning" : "danger";
}

export const VERDICTS: Record<Verdict, { label: string; tone: Tone; color: string; short: string }> = {
  "STRONG FIT": { label: "Strong fit", short: "Strong", tone: "success", color: "#10b981" },
  "GOOD FIT": { label: "Good fit", short: "Good", tone: "info", color: "#0ea5e9" },
  STRETCH: { label: "Stretch", short: "Stretch", tone: "warning", color: "#f59e0b" },
  "NOT SUITABLE": { label: "Not suitable", short: "Not suitable", tone: "danger", color: "#f43f5e" },
};

/** The verdict's label in the language on screen. */
export function verdictLabel(v: Verdict, short = false): string {
  const x = VERDICTS[v] ?? VERDICTS.STRETCH;
  return t(short ? x.short : x.label);
}

export const TONE_COLOR: Record<Tone, string> = {
  neutral: "#98a2b3",
  brand: "#2563eb",
  success: "#10b981",
  warning: "#f59e0b",
  danger: "#f43f5e",
  info: "#0ea5e9",
};

export const LANGUAGE: Record<string, string> = { fr: "French", en: "English", ar: "Arabic" };

/** "French", "English", "Arabic" in the language on screen. */
export function languageName(code: string): string {
  return t(LANGUAGE[code] ?? code);
}

export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}
