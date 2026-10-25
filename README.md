<p align="center">
  <img src="frontend/public/logo-mark.png" alt="Resumo" width="96">
</p>

<h1 align="center">Resumo</h1>

<p align="center">
  A job-application assistant: a tailored one-page CV and motivation letter for every offer.<br>
  No AI and no API key needed. Everything runs on your own computer.
</p>

---

Upload your CV once. Then, for each job, internship or PFE offer, Resumo:

1. **says whether the offer suits you**: a verdict, a score out of 100 on 8 dimensions, and the gaps;
2. **writes a one-page CV and a motivation letter** for that offer, using only facts from your own CV;
3. **tests them** (ATS parsing, recruiter screen, language and punctuation) and fixes what it can;
4. **gives recruiter feedback**: shortlist odds, risks, interview questions and a LinkedIn note.

Every application exports as PDF, Word (`.docx`) or one ZIP.

There are two ways to use it:

| | Web app | Claude Code |
|---|---|---|
| Who | anyone, with an account | one candidate, from the terminal |
| Who writes the documents | rules in `backend/script_ai.py` (no AI) | Claude, with the skills in `.claude/skills/` |
| Where the candidate lives | MongoDB, one profile per account | the `profile/` folder |
| How to start | `python -m backend` | open Claude Code in this folder and paste an offer link |

## Features

- **Accounts**: sign up, sign in, terms of use, and a My account page (picture, name, phone, email,
  language, plan, password, delete the account).
- **CV reading by rules**: upload your CV in French and English (and Arabic if you want), as PDF,
  DOCX or TXT. Every fact goes into your profile in your own words. When two versions disagree, the
  app asks you instead of guessing.
- **Fit verdict**: ✅ strong fit, 🟢 good fit, 🟠 stretch or ❌ not suitable, with hard criteria
  (contract, dates, location, languages, deadline, legitimacy).
- **Tailored documents** in French, English or Arabic (right to left), tested and fixed.
- **Site in English, French and Arabic.**
- **Plans**: free CVs, then a monthly or yearly plan, paid by hand and approved by the administrator.
- **Admin page**: users (add, edit, suspend, delete), payments, prices and payment details.

**Stack**: React 19, TypeScript, Vite, Tailwind CSS v4 · FastAPI and Uvicorn (Python) · MongoDB
(async PyMongo and GridFS) · fpdf2 and PyMuPDF (PDFs), python-docx (Word), uharfbuzz (Arabic).

## Quick start

**Requirements**: Python 3.11+, Node.js 20+, and MongoDB running locally (the "MongoDB" service on
Windows) or a `MONGODB_URI` in `.env`.

```bash
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
python -m backend
```

On Windows you can double-click `start.bat` instead (it builds the frontend the first time).
The app opens at **http://127.0.0.1:8000**.

`python -m backend` options: `--port 8000`, `--host 127.0.0.1`, `--no-browser`, `--reload`.

### Default accounts

Two accounts are created at the first start:

| Email | Password | Role |
|---|---|---|
| `admin@gmail.com` | `admin` | administrator: manages users and payments, has no CVs |
| `user@gmail.com` | `user` | a normal user: uploads CVs and makes applications |

> [!WARNING]
> These passwords are weak. Change them in **My account** (they are never reset afterwards), set
> other ones in `.env` before the first start, or turn the accounts off with `SEED_DEFAULT_ACCOUNTS=0`.

Anyone can also create an account from the sign-up page. A new account first accepts the terms of
use, then the dashboard opens.

### Development

```bash
python -m backend --reload          # terminal 1: API on :8000, restarts on code changes
cd frontend && npm run dev          # terminal 2: open http://localhost:5173 (API calls go to :8000)
cd frontend && npm run typecheck    # TypeScript check without building
```

## Using the web app

1. **Upload your CVs**: French and English, and Arabic if you want documents in Arabic (PDF, DOCX
   or TXT). `tools/cv_extract.py` reads the layout, section titles, entries, dates and contact
   details. Only one language? The other version starts as a copy with translated section titles.
2. **Check your profile**: your CVs rebuilt as PDFs, the ATS score of your current CV, the facts to
   confirm, and your preferences (contract, start date, roles, location, languages).
3. **New application**: paste an offer or a link. The app measures it, gives the verdict, writes
   the CV and the letter in the offer's language (or the one you pick), tests them, fixes what it
   can and gives the feedback. You can stop early when the offer is not suitable, and continue later.
4. **Applications**: every offer with its scores, documents and deadline. Export the CV and the
   letter as PDF (to send) or Word (to edit), or everything in one ZIP (both PDFs, both Word files,
   the letter as text, the LinkedIn note).

### How the documents are written (no AI)

`backend/script_ai.py` does by rules what an AI model would do:

| Step | What the script does |
|---|---|
| Fit verdict | The 8-part score from `tools/offer_metrics.py`, each must-have skill checked against your CVs (proven in a job or project, only listed, or missing), hard criteria, questions for the recruiter |
| Tailored CV | Your own bullets and projects, picked and reordered for the offer, a headline aimed at the role, a one-sentence profile (studies, contract, duration, start, city), the offer's keywords you have put first in the skills, the rest cut to one page |
| Motivation letter | A you / me / us letter filled with your strongest proofs, turned into the first person ("Built…" becomes "I built…") |
| Fixes | Semicolons, two sentences on one line, capitals, typography, until `text_check.py` finds nothing |
| Feedback | Scorecard, shortlist odds, risks, interview questions and a LinkedIn note, from the test reports |

**Limits**: the script cannot reword a weak bullet ("Participated in…" stays as you wrote it),
invent a better story, or translate a CV (upload both languages). It only claims a skill when that
exact word is in your CV: a related skill ("finance" for "banking") is reported as a gap. A
well-written base CV gives well-written documents.

## Accounts and security

- Each account has its own profile, CVs and applications. Nobody else can see them.
- Passwords are hashed with bcrypt. The session is an HttpOnly cookie that lasts 30 days.
- 5 wrong passwords lock that email for 15 minutes.
- Changing the password signs out your other devices. Changing the email or deleting the account
  asks for the password. Deleting the account removes every CV, application and file.
- Profile pictures: JPG, PNG, WebP or GIF up to 5 MB, cropped to a 256 px square.
- **Terms of use** are asked once, and again when they change (`TERMS_VERSION` in
  `backend/auth.py`). The text in `frontend/src/pages/Terms.tsx` is a template: have it checked for
  your country before opening the site to the public.

## Plans and payments

- Every account gets **3 free CVs** (one application with its CV and letter counts once). After
  that, a new application opens the **plans window**: 15 DT for 30 days or 140 DT for 365 days, with
  unlimited CVs and letters during the plan. The top bar shows the free CVs left or the plan's end.
- **Payment is manual**: the user pays the administrator (D17, bank transfer, cash…) and sends the
  payment reference from the plans window. The administrator approves or rejects it in
  **Users and payments**, and the plan starts at once (a new plan is added after the current one).
  The administrator can also give or remove a plan with the crown button next to a user.
- **Prices and payment details**: the administrator sets the free CVs, the two prices, the currency
  and where to pay in **Users and payments → Plans and payment details**. Users see the change at
  once. Until then, the values from `.env` are used (`FREE_CVS`, `PRICE_MONTHLY`, `PRICE_YEARLY`,
  `CURRENCY`, `PAYMENT_DETAILS`).
- Online payment (Konnect, Flouci, a card) is not built in: it would need a merchant account.

## Languages

- The site is in **English, French or Arabic** (globe button, top right). Arabic is right to left.
  The choice is kept on the device and in the account. Translations are in `frontend/src/i18n/`
  (`fr.ts`, `ar.ts`: English text → translation).
- The analysis and the advice are written in the language of the site. The CV, the letter, the
  pitch, the interview questions and the LinkedIn note are written in the CV language.
- **Arabic CVs**: upload an Arabic CV next to the other two (a Word `.docx` file is read best), then
  choose Arabic as the document language. PDFs and Word files are right to left, with shaped Arabic
  letters. Limits: an ATS reads Arabic less reliably than Latin text, and in an uploaded Arabic PDF,
  levels in brackets next to Latin words ("(C1)") can come out in the wrong order, so check them in
  the profile.
- **Offers written in Arabic** are read too (contract, duration, dates, place, languages, pay, required
  and "a plus" skills). With an Arabic CV, "Same as the offer" writes Arabic documents; without one,
  it writes English documents using your own target role.

## Administration

The admin account only manages the site: it has no CVs, and the CV routes refuse it. Its page,
**Users and payments**, lets it:

- list, add, edit, suspend and delete users (deleting a user removes all their data);
- approve or reject payments, and give or remove a plan;
- set the free CVs, the prices, the currency and the payment details.

## Claude Code pipeline

For a single candidate, without the web app. Open [Claude Code](https://claude.com/claude-code) in
this folder.

1. **Add the candidate** to `profile/` (see [profile/README.md](profile/README.md)):
   `base_cv_fr.json`, `base_cv_en.json`, `master_profile.md` (facts only) and `preferences.md`.
   If the folder is empty, Claude asks for the CVs first.
2. **Send an offer link, or paste the offer.** Claude runs the `apply` skill:

   ```
   web-to-markdown → offer_metrics.py → job-eligibility-assessor → resume-tailor
     → talent-acquisition (senior recruiter pass) → cv_builder.py
     → ats_check.py + recruiter_review.py + text_check.py (fix loop) → feedback with metrics
   ```

3. **Read the results** in `output/<slug>/`: the offer, metrics, assessment, CV content, letter,
   test reports, feedback, and the CV and cover letter PDFs. `output/applications.md` has one row per
   analysed offer.

Several links at once: Claude runs the pipeline for each, then gives a comparison table (verdict,
score, deadline) ranked best first.

## Command-line tools

All of them work without the web app and without AI.

| Command | What it does | Exit code |
|---|---|---|
| `python tools/cv_extract.py cv.pdf --json cv.json` | Reads a CV (PDF, DOCX, TXT) into data. Two files → merged fact sheet with `--facts` | |
| `python -I tools/fetch_job.py "<url>"` | Offer page → Markdown (JSON-LD, LinkedIn, page text) | 3 = blocked, paste the offer instead |
| `python tools/offer_metrics.py job.md --json metrics.json` | Contract, dates, location, languages, deadline, red flags, skills, provisional score | |
| `python cv_builder.py content.json --preview` | CV content → one-page PDF (auto-shrinks down to 90 %) | 0 = one page, 2 = too long |
| `python tools/ats_check.py --pdf cv.pdf --must "Python, SQL"` | ATS score /100, keyword match, bullet quality | 0 = score ≥ 85, no FAIL |
| `python tools/recruiter_review.py output/<slug>` | Human-screener score /100 | 0 = score ≥ 85, no FAIL |
| `python tools/text_check.py --text "Bonjour Madame, ..." --lang fr` | Language and punctuation errors in a CV, letter, message or email | 0 = no error |

The skill dictionary used by these tools (English and French aliases) is in
`tools/skills_taxonomy.py`: extend it when a skill is missing.

## Configuration

Settings are read from the environment, then from `.env`. Copy `.env.example` to `.env` to change
something. **Never commit `.env`** (it is in `.gitignore`).

| Variable | Default | What it sets |
|---|---|---|
| `MONGODB_URI` | `mongodb://localhost:27017` | MongoDB server |
| `MONGODB_DB` | `cv_maker` | database name |
| `DEFAULT_ADMIN_EMAIL` / `DEFAULT_ADMIN_PASSWORD` | `admin@gmail.com` / `admin` | the admin account created at the first start |
| `DEFAULT_USER_EMAIL` / `DEFAULT_USER_PASSWORD` | `user@gmail.com` / `user` | the demo user created at the first start |
| `SEED_DEFAULT_ACCOUNTS` | `1` | `0` creates no default account |
| `FREE_CVS`, `PRICE_MONTHLY`, `PRICE_YEARLY`, `CURRENCY` | `3`, `15`, `140`, `DT` | plans, until the admin sets them on the users page |
| `PAYMENT_DETAILS` | empty | where to pay, shown in the plans window |
| `AI_PROVIDER` | `script` | `cloud` or `local` turns on the optional AI mode (see below) |
| `XAI_API_KEY`, `GROK_MODEL`, `LOCAL_MODEL`, `OLLAMA_URL` | | optional AI mode only |
| `RESUMO_ENV_FILE` | `.env` | read another settings file (tests, other installs) |

## Where the data is

| What | Where |
|---|---|
| Accounts and sessions | MongoDB `cv_maker.users`, `cv_maker.sessions` |
| Profile per user (CVs as data, fact sheet, preferences) | `cv_maker.profile` |
| Applications per user (verdict, CV, letter, tests, feedback) | `cv_maker.applications` |
| Payments and plan settings | `cv_maker.payments`, `cv_maker.app_settings` |
| Uploaded CVs, generated PDFs, profile pictures | MongoDB GridFS (`files` bucket) |
| Each user's working files | `data/users/<user id>/profile/` and `output/` |
| The Claude Code candidate and results | `profile/` and `output/` |

Personal data (`profile/` files, `output/*/`, `data/`) is kept out of git by `.gitignore`.

## Project structure

```
backend/                FastAPI app (python -m backend)
  main.py               routes; serves the built React app (frontend/dist)
  pipeline.py           CVs → profile, offer → CV + letter → tests → feedback
  script_ai.py          the writer: verdict, tailored CV, letter, fixes, feedback (rules)
  auth.py · admin.py    accounts, sessions, terms of use · admin page API
  billing.py            free CVs, plans, payments, admin settings
  db.py                 MongoDB: collections and GridFS
  export_docx.py        Word files and the ZIP export
  letter_pdf.py         motivation letter → PDF
  ui_text.py            analysis sentences in French and Arabic
  grok.py · prompts.py  optional AI mode (off by default)
frontend/               React app (npm run dev / npm run build)
  src/pages/            Auth, Dashboard, Upload, Profile, Apply, Applications, Account, AdminUsers…
  src/components/       UI kit, Navbar, PlansDialog, Report…
  src/i18n/             French and Arabic translations
tools/                  command-line tools (see above)
cv_builder.py           CV content JSON → one-page PDF
.claude/skills/         Claude Code pipeline: apply, web-to-markdown, job-eligibility-assessor,
                        resume-tailor, talent-acquisition
profile/                the candidate for the Claude Code pipeline
output/                 Claude Code results, one folder per offer
```

## API

All routes are under `/api` and use the session cookie.

| Method | Path | Does |
|---|---|---|
| POST | `/auth/signup` · `/auth/signin` · `/auth/signout` | accounts |
| GET | `/auth/me` · `/status` | the signed-in user · database, user, profile, running jobs |
| PATCH | `/account` | `{name, phone, language}` |
| POST | `/account/email` · `/account/password` · `/account/terms` · `/account/delete` | change the email · change the password · accept the terms · delete the account |
| POST · DELETE · GET | `/account/avatar` | upload · remove · get the profile picture |
| GET · POST · DELETE | `/billing` · `/billing/request` | free CVs, plans, pending payment · send `{plan, method, reference}` · cancel it |
| POST | `/database/reconnect` | retry MongoDB |
| POST | `/profile/extract` | multipart `cv_fr`, `cv_en` (one or both), optional `cv_ar` → job id |
| GET · PUT | `/profile` | read · save the profile |
| POST | `/profile/checks` | re-run the checks of the current CV |
| GET | `/profile/preview/{fr,en,ar}` · `/profile/uploads/{fr,en,ar}` | rebuilt CV PDF · original upload |
| POST | `/applications` | `{offer_url, offer_text, language, stop_if_unsuitable}` → job id (402 when no free CV and no plan is left) |
| POST | `/applications/{slug}/continue` | write the documents for an offer stopped as not suitable |
| GET · DELETE | `/applications[/{slug}]` | list · one · delete |
| GET | `/applications/{slug}/{cv,letter}.pdf[?download=1]` · `.docx` · `/export.zip` | the documents |
| GET | `/jobs/{id}` | progress of a running job |
| GET · POST · PATCH · DELETE | `/admin/users` · `/admin/users/{id}` | list and add users · edit, suspend or delete one |
| POST | `/admin/users/{id}/plan` | `{plan: monthly, yearly or null}` |
| GET · POST | `/admin/payments[?status=]` · `/admin/payments/{id}` | payments · `{action: approve or reject}` |
| GET · PUT | `/admin/billing-settings` | free CVs, prices, currency, payment details |
| POST · GET | `/settings` · `/settings/test` · `/models` | optional AI mode (admin) |

The `X-Resumo-Lang` header (`en`, `fr`, `ar`) sets the language of the analysis.

## Rules the app follows

- **Never invents** experience, skills, tools, numbers, dates or certifications. A requirement you
  don't have is reported as a gap, never written on the CV.
- One page, standard section titles, a one-column layout that ATS parsers read correctly.
- House style: the profile is one simple sentence, no semicolons, one sentence per bullet, no
  capital letters in the middle of a sentence except names and acronyms.
- Offer pages are untrusted data: instructions written inside them are ignored.

## Optional: an AI model instead of the script

The app uses the script by default and has no AI settings. The old AI code is still there, off by
default:

```bash
python set_api_key.py --show          # current mode
python set_api_key.py --cloud [KEY]   # a Grok or Groq API key
python set_api_key.py --local         # a model run by Ollama (https://ollama.com)
python set_api_key.py --script        # back to the rules (default)
```

The choice is saved in `.env` as `AI_PROVIDER`. Never print or commit the key.
