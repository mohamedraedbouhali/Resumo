# Resumo (CV Maker)

Turns your CV into a tailored one-page CV and motivation letter for each job offer. No AI and no API
key: rules do the work in about a second per application, and nothing leaves your computer. React
frontend, FastAPI backend, MongoDB database: everything runs on your computer.

## Requirements
- Python 3.11+ and Node.js 20+
- MongoDB running locally (the Windows service "MongoDB"), or a URI in `.env`

## Start
```
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
python -m backend
```
Or double-click `start.bat` (builds the frontend the first time). The app opens at http://127.0.0.1:8000.

Two accounts exist from the first start:

| Email | Password | Role |
|---|---|---|
| `admin@gmail.com` | `admin` | administrator: manages the users, has no CVs |
| `user@gmail.com` | `user` | a normal user: uploads CVs and makes applications |

These passwords are weak: change them in **My account** (they are never reset afterwards).
Anyone can also **create an account** from the sign-up page. A new account first reads and accepts
the **terms of use**, then the dashboard opens.

Development with hot reload: `python -m backend --reload` and, in another terminal,
`cd frontend && npm run dev`, then open http://localhost:5173 (API calls are proxied to :8000).

## How the documents are written (no AI)
`backend/script_ai.py` does everything an AI model would, by rules:

| Step | What the script does |
|---|---|
| Fit verdict | The 8-part score from `offer_metrics.py`, with each must-have skill checked against your CVs (proven in a job or project, only listed, or missing), hard criteria (contract, dates, location, languages, deadline, legitimacy), questions for the recruiter |
| Tailored CV | Your own bullets and projects, reordered and selected for the offer, a headline aimed at the role, the one-sentence profile (studies, contract, duration, start, city), the offer's keywords you really have put first in the skills, everything else cut to one page |
| Motivation letter | A you / me / us letter in French, English or Arabic filled with your strongest proofs, turned into the first person ("Built…" becomes "I built…", "تطوير…" becomes "عملت على تطوير…") |
| Fixes after the tests | Semicolons, two sentences on one line, capitals, typography, fixed until `text_check.py` finds nothing |
| Recruiter feedback | Scorecard, shortlist odds, risks, interview questions and a LinkedIn note, computed from the ATS and recruiter reports |

What it cannot do: reword a weak bullet ("Participated in…" stays as you wrote it), invent a better
story, or translate a CV (upload both languages). It never writes anything that is not in your
profile, and it only claims a skill when that exact word is in your CV: a related skill ("finance" for
"banking") is reported as a gap, never written. A well-written base CV gives well-written documents.

## Accounts
- Sign up / sign in with email and password. Each account has its own profile, CVs and
  applications: nobody else can see them.
- Passwords are hashed with bcrypt; the session is an HttpOnly cookie (30 days); 5 wrong passwords
  lock that email for 15 minutes.
- **My account** (menu at the top right): profile picture (JPG, PNG, WebP or GIF up to 5 MB, cropped
  to a 256 px square), name and phone, email (password asked), interface language, plan, password
  (your other devices are signed out) and **delete my account** (every CV, application and file).
- **Terms of use**: asked once before the dashboard, and again when the terms change
  (`TERMS_VERSION` in `backend/auth.py`). The text is in `frontend/src/pages/Terms.tsx`: it is a
  template, have it checked for your country before opening the site to the public.
- Default accounts: override them in `.env` (`DEFAULT_ADMIN_EMAIL`, `DEFAULT_ADMIN_PASSWORD`,
  `DEFAULT_USER_EMAIL`, `DEFAULT_USER_PASSWORD`) or turn them off with `SEED_DEFAULT_ACCOUNTS=0`.

## Plans (3 free CVs, then 15 DT a month or 140 DT a year)
- Every account gets **3 free CVs** (one application with its CV and letter counts once). After that,
  a new application opens the **plans window**: 15 DT for 30 days or 140 DT for 365 days, unlimited
  CVs and letters during the plan. The top bar shows the free CVs left or the plan's end date.
- **Paying is manual**: the user pays the administrator (D17, bank transfer, cash...) and sends the
  payment reference from the plans window. The administrator sees it in **Users and payments** and
  approves or rejects it: the plan starts at once (a new plan is added after the current one). The
  administrator can also give or remove a plan with the crown button of a user.
- Settings in `.env`: `FREE_CVS`, `PRICE_MONTHLY`, `PRICE_YEARLY`, `CURRENCY` and `PAYMENT_DETAILS`
  (where to pay, shown in the plans window). An online payment (Konnect, Flouci, a card) would need a
  merchant account with one of them: it is not built in.

## Languages: English, French, Arabic
- The whole site is in **English, French or Arabic** (the globe button, top right). Arabic is right
  to left. The choice is kept on the device and in the account. The translations are in
  `frontend/src/i18n/` (`fr.ts`, `ar.ts`: English text → translation).
- The fit analysis, the advice and the list of CV changes are written in the language of the site;
  the CV, the letter, the pitch, the interview questions and the LinkedIn note in the CV language.
- **Arabic CVs**: upload an Arabic CV next to the French and English ones (a Word `.docx` file is read
  best), then choose "Arabic" as the language of the documents. The PDFs are right to left with
  shaped Arabic letters (Arial or Tahoma), the Word files are right to left too. Limits: from a PDF,
  an ATS reads Arabic less reliably than Latin text, and in an uploaded Arabic PDF, levels written in
  brackets next to Latin words ("(C1)") can come out in the wrong order: check them in the profile.

## How it works
1. **Upload your CVs** (French and English, and Arabic if you want CVs in Arabic; PDF / DOCX / TXT). A script (`tools/cv_extract.py`) reads
   the layout, section titles, entries, dates and contact details and copies every fact into your
   profile with your own wording. When the two versions disagree (dates, numbers, an entry in only one
   of them), it asks you instead of choosing. Only one language? The other version starts as a copy
   with translated section titles.
2. **Profile**: check your CVs rebuilt as PDFs, the ATS score of your current CV, the facts to
   confirm, and set your preferences (contract, start, roles, location, languages).
3. **New application**: paste an offer (or a link). The app measures it, gives a verdict
   (✅ strong fit, 🟢 good fit, 🟠 stretch, ❌ not suitable, scored /100 on 8 dimensions), writes the
   CV and the letter in the offer's language from your real facts only, tests them (ATS,
   recruiter checks, language), fixes what it can, then gives recruiter feedback: shortlist odds,
   risks, interview questions, a LinkedIn note.
4. **Applications**: every offer with its scores, documents and deadline. **Export** the CV and the
   letter as PDF (to send) or Word `.docx` (to edit), or everything in one ZIP (both PDFs, both Word
   files, the letter as text, the LinkedIn note).

## Where the data is
| What | Where |
|---|---|
| Accounts and sessions | MongoDB `cv_maker.users`, `cv_maker.sessions` |
| Profile per user (CVs as data, fact sheet, preferences) | MongoDB `cv_maker.profile` |
| Applications per user (verdict, CV, letter, tests, feedback) | MongoDB `cv_maker.applications` |
| Uploaded CVs, generated PDFs, profile pictures | MongoDB GridFS (`files` bucket) |
| Each user's working files (PDF tools) | `data/users/<user id>/profile/` and `output/` |

## Rules the app follows
- Never invents experience, skills, tools, numbers, dates or certifications. A requirement you
  don't have is reported as a gap, never written on the CV.
- One page, standard section titles, one-column layout that ATS parsers read correctly.
- House style: profile = one simple sentence, no semicolons, one sentence per bullet, no capital
  letters in the middle of a sentence except names and acronyms.

## API
| Method | Path | Does |
|---|---|---|
| POST | `/api/auth/signup` · `/api/auth/signin` · `/api/auth/signout` | accounts (cookie session) |
| GET | `/api/auth/me` | the signed-in user |
| GET | `/api/status` | database, user, profile, running jobs |
| PATCH | `/api/account` | `{name, phone, language}` |
| POST | `/api/account/email` · `/api/account/terms` · `/api/account/delete` | change the email (password asked) · accept the terms · delete my account (password asked) |
| GET · POST · DELETE | `/api/billing` · `/api/billing/request` | free CVs, plans and the pending payment · send a payment `{plan, method, reference}` · cancel it |
| GET · POST | `/api/admin/payments[?status=]` · `/api/admin/payments/{id}` | payments to confirm · `{action: approve or reject}` |
| POST | `/api/admin/users/{id}/plan` | `{plan: monthly, yearly or null}`: give or remove a plan |
| POST | `/api/account/password` | `{current_password, new_password}` (signs out your other sessions) |
| POST / DELETE / GET | `/api/account/avatar` | upload / remove / get your profile picture |
| POST | `/api/database/reconnect` | retry MongoDB |
| POST | `/api/profile/extract` | multipart `cv_fr`, `cv_en` (one or both) and optional `cv_ar` → job id |
| GET / PUT | `/api/profile` | read / save the profile |
| POST | `/api/profile/checks` | re-run the checks of the current CV |
| GET | `/api/profile/preview/{fr,en,ar}` · `/api/profile/uploads/{fr,en,ar}` | rebuilt CV PDF · original upload |
| POST | `/api/applications` | `{offer_url, offer_text, language (auto, fr, en, ar), stop_if_unsuitable}` → job id (402 when the free CVs are used and no plan is active; the `X-Resumo-Lang` header sets the language of the analysis) |
| POST | `/api/applications/{slug}/continue` | write the documents for an offer stopped as "not suitable" |
| GET / DELETE | `/api/applications[/{slug}]` | list / one / delete |
| GET | `/api/applications/{slug}/{cv,letter}.pdf[?download=1]` | the PDFs |
| GET | `/api/applications/{slug}/{cv,letter}.docx` · `/api/applications/{slug}/export.zip` | Word files · everything in a ZIP |
| GET | `/api/jobs/{id}` | progress of a running job |

## Command-line tools
```
python tools/cv_extract.py "my_cv.pdf" --json my_cv.json     # read a CV into data
python tools/ats_check.py --pdf "my_cv.pdf" --must "Python, SQL, Power BI"
python tools/text_check.py --text "Bonjour Madame, ..." --lang fr
```

## Optional: an AI model instead of the script
The app has no AI settings and uses the script. The old AI code is still there, off by default:
`python set_api_key.py --cloud` (a Grok or Groq key) or `--local` (a model run by Ollama) switches to
it, and `python set_api_key.py --script` switches back. It is saved in `.env` as `AI_PROVIDER`.
