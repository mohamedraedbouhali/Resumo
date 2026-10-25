---
name: resume-tailor
description: Generate a tailored, ATS-optimized, one-page CV for a specific offer from the candidate's base CV in profile/ (same single-column format). Writes output/<slug>/content_<slug>.json, builds the PDF with cv_builder.py and tests it with tools/ats_check.py. Use after the assessment, or when the user asks for a CV adapted to an offer.
---

# Tailor the CV to one offer

Inputs: `output/<slug>/job_<slug>.md`, `output/<slug>/assessment_<slug>.md` (strengths, gaps,
ATS keywords), `profile/master_profile.md`, base CV JSON. If `profile/` is empty, stop and ask the
user to upload their CVs in the web app (`python -m backend`, step 1).

## Golden rule: never invent
Only facts from `master_profile.md` (never its **"To confirm"** section) / the base JSON. When
sources disagree, use the most conservative wording (an observation internship stays an observation
internship). Team projects can say so ("team of 4"); it's honest and shows teamwork. No new
employers, titles (keep the exact job title), dates, tools, numbers, metrics, responsibilities or
certifications. "In progress" certifications stay "(in progress)". You may **rephrase, reorder,
select, merge, emphasize, expand acronyms, and move true project details into the matching
experience** (a project done during an internship can be told in that internship's bullets). A
keyword the offer wants that is not in the profile → don't add it, list it as a gap, ask the user
(if they confirm, add it to `master_profile.md` first).

## ATS format (already built into cv_builder.py: don't fight it)
Single column, standard section titles in the CV language, contact info as text at the top,
real text (no images/icons/tables), embedded fonts, one page, date ranges on every entry, file
named `<Firstname>_<LASTNAME>_<slug>.pdf` (ASCII, no spaces).

## 1. Language
CV language = offer language. French offer → `profile/base_cv_fr.json`; English (or any other
language) → `profile/base_cv_en.json`.

## 2. Write `output/<slug>/content_<slug>.json`
Copy the base JSON, then:
- **meta.target**: "<Company> – <Role>".
- **headline**: targets the role, stays true. E.g. "Data science student – NLP & machine learning".
- **Profile**: one simple sentence and nothing else: the candidate's name, what and where they
  study (or their current level), what they are looking for (contract, duration, start month,
  domain of the offer, city). No internship, employer, project, skill list or metric.
  EN: "Jane DOE, final-year engineering student in data science at Acme University in Lyon, France,
  looking for a 6-month end-of-study internship in <domain> starting January 2027 in <city>."
  FR: "Jane DOE, élève-ingénieure en dernière année de data science à Acme University (Lyon), à la
  recherche d'un stage de fin d'études de 6 mois en <domaine> à partir de janvier 2027 à <ville>."
- **Keywords**: every must-have keyword the candidate truly has must appear **in context** (in a
  bullet or a project), not only in the skills list. The profile only carries the target domain.
  Use the offer's exact spelling; expand acronyms once ("RAG (retrieval-augmented generation)").
- **Bullets**: start with a strong past-tense action verb (Conçu, Développé, Réduit, Automatisé…
  / Built, Designed, Reduced…). Never start with Participated / Contributed / Helped / Took part /
  Responsible for / a noun. Pattern: verb + what + how (tech) + result/scale. 15-35 words,
  max 2 lines. **One sentence per bullet and per project text**, **no semicolons** (use a comma or
  "and"), **no capital letters in the middle of a sentence** except proper nouns and acronyms.
- **Quantify with true numbers only**: the ones in `master_profile.md`. Name the concrete models,
  tools and datasets when the offer cares. Never estimate or round up. Bullets that `ats_check`
  lists as "without a number" → ask the user for the real figure in the final feedback.
- **Experience**: reverse chronological. 2-3 bullets for the most relevant role. Unrelated
  internships: keep them short (one bullet), they still count as experience.
- **Section order**: Profile → Experience → whatever proves the fit best (Projects / Skills /
  Education / Certifications). Education always stays.
- **Projects**: 2-4 most relevant, best first; drop ones already shown in Experience.
- **Skills**: offer keywords first in each group; drop irrelevant items; rename/merge groups to
  mirror the offer; keep the Languages group.
- **Certifications**: most relevant first; drop the least relevant if space is needed.
- `**bold**`: sparing (≤ 1 per bullet, key metric or key tech).
- **Recruiter craft** (`.claude/skills/talent-acquisition/references/playbook.md` §2-§5): one
  story per CV, headline in the role's words, impact ladder, varied verbs, honest verbs (no "Led"
  an intern didn't lead), no adjectives about the candidate (rigorous, passionate, self-driven),
  no "I". Typography: English "45%", French "45 %".

### JSON schema (what `cv_builder.py` accepts)
```json
{
  "meta": {"language": "fr|en", "font": "palatino", "target": "Company – Role"},
  "name": "...", "headline": "...",
  "contact": [[{"text": "...", "url": "..."}], [...]],
  "sections": [
    {"type": "summary",    "title": "Profile", "text": "..."},
    {"type": "experience", "title": "Experience", "entries": [
        {"org": "Acme Corp", "role": "Data Intern", "dates": "06/2025 – 08/2025",
         "location": "Lyon", "bullets": ["..."]}]},
    {"type": "education",  "title": "Education", "entries": [{"org": "...", "role": "...", "dates": "...", "location": "..."}]},
    {"type": "projects",   "title": "Projects", "entries": [{"name": "...", "text": "...", "tech": "optional", "bullets": ["optional"]}]},
    {"type": "skills",     "title": "...", "groups": [{"label": "...", "items": "a, b, c"}]},
    {"type": "list",       "title": "Certifications", "items": ["..."]},
    {"type": "text",       "title": "...", "text": "..."}
  ]
}
```
Keep contact info unchanged; you may add the candidate's city as a plain-text item (`{"text": "Lyon, France"}`).

## 3. Build & test (repeat until it passes)
```bash
python cv_builder.py output/<slug>/content_<slug>.json --preview
python tools/ats_check.py output/<slug> --json output/<slug>/ats_<slug>.json
python tools/recruiter_review.py output/<slug> --json output/<slug>/recruiter_<slug>.json
python tools/text_check.py output/<slug> --json output/<slug>/text_<slug>.json
```
Targets: builder `OK`, 1 page, scale ≥ 0.97 · ATS score ≥ 90, no ❌ · must-have keywords ≥ 85 %
(true gaps excepted) · 100 % action-verb starts · recruiter review ≥ 90, no ❌ · text_check 0
errors. Too long → trim: least relevant project → unrelated old entries → irrelevant skills → least
relevant certifications → long bullets → summary. Large empty space at the bottom (fill < 80 %) →
add a relevant true bullet/project back. Read the PNG for a visual check, then delete it.

## 4. Report
Give the user: ATS score, keyword match base → tailored (from ats_check), what was emphasized/
removed, gaps not added, and the metric questions. In the `apply` pipeline, hand the draft to the
`talent-acquisition` skill for the senior recruiter pass before the final report.
