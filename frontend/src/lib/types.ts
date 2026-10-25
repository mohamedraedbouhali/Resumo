// Shapes returned by the FastAPI backend (backend/main.py, backend/pipeline.py).

export interface JobStep {
  key: string;
  label: string;
  state: "pending" | "running" | "done" | "skipped" | "error";
  detail: string;
}

export interface Job<R = unknown> {
  id: string;
  kind: "extract" | "apply";
  title: string;
  status: "running" | "done" | "error";
  meta: { slug?: string; company?: string; role?: string };
  progress: number;
  current: string;
  error: string | null;
  elapsed: number;
  steps?: JobStep[];
  result?: R | null;
}

export interface User {
  id: string;
  name: string;
  email: string;
  role: "admin" | "user";
  created_at?: string;
  /** "/api/account/avatar?v=…" or null when the user has no picture */
  avatar_url?: string | null;
  /** still the password the account was created with (admin / user seeds) */
  default_password?: boolean;
  phone?: string;
  /** interface language chosen by the user (null: not chosen yet) */
  language?: "en" | "fr" | "ar" | null;
  /** accepted the current terms of use (asked once, before the dashboard) */
  terms_accepted?: boolean;
  terms_version?: string;
  billing?: Usage;
}

/** Free CVs and plan of one account. */
export interface Usage {
  used: number;
  free_limit: number;
  free_left: number;
  active: boolean;
  admin: boolean;
  plan: { kind: "monthly" | "yearly"; since?: string; until?: string; active: boolean } | null;
}

export interface Plan {
  id: "monthly" | "yearly";
  price: number;
  days: number;
}

export interface Payment {
  id: string;
  user_id: string;
  email: string;
  name: string;
  plan: "monthly" | "yearly";
  amount: number;
  currency: string;
  method: "d17" | "bank" | "cash" | "other";
  reference: string;
  status: "pending" | "approved" | "rejected";
  created_at?: string;
  decided_at?: string;
  note?: string;
}

/** GET /api/billing: what the plans window shows. */
export interface Billing extends Usage {
  plans: Plan[];
  currency: string;
  payment_details: string;
  methods: Payment["method"][];
  pending: Payment | null;
}

/** Plans and payment details, set by the administrator (GET/PUT /api/admin/billing-settings). */
export interface BillingSettings {
  free_cvs: number;
  price_monthly: number;
  price_yearly: number;
  currency: string;
  payment_details: string;
}

/** One account as the administrator sees it (GET /api/admin/users). */
export interface AdminUser extends User {
  last_login?: string | null;
  disabled: boolean;
  is_self: boolean;
  applications: number;
  has_profile: boolean;
  /** open sign-in sessions */
  sessions: number;
  /** a CV is being generated right now */
  busy: boolean;
}

export interface Status {
  user: User | null;
  grok: {
    configured: boolean; mode: "cloud" | "local" | "script"; has_key: boolean; key: string; model: string; base_url: string;
    provider: "xai" | "groq" | "ollama" | "script"; provider_name: string; provider_short: string; console: string;
  };
  database: { connected: boolean; uri: string; name: string; error: string | null };
  profile: { ready: boolean; name: string; headline: string; has_fr: boolean; has_en: boolean; has_ar?: boolean; updated: string | null };
  jobs: Job[];
}

export interface ContactItem {
  text: string;
  url?: string;
}

export interface CvSection {
  type: "summary" | "experience" | "education" | "projects" | "skills" | "list" | "text";
  title: string;
  text?: string;
  entries?: Array<Record<string, unknown>>;
  groups?: Array<{ label: string; items: string }>;
  items?: string[];
}

export interface CvContent {
  meta: { language: string; font: string; target: string };
  name: string;
  headline: string;
  contact: ContactItem[][];
  sections: CvSection[];
}

export interface Preferences {
  contract: string;
  start_window: string[];
  start_negotiable: string[];
  duration_months: { ideal: number | null; min: number | null; max: number | null };
  target_roles: string[];
  acceptable_roles: string[];
  not_interested: string[];
  home_city: string;
  home_country: string;
  home_cities: string[];
  open_to_remote: boolean;
  open_to_abroad: boolean;
  languages: Record<string, string>;
  dealbreakers: string[];
  notes: string;
}

export interface CheckRow {
  check: string;
  status: "PASS" | "WARN" | "FAIL" | "N/A";
  points: number;
  max: number;
  detail: string;
}

export interface LangCheck {
  rebuilt?: { pages: number; scale: number; warnings: string[] };
  uploaded_ats?: { score: number; checks: CheckRow[]; fixes: string[] } | null;
  recruiter?: { score: number; checks: CheckRow[]; fixes: string[] };
  text?: { errors: number; warnings: number };
  error?: string;
}

export interface UploadInfo {
  file_id: string;
  filename: string;
  size: number;
  content_type: string;
  uploaded_at: string;
}

export interface Profile {
  cv_fr: CvContent | null;
  cv_en: CvContent | null;
  cv_ar?: CvContent | null;
  master_profile: string;
  preferences: Preferences;
  uploads: Partial<Record<"fr" | "en" | "ar", UploadInfo>>;
  extraction: { at?: string; model?: string; warnings?: string[]; to_confirm?: string[]; sources?: Record<string, string> };
  updated_at: string | null;
  status: Status["profile"];
  checks: Partial<Record<"fr" | "en" | "ar", LangCheck>>;
  previews: Partial<Record<"fr" | "en" | "ar", string>>;
  upload_urls: Partial<Record<"fr" | "en" | "ar", string>>;
}

export type Verdict = "STRONG FIT" | "GOOD FIT" | "STRETCH" | "NOT SUITABLE";

export interface Dimension {
  name: string;
  points: number;
  max: number;
  why: string;
}

export interface Assessment {
  company: string;
  role: string;
  offer_language: string;
  summary: string;
  metrics: Record<string, string | string[]>;
  dimensions: Dimension[];
  score: number;
  verdict: Verdict;
  emoji: string;
  hard_criteria: Array<{ criterion: string; offer_says: string; status: "ok" | "risk" | "dealbreaker"; comment: string }>;
  requirements: Array<{ requirement: string; type: string; evidence: string; match: string; evidence_text?: string }>;
  strengths: string[];
  gaps: Array<{ gap: string; how_to_handle: string }>;
  questions_for_recruiter: string[];
  keywords: { must: string[]; nice: string[] };
  automatic_score: number | null;
}

export interface Issue {
  severity: "error" | "warning";
  category: string;
  where: string;
  message: string;
  excerpt: string;
}

export interface TextReport {
  errors: number;
  warnings: number;
  issues: Issue[];
  rounds?: number;
  words?: number;
  characters?: number;
}

export interface Tests {
  passed: boolean;
  ats: {
    score: number;
    checks: CheckRow[];
    fixes: string[];
    keywords: { must_found: string[]; must_missing: string[]; nice_found: string[]; nice_missing: string[] };
    bullets: { count: number; quantified_ratio: number; action_ratio: number; avg_words: number } | null;
    base_vs_tailored?: { must: [number, number, number]; nice: [number, number, number] };
  };
  recruiter: { score: number; checks: CheckRow[]; fixes: string[]; notes: Record<string, string[]> };
  text: TextReport;
  letter: TextReport;
}

export interface Feedback {
  pitch: string;
  scorecard: Array<{ dimension: string; points: number; max: number; why: string }>;
  document_score: number;
  document_verdict: string;
  shortlist_odds: "High" | "Medium" | "Low";
  odds_reason: string;
  what_works: string[];
  improvements: string[];
  risks: string[];
  interview_questions: string[];
  application_route: string;
  linkedin_note: string;
  linkedin_note_check: TextReport;
  next_steps: string[];
  questions_for_you: string[];
}

export interface Application {
  slug: string;
  created: string;
  completed?: string;
  status: "assessed" | "complete";
  stopped: boolean;
  offer_url: string;
  offer_markdown?: string;
  language: "fr" | "en" | "ar";
  company: string;
  role: string;
  assessment: Assessment;
  metrics: Record<string, unknown> | null;
  model: string;
  usage: { calls?: number; prompt_tokens?: number; completion_tokens?: number };
  cv?: {
    file: string;
    pdf: string;
    content: CvContent;
    pages: number;
    scale: number;
    layout_warnings: string[];
    rounds: number;
    trimmed: string[];
    changes: string[];
    gaps_not_added: string[];
  };
  letter?: {
    file: string;
    pdf: string;
    text: string;
    pages: number;
    data: { subject: string; recipient: string[]; greeting: string; paragraphs: string[]; closing: string; signature: string };
  };
  tests?: Tests;
  feedback?: Feedback;
}

export interface ApplicationSummary {
  slug: string;
  created: string;
  company: string;
  role: string;
  verdict: Verdict;
  emoji: string;
  score: number;
  status: string;
  stopped: boolean;
  language: string;
  offer_url: string;
  location?: string;
  deadline?: string;
  days_left?: number | null;
  cv?: string;
  letter?: string;
  ats?: number | null;
  recruiter?: number | null;
  passed?: boolean;
  document_score?: number | null;
  shortlist_odds?: string | null;
}
