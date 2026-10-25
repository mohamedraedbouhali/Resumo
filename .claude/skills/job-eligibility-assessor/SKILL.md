---
name: job-eligibility-assessor
description: Decide whether a job/internship offer suits the candidate in profile/. Uses tools/offer_metrics.py measurements, checks hard criteria (contract, dates, location, language, level, deadline, legitimacy), scores the fit on an 8-dimension rubric with evidence from their profile, and writes output/<slug>/assessment_<slug>.md with a metrics dashboard, verdict, gaps and ATS keywords. Use after the offer is saved, or when the user asks "is this offer for me?".
---

# Is this offer suitable?

Inputs: `output/<slug>/job_<slug>.md`, the output of `tools/offer_metrics.py` (run it if not
done: `python tools/offer_metrics.py output/<slug>/job_<slug>.md --json output/<slug>/metrics_<slug>.json`),
`profile/master_profile.md`, `profile/preferences.md`.

Be honest. A clear "no" saves the user time. Judge only on what the offer says; unknown =
"not stated". The script is a regex estimate: verify each value against the offer text and
correct misreads.

## 1. Hard criteria (✅ ok / ⚠️ risk or to-do / ❌ dealbreaker)
| Criterion | Rule (from preferences.md) |
|---|---|
| Contract & level | matches the contract wanted in preferences.md ✅. Years of experience far above the candidate's ❌ |
| Dates | start in `start_window` and duration within `duration_months` ✅; negotiable month or unstated ⚠️; far off ❌ |
| Location & mode | home area / remote (if open to it) ✅; other city in the home country ⚠️; abroad ✅ if open to it + ⚠️ visa/internship-agreement to-do, else ❌; "residents of region X only" ❌; a work authorization the candidate lacks ❌ |
| Languages | required level ≤ the candidate's ✅; one level above ⚠️; two levels or more ❌ |
| Education | matches the candidate's degree and level ✅; a higher completed degree required ❌ |
| Status | closed, filled, deadline passed ❌ |
| Legitimacy | fees asked, no real company, AI-trap text ❌ / flag |

Any ❌ → verdict NOT SUITABLE.

## 2. Score: rubric v2 (/100)
Start from the script's provisional parts, then refine with judgment:
| Dimension | Max | How |
|---|---|---|
| Must-have skills | 35 | coverage × 35, coverage = (strong + 0.5 × partial) / must-haves |
| Nice-to-have skills | 10 | same on nice-to-haves |
| Role / domain alignment | 15 | Ideal role 15 · acceptable 9 · not interested 3 |
| Level / seniority | 10 | exact match with the wanted contract and level 10 · close 6-9 · one step above 3 · far above 0 |
| Timing | 10 | start (6 in window / 4 unstated / 3 negotiable / 0 off) + duration (4 ok / 3 unstated / 1 off) |
| Location & mode | 10 | home/remote 10 · home country, city not stated 8 · other city 6 · abroad 6 (0 if not open to it) · residency elsewhere 0 |
| Languages | 5 | no gap 5 · one level 2 · more 0 |
| Opportunity quality | 5 | 2 + paid + hiring possibility + mentoring/known team (max 5), unpaid −1 |

Evidence levels for skills: **Strong** = used in an experience/project (cite it), **Partial** =
listed skill / certification / adjacent tech, **None** = no evidence. The script only sees exact
matches: upgrade to partial where the profile shows adjacent experience.

| Verdict | Rule |
|---|---|
| ✅ STRONG FIT | ≥ 75, no ❌ |
| 🟢 GOOD FIT | 60–74, no ❌ |
| 🟠 STRETCH | 45–59 |
| ❌ NOT SUITABLE | < 45 or any ❌ |

## 3. Write `output/<slug>/assessment_<slug>.md`
```markdown
# Assessment: <Company> – <Role>
**Verdict: <emoji> <VERDICT> (<score>/100)**, <date> · automatic estimate <x> → refined <score>

## Summary
2-3 sentences: should they apply, and why.

## Metrics dashboard
| Metric | Value |   <- contract/level, start·duration, location·mode, languages, experience
                       required, deadline (days left) · posted, stipend · perks, red flags,
                       tech skills detected, coverage auto vs refined

## Score (rubric v2)
| Dimension | Points | Why |

## Hard criteria
| Criterion | Offer says | Status | Comment |

## Requirements vs evidence
| Requirement | Must/Nice | Evidence in profile | Match |

## Strengths to put forward
## Gaps & how to handle them        <- honest fix for each (project idea, ask user, ignore)
## Red flags / questions to ask the recruiter

## ATS keywords (exact wording from the offer)
- Must-have: k1, k2, …
- Nice-to-have: …
- CV language: FR / EN

## CV test results                   <- filled in after the CV is built (ats_check output)
```
Keyword lines are parsed by `tools/ats_check.py`: keep the exact `- Must-have:` /
`- Nice-to-have:` format, comma-separated, words copied exactly as written in the offer.
8–15 must-haves, the terms an ATS/recruiter would search for.
