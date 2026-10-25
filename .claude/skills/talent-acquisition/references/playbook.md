# Senior talent-acquisition playbook

What a senior recruiter knows about how CVs are really read, and how to write one that survives
every reader. Sections are cited from `SKILL.md` as §1, §2…

## §0. The funnel: four readers, four tests
| Reader | Time | What they do | What wins |
|---|---|---|---|
| ATS / parser | instant | parses fields, knockout questions, literal keyword search by the recruiter | clean single column, standard headings, the offer's exact words (`ats_check.py`) |
| Recruiter / TA (often a generalist) | 6-8 s first pass, ~30 s if interested | matches the job title, level, dates, location, school, brands, numbers; checks knockouts | a top third that answers *who, level, fit, proof, availability* |
| Hiring manager (technical) | 1-2 min | looks for proof that you solved problems like theirs | specific bullets: what, how (tools), how much, result |
| Interviewer | 45 min | turns every line into a question | every claim defensible with a 60-second story |

Eye-tracking studies (Ladders) put the first pass at about 6-7 seconds. The eye follows an F
pattern: name and headline, first line of the summary, first company + title + dates, the first
2-3 words of each bullet, bold words, numbers, section headings. Anything else is read **only if
those earned it**.

## §1. Intake: the hiring brief (before writing a word)
A senior recruiter starts with the intake meeting, not the CV. Rebuild it from the offer:
1. **The real job**: the 2-3 problems this hire must solve in the first 6 months. The offer's
   "missions" list is usually ordered by importance; the first two matter most.
2. **Knockouts**: the 3-5 criteria the screener rejects on without reading further: degree / year
   of study, dates and duration, years of experience, language level, location / work
   authorization, a must-have tool.
3. **Screener**: who reads first. A TA generalist matches words and titles literally; a hiring
   manager matches problems. Big companies have both; startups often skip to the manager.
4. **ATS** from the apply URL: `myworkdayjobs.com` Workday, `taleo.net` Taleo, `smartrecruiters`,
   `greenhouse.io`, `lever.co`, `teamtailor`, `welcometothejungle`, LinkedIn Easy Apply (the
   recruiter sees the LinkedIn profile next to the CV, so they must agree).
5. **Persona and level**: what "great" looks like for this level (an intern is hired on potential +
   proof of execution; a junior on delivered work; a senior on scope and impact).
6. **Vocabulary**: the team's own words ("analytics" vs "data science" vs "ML engineering",
   "stakeholders", "insights", "production"). Mirror them where true.
7. **Competition**: applicants count, posting age, company brand. 200+ applicants means the CV
   must win in the first 6 seconds.

## §2. Positioning: one CV, one story
- **Pitch formula** (LinkedIn note, cover letter, interview intro; not the CV profile, see §5):
  *[identity for THIS role] + [best proof] + [what you bring to their problem] + [availability]*. Example: "Final-year data science student who turns raw data into
  predictive models and dashboards (churn model ROC-AUC 0.86, internship at a Big Four firm).
  Seeking a 6-month internship from January 2027."
- **Headline = target role vocabulary + level**, not a generic "Student". It answers "what is
  this person FOR?" A student can name the target honestly ("Data Science Student – NLP &
  Machine Learning"). Never put a job title the candidate never held.
- **Pick one narrative** and make every section serve it: an AI-engineering CV and a
  data-analyst CV built from the same facts lead with different bullets, projects and skills.
- **Lead with brands and numbers where true**: a known employer, a time saving, a model score, a
  dataset size.
  Brands catch generalists; numbers catch everyone.
- **Cut to sharpen**: a senior recruiter's best edit is deletion. Content unrelated to the role
  dilutes the signal (but keep every real internship short: they count as experience).

## §3. The six-second test (top third of the page)
Look only at the top third of the preview and answer, as a stranger:
1. **Who** is this? (name, headline)
2. **What level**? (final-year student, graduating 2027)
3. **Fit for THIS role**? (role words in the headline, matching skills in the summary's first line)
4. **Proof**? (at least one number and one brand, in the headline or the first experience entry)
5. **Available when / where**? (start month + duration; city; open to relocation / remote)

Any "no" is the first fix. Then check: does the first experience entry's first bullet show the
most relevant, most measurable thing the candidate did? Recruiters read the top entry as the current level.

## §4. Bullet surgery
**Formulas**
- Google XYZ: *Accomplished [X] as measured by [Y] by doing [Z]*.
- CAR: *Challenge → Action → Result*.
- Student version: *Verb + what + scope + how (tools) + result*.

**The impact ladder**: push every bullet up as far as the true facts allow, never further.
1. Activity: "Worked on dashboards." (never acceptable)
2. Output: "Built a sales dashboard." (minimum)
3. Output + scope: "...for 12 regional managers, refreshed daily from 3 data sources."
4. Outcome: "...adopted as the weekly reporting tool of the sales team."
5. Business impact: "...cut reporting time by X%." (only with a real figure: **ask the user**)

**Scope signals** when there's no outcome metric (only true ones from the profile): volume
(documents, records, users), breadth (languages, data sources, countries), constraints (offline,
confidential data, deadlines), rigor (cross-validation, baseline comparison, A/B test), team (team
of 3), stack named precisely (exact model, database, framework).

**Rules**
- One idea per bullet; ≤ 2 lines (12-35 words); the most impressive word in the first five.
- Strong, specific verb; no verb used twice in one entry, max twice on the page.
- Numbers as digits (3, not three); English "45%", French "45 %".
- Tools at the end, in parentheses or after "with"/"using"; never a bullet that is only a tool list.
- Past tense for finished roles, present for the current one; French: past participle
  ("Conçu", "Développé") or noun style ("Conception de…"), but one style throughout.
- **Honest verb calibration**: "Led", "Managed", "Architected", "Owned", "Supervised" only if
  literally true. Interns are probed on these. Use "Built", "Developed", "Co-built (team of 3)",
  "Designed" (if they designed it). "Contributed / Participated / Helped" are weak: name the part
  the candidate actually did instead.

**Verb bank**
| Competency | English | Français |
|---|---|---|
| Build | Built, Developed, Engineered, Implemented, Prototyped, Deployed, Integrated, Automated | Conçu, Développé, Implémenté, Prototypé, Déployé, Intégré, Automatisé, Mis en place |
| Analyze | Analyzed, Benchmarked, Evaluated, Measured, Modeled, Forecast, Segmented, Validated, Diagnosed | Analysé, Comparé, Évalué, Mesuré, Modélisé, Prévu, Segmenté, Validé, Diagnostiqué |
| Improve | Reduced, Cut, Increased, Improved, Optimized, Accelerated, Streamlined, Stabilized | Réduit, Diminué, Augmenté, Amélioré, Optimisé, Accéléré, Simplifié, Fiabilisé |
| Data | Collected, Cleaned, Merged, Structured, Scraped, Indexed, Labeled | Collecté, Nettoyé, Fusionné, Structuré, Extrait, Indexé, Annoté |
| Communicate | Presented, Documented, Wrote, Trained, Co-authored, Explained | Présenté, Documenté, Rédigé, Formé, Co-rédigé, Vulgarisé |
| Design | Designed, Defined, Specified, Planned | Conçu, Défini, Spécifié, Planifié |

**Weak → strong (patterns)**
| Weak | Strong (only with true facts) |
|---|---|
| Responsible for the CI/CD pipeline. | Reduced deployment time by 40% by automating tests and containerizing deployments (Docker, GitLab CI). |
| Participated in a chatbot project. | Built a support chatbot that answers questions over 300 help-center articles with cited sources (Python, vector search). |
| Worked on machine learning models. | Trained a churn model (ROC-AUC 0.86 on test) on 50,000 customer records merged from 2 systems. |
| Contributed to a market study. | Benchmarked 8 competing tools on price and features to support a buy-or-build decision. |

## §5. Section-by-section standards
- **Header**: name, headline, email, phone, LinkedIn, GitHub/portfolio, **city + country**
  (recruiters filter by location; for abroad offers add mobility: "open to relocation" only if
  `preferences.md` says so). No photo, birth date or marital status unless the market expects it (§6).
- **Profile / summary** (house rule): one simple sentence, 15-50 words: the candidate's name, what
  and where they study, what they are looking for (contract, duration, start month, domain, city). No internship,
  employer, project, skill list or metric (those prove themselves in Experience and Projects). No
  adjectives about personality, no "I".
- **Experience**: reverse chronological; org, honest title, dates, city. 1-3 bullets each,
  the most relevant role gets the most lines. Keep short internships (they count as experience)
  but give irrelevant ones one line.
- **Projects**: 2-4, best first. Treat them like jobs: name, team size, data size, method, metric,
  stack. Three deep projects beat eight one-liners. "Prototype" / "in progress" when true.
- **Skills**: 3-7 groups named after the offer's categories, offer's words first, ≤ 14 items each,
  only what the candidate can defend in an interview. The key ones must also appear in a bullet (recruiters
  trust skills shown in context; listed-only skills get probed). No self-rated bars or stars.
- **Education**: school, exact degree, "final year", expected graduation when the offer cares;
  relevant coursework only to cover a gap (and only if true).
- **Certifications**: most relevant first; max 1-2 "in progress"; a long in-progress list reads
  as padding.
- **Languages**: CEFR level + certificate (credible) e.g. "English (B2, TOEIC 850)". Never
  upgrade "B2" to "fluent".
- **Interests / volunteering**: only when it signals something (leadership in a student
  association, volunteering, team sports = teamwork, responsibility). Cut first when space is tight.

## §6. Market norms
| Market | Length | Photo / personal data | Must state | Specifics |
|---|---|---|---|---|
| France | 1 page (students) | photo optional, rare in tech; no age / marital status | stage de fin d'études, 6 mois, start month, **convention de stage** | Titles: Expériences professionnelles, Formation, Compétences, Projets, Langues. A paid "gratification" is mandatory for internships over 2 months. A non-EU student enrolled abroad needs the internship agreement validated by the French authorities before the long-stay "stagiaire" visa: plan 2-3 months, say the school provides the convention. "Je recherche…" in the summary is accepted in France, but the implied form is stronger. |
| Tunisia | 1 page | photo common but optional | "Stage PFE", duration, start, sometimes the PFE topic of interest | CV usually in French; certifications and school weigh heavily; recruiters use LinkedIn, TanitJobs, Keejob. |
| Germany / DACH | 1-2 pages (Lebenslauf) | photo optional (anti-discrimination law); tabular | month/year dates, **German level (CEFR)**, Pflichtpraktikum or freiwillig | A **Pflichtpraktikum** (mandatory internship required by the degree) is exempt from minimum wage, so companies prefer it: say so when true. Voluntary internships over 3 months must pay minimum wage. Cover letter (Anschreiben) often expected. |
| UK / Ireland | 1 page student, 2 experienced | no photo, no birth date | right to work / visa status if asked | "Personal statement" = summary; British spelling. |
| US / Canada | 1 page, US Letter | no photo, birth date, nationality | sponsorship need (honestly, in the form, not the CV) | Metrics-heavy; "Resume". Interns from abroad usually need a J-1 sponsor. |
| Gulf (UAE, KSA, Qatar) | 1-2 pages | photo, nationality, visa status common | availability, nationality (if the candidate chooses) | Arabic is a real asset: make "Arabic (native)" visible. Add photo / nationality only if the user wants. |
| Startups / remote / international | 1 page | none | time zone, remote setup | GitHub and portfolio links up top; product sense and shipped things over coursework. |

## §7. Red flags a senior recruiter spots in the first pass
| Red flag | Why it hurts | Fix |
|---|---|---|
| Generic headline ("Student") | no answer to "fit for what?" | role words in the headline |
| No availability / dates that don't match the offer | #1 knockout for internships | start month + duration in the summary |
| Overclaiming (Led, Expert, "fluent" with B2, a 6-week intern who "architected") | one inflated line discredits all others | honest verbs, CEFR levels |
| Skills soup (40+ items, tools never used) | looks like keyword stuffing; gets probed | prune to the offer, prove the key ones in bullets |
| Task bullets ("Responsible for…") | says what the job was, not what the candidate did | verb + scope + result |
| Adjectives ("rigorous, passionate, self-driven") | every CV says it; unverifiable | delete, show through evidence |
| Inconsistent dates / formats / CV vs LinkedIn mismatch | looks careless or hiding something | one format; align LinkedIn |
| Typos, mixed languages (French words in an English CV), "45 %" in English | attention-to-detail signal | proofread, typography (`text_check.py`) |
| Semicolons, two sentences crammed in one line, Capitalized Common Words mid-sentence | reads as careless or machine-written | one sentence per line, commas or "and", lowercase common words (`text_check.py`) |
| Many "in progress" certifications | padding | 1-2 relevant ones |
| Project dump without depth | no proof of depth | 2-4 projects with data, method, metric |
| Title inflation | caught at reference check | keep "Intern" / "Stagiaire" |
| Irrelevant or old content (high school, long hobby list) | dilutes the signal | cut |
| Wrong language for the offer, 2 pages for a student, file named "CV.pdf" | basic filter | offer language, 1 page, Firstname_LASTNAME_target.pdf |

## §8. Students and PFE: what screeners check first
- **Dates**: "6-month end-of-study internship (PFE) from January 2027" visible in the top third.
  Engineering-school PFE recruiters screen on this before anything else.
- **Level**: "final-year engineering student, graduating 2027". Never imply a completed degree.
- **Experience count**: internships count; state them honestly (an observation internship is an
  observation internship). Don't sum unrelated internships as "experience in X".
- **Projects are evidence**: give team projects the same rigor as jobs (team size, data, metric).
- **Abroad**: internship agreement (convention) from the school; never claim a work permit the
  candidate doesn't have; flag visa lead time in the feedback, not on the CV.

## §9. When the profile misses the bar
A senior recruiter is honest about odds and finds the route that works:
- **Don't stretch facts** to pass a screen: inflated CVs fail at interview or reference check.
- **Hard knockouts** (years of experience, completed degree, nationality): the ATS or the first
  screen usually rejects. Say it plainly, estimate the odds, and propose the better door: the
  company's internship / junior posting, a referral, a direct message to the hiring manager with
  one proof that matches their problem.
- **Soft gaps** (one tool, one domain): apply. Show adjacent proof and learning speed; list the gap
  for the cover letter or interview, never fake it on the CV.

## §10. Application kit (beyond the CV)
- **LinkedIn alignment**: headline, About, titles and dates must match the CV (recruiters open
  both). Same role words in the LinkedIn headline as in the CV headline.
- **Connection note** (≤ 300 characters): who the candidate is + one proof that matches their problem + the
  ask (a 15-min chat or who handles intern hiring). No attachment, no "please hire me".
- **Hiring-manager email** (5 lines): subject = role + one proof; why them (one specific thing
  about their product/team); one proof; availability; link to CV/portfolio.
- **Cover letter / lettre de motivation**: 3 short paragraphs: *you* (their problem, specific),
  *me* (2 proofs mapped to it), *us* (what the candidate will do in the role, dates, ask). France: the
  "vous / moi / nous" structure is classic.
- **Referral**: a referral moves a CV to the top of the pile: check who the candidate knows at the
  company (school alumni, former colleagues).

## §11. Interview defensibility
Every line on the CV is a question waiting to happen. For each bullet the candidate must be able to tell a
60-second STAR story (Situation, Task, Action, Result) and answer "what exactly was YOUR part?",
"why this method?", "what would you do differently?", "how did you measure it?". Typical traps on
a CV:
- High metrics invite leakage questions (a 0.95 score: how was the split done? any temporal leakage?).
- Listed-only skills get tested (SQL, Power BI, a framework): be ready, or remove them for that offer.
- Team projects: "what did you build yourself?"
- Short internships: "what did you deliver in 6 weeks?"
List the 5 questions each CV will most likely trigger in the review.

## §12. Recruiter scorecard (the judgment half)
Score the **document** (what can still be improved), then separately the **shortlist odds**
(what the profile can do for this offer).

| Dimension | Max | 100% means |
|---|---|---|
| Six-second impression | 20 | top third answers who / level / fit / proof / availability |
| Relevance & positioning | 20 | one clear story for this role; order and cuts serve it; offer vocabulary mirrored |
| Evidence & impact | 20 | bullets at rung 3+ of the impact ladder; real numbers; specific tools |
| Knockouts visibly answered | 15 | dates, duration, level, languages (CEFR), location / mobility all findable in seconds |
| Credibility & defensibility | 15 | no overclaim, no adjectives, every line defensible, consistent with LinkedIn |
| Polish | 10 | `recruiter_review.py` score / 10 |

Document verdict: **≥ 85 ready to send · 70-84 fix first · < 70 rewrite**.
Shortlist odds (honest prediction for this offer and competition): **High / Medium / Low**, with
the one reason that drives it (often a knockout the CV can't fix).
