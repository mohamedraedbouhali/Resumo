---
name: apply
description: Full pipeline for a job or internship offer. Use whenever the user gives an offer link (or pastes an offer) and wants to know if it suits them and/or wants a tailored CV. Fetches the offer, measures it, gives a fit verdict, generates a one-page ATS-tested tailored CV PDF in output/<slug>/, and reports metrics and feedback.
argument-hint: <job offer URL, or paste the offer text>
---

# /apply: offer → metrics → verdict → tailored CV → recruiter pass → tests → feedback

Input: $ARGUMENTS (a URL or pasted offer text; if empty, use the link/text from the conversation,
or ask for it). Several links → run the pipeline for each, then add a comparison table ranked
best first.

Run every step here, in order. Don't skip the tests. The user expects everything verified.

## 0. Load the candidate (every run, fresh)
Read `profile/master_profile.md`, `profile/preferences.md`, and the base CV in the offer's
language (`profile/base_cv_en.json` or `profile/base_cv_fr.json`). If they don't exist, stop and
ask the user to upload their CVs in the web app first (`python -m backend`, step 1). If they don't exist, stop and
ask the user to upload their CVs in the web app first (`python -m backend`, step 1).

## 1. Get the offer → skill `web-to-markdown`
Produces `output/<slug>/job_<slug>.md`. Blocked page → ask the user to paste the text, stop.

## 2. Measure the offer
```bash
python tools/offer_metrics.py output/<slug>/job_<slug>.md --json output/<slug>/metrics_<slug>.json
```
Gives: contract, duration, start, level, years required, location zone & mode, residency /
work-permit constraints, language levels vs the candidate's, deadline & days left, posting age, closed
status, stipend, perks, red flags, tech skills (must/nice) with the candidate's coverage, and a provisional
score. If a value looks wrong (regex misread), trust the offer text and correct it in the assessment.

## 3. Assess the fit → skill `job-eligibility-assessor`
Produces `output/<slug>/assessment_<slug>.md` (metrics dashboard, 8-dimension score, verdict,
gaps, ATS keywords).

**Gate:** verdict NOT SUITABLE → give the feedback (step 8 format, without the CV part) and ask
"Do you still want a tailored CV for it?". Stop unless they say yes. Otherwise continue.

## 4. Tailor the CV → skill `resume-tailor`
Produces `output/<slug>/content_<slug>.json` (the draft).

## 5. Senior recruiter pass → skill `talent-acquisition`
Reviews the draft as a senior talent-acquisition partner would (hiring brief, positioning,
6-second scan, bullet impact, knockouts, market norms, red flags, interview defensibility),
fixes the content JSON within the never-invent rule, and writes `output/<slug>/recruiter_<slug>.md`
(scorecard, shortlist odds, changes, interview questions, application kit).

## 6. Build + test (loop until everything passes)
```bash
python cv_builder.py output/<slug>/content_<slug>.json --preview
python tools/ats_check.py output/<slug> --json output/<slug>/ats_<slug>.json
python tools/recruiter_review.py output/<slug> --json output/<slug>/recruiter_<slug>.json
python tools/text_check.py output/<slug> --json output/<slug>/text_<slug>.json
```
Pass criteria, all required:
- builder: `OK`, 1 page, scale ≥ 0.97, no "header line too long" warning
- ATS check: score ≥ 90, no ❌ row, must-have keywords ≥ 85 % (except keywords that are
  real gaps: never add those)
- recruiter review: `recruiter_review.py` ≥ 90, no ❌ · recruiter scorecard ≥ 85
- language & punctuation: `text_check.py` 0 errors (no semicolons, one sentence per line, no
  mid-sentence capitals, profile = name + studies + what they are looking for, nothing else)
- action-verb bullets 100 %. Quantified bullets: as many as the true facts allow.
- visual check: Read the PNG. One page, no overlap, no odd characters, balanced spacing, and
  the top third answers who / level / fit / proof / availability. Then delete the PNG.
Fix the content JSON and re-run until it passes (max ~4 rounds). Report anything that can't
pass and why.

## 7. Log it
Append one row to `output/applications.md`:
`| Date | Company | Role | Verdict | Score | Deadline | Link | CV |`. CV = relative path to the PDF.

## 8. Feedback to the user (short, in the user's language)
```
## <Company> – <Role>
**Verdict: <emoji> <VERDICT> (<score>/100)**: one-sentence recommendation.

| Offer metrics | |
|---|---|
| Contract · duration · start | … |
| Location · mode | … |
| Languages | … |
| Deadline | <date> (<n> days left) |
| Skills coverage | must <x> % · nice <y> % |
| Red flags | … |

**Why it fits**: 2-4 bullets with evidence
**Watch out**: gaps, risks, to-dos (visa, dates, language, closed…)

**Tailored CV**: [<file>.pdf](output/<slug>/<file>.pdf)
| CV tests | |
|---|---|
| ATS compatibility | <score>/100 |
| Keyword match (base → tailored) | must a % → b % · nice c % → d % |
| Bullets | <n> % action verbs · <m> % quantified |
| Page | 1 page, <fill> % filled |
| Recruiter review | scorecard <x>/100 · checks <y>/100 · shortlist odds <High/Medium/Low> |
| Language & punctuation | <n> errors (text_check.py) |
Missing keywords (true gaps, not added): …

**Recruiter notes** ([full review](output/<slug>/recruiter_<slug>.md)): the 2-3 key changes
(before → after), the interview questions to prepare, the best route to apply (posting,
referral, hiring manager)

**Next steps**: deadline, documents, 1-3 questions whose answers would add real metrics to the CV
```
Emojis: ✅ STRONG FIT, 🟢 GOOD FIT, 🟠 STRETCH, ❌ NOT SUITABLE.
Only claim the CV is ready if step 6 passed. Any message you draft for the candidate (LinkedIn note, email,
cover letter) goes through `python tools/text_check.py --text "..."` first: 0 errors.
