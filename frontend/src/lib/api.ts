import type { AdminUser, Application, ApplicationSummary, Billing, BillingSettings, CvContent, Job, LangCheck, Payment, Plan, Preferences, Profile, Status, User } from "./types";

import { currentLang, t } from "../i18n";

/** Fired when the session expired (any 401 outside /api/auth): the app goes back to the sign-in page. */
export const UNAUTHORIZED_EVENT = "resumo:unauthorized";
/** Fired when the free CVs are used and no plan is active (HTTP 402): the plans window opens. */
export const PAYMENT_EVENT = "resumo:payment-required";

export const UNREACHABLE = "The Resumo server is not reachable. Start it with: python -m backend --reload";

export const OUTDATED =
  "The Resumo server running on port 8000 is an older version. Stop it (Ctrl+C in its terminal) and start it again with: python -m backend --reload";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    // the interface language: the server writes the fit analysis and the advice in it
    const headers = new Headers(init.headers);
    headers.set("X-Resumo-Lang", currentLang());
    res = await fetch(path, { ...init, headers });
  } catch {
    throw new ApiError(t(UNREACHABLE), 0);
  }
  let data: unknown = null;
  try {
    data = await res.json();
  } catch {
    /* empty or not JSON */
  }
  if (!res.ok) {
    if (res.status === 401 && !path.startsWith("/api/auth/")) window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    if (res.status === 402) window.dispatchEvent(new Event(PAYMENT_EVENT));
    // the account routes always exist on an up-to-date server: 404/405 means an old server is still running
    if ((res.status === 404 || res.status === 405) && path.startsWith("/api/auth/")) throw new ApiError(t(OUTDATED), res.status);
    let detail = (data as { detail?: unknown } | null)?.detail;
    if (Array.isArray(detail)) detail = detail.map((d: { msg?: string }) => d.msg ?? JSON.stringify(d)).join(" | ");
    // no JSON answer at all: the dev proxy could not reach the backend
    if (detail === undefined && [500, 502, 503, 504].includes(res.status)) throw new ApiError(t(UNREACHABLE), 0);
    // the server answers in English: known messages are shown in the user's language
    throw new ApiError(typeof detail === "string" ? t(detail) : t("Request failed (HTTP {code})", { code: res.status }), res.status);
  }
  return data as T;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: body === undefined ? undefined : JSON.stringify(body),
});

type JobStart = { job_id: string };

export const api = {
  me: () => request<{ user: User }>("/api/auth/me"),
  signIn: (email: string, password: string) => request<{ user: User }>("/api/auth/signin", json("POST", { email, password })),
  signUp: (name: string, email: string, password: string) =>
    request<{ user: User }>("/api/auth/signup", json("POST", { name, email, password })),
  signOut: () => request<{ ok: boolean }>("/api/auth/signout", json("POST")),

  status: () => request<Status>("/api/status"),
  reconnect: () => request<Status>("/api/database/reconnect", json("POST")),
  saveSettings: (body: { api_key?: string; model?: string; mode?: "cloud" | "local" | "script"; local_model?: string }) =>
    request<Status>("/api/settings", json("POST", body)),
  testKey: (api_key?: string, mode: "cloud" | "local" | "script" = "cloud") =>
    request<{ ok: boolean; models: string[]; provider: string; provider_name: string; default_model: string }>(
      "/api/settings/test", json("POST", { api_key: api_key || null, mode })),

  updateName: (name: string) => request<{ user: User }>("/api/account", json("PATCH", { name })),
  updateAccount: (body: { name?: string; phone?: string; language?: "en" | "fr" | "ar" }) =>
    request<{ user: User }>("/api/account", json("PATCH", body)),
  changeEmail: (email: string, password: string) => request<{ user: User }>("/api/account/email", json("POST", { email, password })),
  acceptTerms: () => request<{ user: User }>("/api/account/terms", json("POST")),
  deleteAccount: (password: string) => request<{ ok: boolean }>("/api/account/delete", json("POST", { password })),
  billing: () => request<Billing>("/api/billing"),
  requestPayment: (plan: Plan["id"], method: Payment["method"], reference: string) =>
    request<Billing>("/api/billing/request", json("POST", { plan, method, reference })),
  cancelPayment: () => request<Billing>("/api/billing/request", json("DELETE")),
  changePassword: (current_password: string, new_password: string) =>
    request<{ ok: boolean; other_sessions_signed_out: number }>("/api/account/password", json("POST", { current_password, new_password })),
  uploadAvatar: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ user: User }>("/api/account/avatar", { method: "POST", body: form });
  },
  deleteAvatar: () => request<{ user: User }>("/api/account/avatar", json("DELETE")),

  profile: () => request<Profile>("/api/profile"),
  saveProfile: (body: { cv_fr: CvContent; cv_en: CvContent; cv_ar?: CvContent | null; master_profile: string; preferences: Preferences }) =>
    request<{ profile: Profile }>("/api/profile", json("PUT", body)),
  refreshChecks: () => request<Partial<Record<"fr" | "en" | "ar", LangCheck>>>("/api/profile/checks", json("POST")),
  extract: (form: FormData) => request<JobStart>("/api/profile/extract", { method: "POST", body: form }),

  apply: (body: { offer_url: string; offer_text: string; language: string; stop_if_unsuitable: boolean }) =>
    request<JobStart>("/api/applications", json("POST", body)),
  continueApplication: (slug: string) =>
    request<JobStart>(`/api/applications/${encodeURIComponent(slug)}/continue`, json("POST")),
  applications: () => request<{ applications: ApplicationSummary[] }>("/api/applications"),
  application: (slug: string) => request<Application>(`/api/applications/${encodeURIComponent(slug)}`),
  deleteApplication: (slug: string) => request<{ ok: boolean }>(`/api/applications/${encodeURIComponent(slug)}`, json("DELETE")),

  job: (id: string) => request<Job>(`/api/jobs/${id}`),

  // administrator only
  adminUsers: () => request<{ users: AdminUser[] }>("/api/admin/users"),
  adminPayments: (status?: Payment["status"]) =>
    request<{ payments: Payment[]; plans: Plan[]; currency: string }>(`/api/admin/payments${status ? `?status=${status}` : ""}`),
  adminDecidePayment: (id: string, action: "approve" | "reject", note = "") =>
    request<{ payment: Payment }>(`/api/admin/payments/${encodeURIComponent(id)}`, json("POST", { action, note })),
  adminBillingSettings: () => request<BillingSettings>("/api/admin/billing-settings"),
  adminSaveBillingSettings: (body: Partial<BillingSettings>) =>
    request<BillingSettings>("/api/admin/billing-settings", json("PUT", body)),
  adminGivePlan: (id: string, plan: Plan["id"] | null) =>
    request<{ user: AdminUser }>(`/api/admin/users/${encodeURIComponent(id)}/plan`, json("POST", { plan })),
  adminCreateUser: (body: { name: string; email: string; password: string }) =>
    request<{ user: AdminUser }>("/api/admin/users", json("POST", body)),
  adminUpdateUser: (id: string, body: { name?: string; email?: string; password?: string; disabled?: boolean }) =>
    request<{ user: AdminUser }>(`/api/admin/users/${encodeURIComponent(id)}`, json("PATCH", body)),
  adminDeleteUser: (id: string) =>
    request<{ ok: boolean; email: string; applications: number; files: number }>(`/api/admin/users/${encodeURIComponent(id)}`, json("DELETE")),
};

/** "/api/applications/x/cv.pdf?v=1" -> same URL with download=1 (Content-Disposition: attachment). */
export function downloadUrl(url: string): string {
  return url + (url.includes("?") ? "&" : "?") + "download=1";
}

/** Download links for one application: Word versions and the ZIP of every document. */
export const exportUrl = {
  docx: (slug: string, kind: "cv" | "letter") => `/api/applications/${encodeURIComponent(slug)}/${kind}.docx`,
  zip: (slug: string) => `/api/applications/${encodeURIComponent(slug)}/export.zip`,
};
