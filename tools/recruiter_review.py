"""
recruiter_review.py - screen a CV the way a senior recruiter does: the human pass after the ATS.
Reads the content JSON (what cv_builder.py renders) and scores it /100.

Usage:
    python tools/recruiter_review.py output/<slug>                  # finds content_<slug>.json
    python tools/recruiter_review.py --content cv.json [--target "Data Analyst"] [--json report.json]

Checks (points):
  6-second scan (25)   target role echoed in the headline, profile length (one simple sentence),
                       proof (a number) in the top third, availability stated, quantified result
                       in the first entry
  bullet craft (25)    verb variety, length, bold density, no first person, past tense
  credibility (20)     cliches / buzzwords, vague quantifiers, skills backed by evidence,
                       "in progress" padding
  consistency (15)     one date format, reverse chronological order, typography, punctuation
  skills hygiene (15)  number of groups, items per group, duplicates, total size
Also lists what to verify by hand: leadership verbs (be ready to prove them), unbacked skills.
The judgment half (positioning, relevance, story) is done by the talent-acquisition skill.

Exit code: 0 if score >= 85 and no FAIL, 2 otherwise.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ats_check import Report  # noqa: E402  (same scoring rows as the ATS check)
from skills_taxonomy import keyword_in, normalize  # noqa: E402

CLICHES = {
    "en": ["passionate", "hard-working", "hardworking", "motivated", "dynamic", "results-driven",
           "results-oriented", "result-oriented", "detail-oriented", "team player", "self-starter", "self-driven",
           "go-getter", "rigorous", "proactive", "fast learner", "quick learner", "think outside the box",
           "synergy", "proven track record", "strong work ethic", "excellent communication", "guru", "ninja",
           "rockstar", "etc."],
    "fr": ["passionne", "motive", "dynamique", "rigoureux", "rigoureuse", "autonome", "serieux", "serieuse",
           "polyvalent", "polyvalente", "force de proposition", "esprit d'equipe", "bon relationnel",
           "sens du relationnel", "etc."],
    "ar": ["شغوف", "شغوفة", "متحمس", "متحمسة", "ديناميكي", "ديناميكية", "جدي", "جدية", "منضبط", "منضبطة",
           "طموح", "طموحة", "روح الفريق", "حس المسؤولية", "الخ"],
}
VAGUE = ["various", "several", "many", "numerous", "multiple", "a lot of", "lots of", "some",
         "plusieurs", "nombreux", "nombreuses", "divers", "diverses", "quelques", "multiples",
         "عدة", "العديد", "الكثير", "مختلف", "بعض"]
OVERCLAIM = ["led", "managed", "spearheaded", "architected", "headed", "supervised", "directed", "owned",
             "mentored", "dirige", "pilote", "encadre", "manage", "supervise", "اشرفت", "قدت", "ادرت", "ترأست"]
ROLE_STOP = {"intern", "internship", "stage", "stagiaire", "pfe", "junior", "senior", "end", "study", "fin",
             "etudes", "the", "and", "for", "with", "des", "les", "une", "pour", "avec", "h/f", "f/h", "m/f",
             "w/m/d", "self", "trainee", "alternance", "apprenti", "cdi", "cdd", "full", "time", "part"}
MONTHS = (r"jan(uary|vier)?|feb(ruary)?|fev(rier)?|mar(ch|s)?|apr(il)?|avr(il)?|may|mai|june?|juin|july?|"
          r"juil(let)?|aug(ust)?|aout|sep(t(ember|embre)?)?|oct(ober|obre)?|nov(ember|embre)?|dec(ember|embre)?|"
          r"spring|summer|autumn|fall|winter|printemps|ete|automne|hiver|"
          # Arabic, Maghreb (جانفي) and Mashriq (يناير) names, as normalize() writes them
          r"جانفي|فيفري|مارس|افريل|ماي|جوان|جويلية|اوت|سبتمبر|اكتوبر|نوفمبر|ديسمبر|"
          r"يناير|فبراير|ابريل|مايو|يونيو|يوليو|اغسطس")
AR_MONTH = {"جانفي": 1, "يناير": 1, "فيفري": 2, "فبراير": 2, "مارس": 3, "افريل": 4, "ابريل": 4, "ماي": 5, "مايو": 5,
            "جوان": 6, "يونيو": 6, "جويلية": 7, "يوليو": 7, "اوت": 8, "اغسطس": 8, "سبتمبر": 9, "اكتوبر": 10,
            "نوفمبر": 11, "ديسمبر": 12}
PRESENT = re.compile(r"present|aujourd'hui|now|current|en cours|ongoing|actuel|حاليا|الى الان|حتى الان|الان", re.I)


# ------------------------------------------------------------------ input --
def sections(content: dict, kind: str) -> list[dict]:
    return [s for s in content.get("sections", []) if s.get("type") == kind]


def bullets_of(content: dict) -> list[tuple[str, int, str]]:
    """(text, entry index, kind) for every experience bullet and project bullet."""
    out, idx = [], 0
    for s in content.get("sections", []):
        if s.get("type") in ("experience", "projects"):
            for e in s.get("entries", []):
                out += [(b, idx, "bullet") for b in e.get("bullets", [])]
                idx += 1
    return out


def project_texts(content: dict) -> list[str]:
    return [p["text"] for s in sections(content, "projects") for p in s.get("entries", []) if p.get("text")]


def summary_of(content: dict) -> str:
    return " ".join(s.get("text", "") for s in sections(content, "summary"))


def plain(t: str) -> str:
    return t.replace("**", "")


def words(t: str) -> list[str]:
    return plain(t).split()


def quantified(t: str) -> bool:
    t = re.sub(r"ISO(/IEC)?\s?\d+|IEC\s?\d+|EX\d+|\b\d{1,2}/\d{1,2}/\d{4}\b|\b(19|20)\d{2}\b|CER/WER|\b[ABC][12]\b",
               "", plain(t))
    return bool(re.search(r"\d|\b(hundreds|centaines|thousands|milliers|dozens|dizaines|millions?)\b", t, re.I))


def first_word(t: str) -> str:
    w = normalize(plain(t)).split()
    return w[0].strip(",;:.()") if w else ""


def date_key(part: str) -> int | None:
    """'15/05/2026' -> 202605, 'Jan 2025' -> 202501, '2024' -> 202400, 'Present' -> 999999."""
    if PRESENT.search(normalize(part)):
        return 999999
    m = re.search(r"\b(\d{1,2})/(\d{1,2})/((?:19|20)\d{2})\b", part)
    if m:
        return int(m.group(3)) * 100 + int(m.group(2))
    m = re.search(r"\b(\d{1,2})/((?:19|20)\d{2})\b", part)
    if m:
        return int(m.group(2)) * 100 + int(m.group(1))
    y = re.search(r"\b((?:19|20)\d{2})\b", part)
    if not y:
        return None
    mo = re.search(rf"\b({MONTHS})\b", normalize(part))
    order = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
    fr = {"fev": "feb", "avr": "apr", "mai": "may", "jui": "jun", "aou": "aug"}
    month = 0
    if mo and mo.group(1) in AR_MONTH:
        month = AR_MONTH[mo.group(1)]
    elif mo:
        k = mo.group(1)[:3]
        k = "jul" if mo.group(1).startswith("juil") else fr.get(k, k)
        month = order.index(k) + 1 if k in order else 0
    return int(y.group(1)) * 100 + month


def split_range(dates: str) -> tuple[str, str]:
    parts = re.split(r"\s+[–—-]\s+|\s*[–—]\s*", dates)
    return (parts[0], parts[-1]) if parts else ("", "")


def date_format(dates: str) -> str:
    start = split_range(dates)[0]
    sig = re.sub(rf"\b({MONTHS})\b", "M", normalize(start))
    return re.sub(r"\d", "9", sig).strip()


# ----------------------------------------------------------------- checks --
def check(content: dict, target: str | None) -> dict:
    lang = content.get("meta", {}).get("language", "en")
    rep = Report()
    notes: dict[str, list[str]] = {}
    headline = content.get("headline", "")
    summary = summary_of(content)
    bl = bullets_of(content)
    ptexts = project_texts(content)
    prose = [headline, summary] + [b for b, _, _ in bl] + ptexts
    prose_norm = normalize(plain(" ".join(prose)))

    # ---------------------------------------------------- 1. six-second scan (25)
    if target:
        sig = [w for w in re.split(r"[^\w/'-]+|/", normalize(target)) if len(w) >= 2 and w not in ROLE_STOP]
        stems = list(dict.fromkeys(w[:6] for w in sig))
        head_stems = {w[:6] for w in re.split(r"[^\w'-]+", normalize(headline)) if w}
        hits = [s for s in stems if s in head_stems]
        need = min(2, len(stems)) or 1
        rep.add("Headline echoes the role", 6 * min(1, len(hits) / need), 6,
                f"role words in headline: {len(hits)}/{len(stems)} ({', '.join(hits) or 'none'}) for '{target}'",
                "Put the target role's own words in the headline (what you are FOR this job)")
    else:
        rep.add("Headline echoes the role", 0, 0, "not measured: no target role (meta.target or --target)")

    n = len(words(summary))
    pts = 5 if 15 <= n <= 50 else 3 if 10 <= n <= 70 else 1 if n else 0
    rep.add("Summary length", pts, 5, f"{n} words (ideal 15-50: one simple sentence)",
            "Profile = one simple sentence: name + what and where you study + what you look for (contract, start)")

    exp = [e for s in sections(content, "experience") for e in s.get("entries", [])]
    first = exp[0].get("bullets", [])[:2] if exp else []
    top = headline + " " + summary
    proof = quantified(re.sub(r"\b\d+[\s-]?(months?|mois|أشهر|شهرًا|شهرا|شهر)\b", "", top)) or any(quantified(b) for b in first)
    rep.add("Proof in the top third", 5 if proof else 0, 5,
            "a number in the headline or the top entry's first bullets" if proof
            else "no number in the headline or the top entry's first bullets",
            "Lead the top experience entry with your strongest true number (the profile stays simple)")

    tn = normalize(plain(top))
    start = bool(re.search(rf"\b({MONTHS})\b[^.]{{0,25}}\b20\d{{2}}\b|\bfrom 20\d{{2}}\b|\ba partir de\b|"
                           r"\bavailable\b|\bdisponible\b|\bimmediately\b|\bimmediatement\b|\bابتداء من\b|"
                           r"\bيمكنني الالتحاق\b|\bفورا\b", tn))
    duration = bool(re.search(r"\b\d+[ -]?(months?|mois|اشهر|شهرا|شهر)\b|\bsix[ -]months?\b|\bsix mois\b", tn))
    rep.add("Availability stated", 3 * start + 2 * duration, 5,
            f"start {'✓' if start else '✗'}, duration {'✓' if duration else '✗'} (in headline/summary)",
            "State start date + duration in the summary: dates are the #1 knockout for internships")

    rep.add("First entry shows a result", 4 if any(quantified(b) for b in first) else 0, 4,
            "a number in the first 2 bullets of the top entry" if any(quantified(b) for b in first)
            else "no number in the first 2 bullets of the top entry",
            "Lead the top entry with its most measurable bullet")

    # ----------------------------------------------------- 2. bullet craft (25)
    verbs = [first_word(b) for b, _, _ in bl]
    overall = {v: c for v, c in Counter(verbs).items() if v and c > 2}
    per_entry = Counter((i, first_word(b)) for b, i, _ in bl)
    dup_entry = sorted({v for (i, v), c in per_entry.items() if c > 1 and v})
    issues = len(overall) + len(dup_entry)
    rep.add("Verb variety", max(0, 7 - 2 * issues), 7,
            f"{len(set(verbs))} distinct openers / {len(verbs)} bullets"
            + (f"; used >2x: {', '.join(f'{v} ({c})' for v, c in overall.items())}" if overall else "")
            + (f"; repeated in one entry: {', '.join(dup_entry)}" if dup_entry else ""),
            "Vary the opening verbs (a repeated verb reads like a template)")

    lengths = [(len(words(b)), b) for b, _, _ in bl] + [(len(words(t)) - 15, t) for t in ptexts]
    long_ = [b for w, b in lengths if w > 38]
    short = [b for b, _, _ in bl if len(words(b)) < 8]
    if long_:
        notes["Too long (> 2 lines: split or cut)"] = [plain(b)[:80] for b in long_]
    if short:
        notes["Too thin (< 8 words: add scope, how or result)"] = [plain(b) for b in short]
    total = len(lengths) or 1
    rep.add("Bullet length", 7 * (1 - (len(long_) + len(short)) / total), 7,
            f"{len(bl)} bullets avg {sum(len(words(b)) for b, _, _ in bl) / (len(bl) or 1):.0f} words, "
            f"{len(long_)} too long, {len(short)} too thin",
            "Keep bullets to 12-35 words (max 2 lines), project paragraphs to ~50")

    bold_per = [p.count("**") // 2 for p in prose[1:]]
    over = sum(c > 1 for c in bold_per)
    total_bold = sum(bold_per)
    pts = 4 - 2 * over - (2 if total_bold > 12 else 0)
    rep.add("Bold used sparingly", max(0, pts), 4,
            f"{total_bold} bold items, {over} text(s) with >1",
            "Max 1 bold per bullet, ~6-10 on the page: bold that is everywhere guides nowhere")

    # Arabic CVs use first-person verbs ("طورت", "أبحث"): only the pronoun "أنا" counts
    fp = (r"(?<![\w.])(i|my|me|myself)(?![\w.])|(?<![\w.])i'(m|ve|d|ll)\b" if lang == "en"
          else r"(?<![\w.])(انا)(?![\w.])" if lang == "ar"
          else r"(?<![\w.])(je|mon|ma|mes|moi)(?![\w.])|(?<![\w.])j'")
    fp_hits = [m.group(0) for m in re.finditer(fp, prose_norm)]
    rep.add("No first person", 4 if not fp_hits else 2, 4,
            f"{len(fp_hits)} first-person word(s)" + (f": {', '.join(sorted(set(fp_hits)))}" if fp_hits else ""),
            "Drop 'I/my' ('je/mon'): CVs use implied first person")

    bad_tense = []
    if lang == "en":
        idx = 0
        for s in content.get("sections", []):
            if s.get("type") not in ("experience", "projects"):
                continue
            for e in s.get("entries", []):
                done = s["type"] == "experience" and not PRESENT.search(normalize(e.get("dates", "")))
                for b in e.get("bullets", []):
                    w = first_word(b)
                    if done and (w.endswith("ing") or (w.endswith("s") and not w.endswith(("ss", "us", "is", "ics"))
                                                        and len(w) > 4)):
                        bad_tense.append(plain(b)[:70])
                idx += 1
    rep.add("Past tense for past roles", 3 if not bad_tense else 1, 3,
            f"{len(bad_tense)} bullet(s) in present/-ing form for finished roles",
            "Finished roles: past tense (Built, Reduced); current role: present tense")
    if bad_tense:
        notes["Tense"] = bad_tense

    # ------------------------------------------------------- 3. credibility (20)
    found = [c for c in CLICHES.get(lang, CLICHES["en"]) if keyword_in(c, prose_norm)]
    rep.add("No cliches / buzzwords", max(0, 8 - 2 * len(found)), 8,
            f"{len(found)} found" + (f": {', '.join(found)}" if found else ""),
            "Replace adjectives about yourself with evidence (show 'rigorous', don't say it)")

    vague = [v for v in VAGUE if keyword_in(v, normalize(plain(" ".join([b for b, _, _ in bl] + ptexts))))]
    rep.add("No vague quantifiers", max(0, 3 - len(vague)), 3,
            f"{len(vague)} found" + (f": {', '.join(vague)}" if vague else ""),
            "Replace 'several/various/many' with the real number, or cut the word")

    evidence = normalize(plain(" ".join(prose + [p.get("tech", "") for s in sections(content, "projects")
                                                 for p in s.get("entries", [])]
                                         + [i for s in sections(content, "list") for i in s.get("items", [])])))
    items, unbacked = [], []
    for s in sections(content, "skills"):
        for g in s.get("groups", []):
            if normalize(g.get("label", "")).strip() in ("languages", "langues", "spoken languages", "اللغات", "لغات"):
                continue
            for it in [x.strip() for x in re.split(r",(?![^()]*\))", g.get("items", "")) if x.strip()]:
                name = re.sub(r"\(.*?\)", "", it).strip()
                items.append(name)
                if not any(keyword_in(p.strip(), evidence) for p in re.split(r"/", name) if p.strip()):
                    unbacked.append(name)
    backed = 1 - len(unbacked) / len(items) if items else 1
    rep.add("Skills backed by evidence", 6 * min(1, backed / 0.45), 6,
            f"{backed:.0%} of {len(items)} listed skills appear in a bullet/project/summary",
            "Each key skill should also appear in a bullet: listed-only skills get probed or ignored")
    if unbacked:
        notes["Listed but not shown in any bullet (be ready to prove them, or move proof into a bullet)"] = \
            [", ".join(unbacked[:25]) + (" ..." if len(unbacked) > 25 else "")]

    prog = [i for s in sections(content, "list") for i in s.get("items", [])
            if re.search(r"in progress|en cours|ongoing|preparing|en preparation", normalize(i))]
    n_prog = sum(1 + len(re.findall(r",|·| and | et ", re.sub(r"\(in progress\)|\(en cours\)", "", i)))
                 for i in prog)
    rep.add("Few 'in progress' items", 3 if n_prog <= 2 else 2 if n_prog == 3 else 0, 3,
            f"{n_prog} certification(s) in progress",
            "Keep 1-2 in-progress certifications, the most relevant: a long list reads as padding", fail_below=0)

    claims = [plain(b)[:70] for b, _, _ in bl if first_word(b) in OVERCLAIM]
    if claims:
        notes["Leadership verbs: make sure each is literally true (interviewers probe them)"] = claims

    # ------------------------------------------------------- 4. consistency (15)
    fmts = {date_format(e.get("dates", "")) for e in exp if e.get("dates")}
    rep.add("One date format", 4 if len(fmts) <= 1 else 2 if len(fmts) == 2 else 0, 4,
            f"{len(fmts)} format(s) in Experience: {', '.join(sorted(fmts)) or '-'}",
            "Use one date format for all experience entries")

    order_bad = []
    for kind in ("experience", "education"):
        for s in sections(content, kind):
            keys = [(date_key(split_range(e.get("dates", ""))[1]) or 0, date_key(split_range(e.get("dates", ""))[0]) or 0,
                     e.get("org", "")) for e in s.get("entries", [])]
            for a, b in zip(keys, keys[1:]):
                if (a[0], a[1]) < (b[0], b[1]):
                    order_bad.append(f"{a[2]} before {b[2]} ({kind})")
    rep.add("Reverse chronological", 5 if not order_bad else 0, 5,
            "newest first" if not order_bad else "out of order: " + "; ".join(order_bad),
            "List entries newest first (recruiters read the top entry as 'current level')", fail_below=0.5)

    text_all = " ".join(prose + [i for s in sections(content, "list") for i in s.get("items", [])])
    typo = []
    if lang == "en" and re.search(r"\d\s%", text_all):
        typo.append("'45 %' -> '45%' (English: no space)")
    if lang == "ar" and re.search(r"\d\s%", text_all):
        typo.append("'45 %' -> '45%' (Arabic: no space)")
    if lang == "fr" and re.search(r"\d%", text_all):
        typo.append("'45%' -> '45 %' (French: space before %)")
    if re.search(r"\S {2,}\S", text_all):
        typo.append("double spaces")
    if lang == "en" and re.search(r"\w\s[,;](?!\d)", text_all):
        typo.append("space before , or ; (English)")
    rep.add("Typography", max(0, 3 - len(typo)), 3, "clean" if not typo else "; ".join(typo),
            "Fix typography: small errors read as carelessness to a recruiter", fail_below=0)

    ends = [plain(b).rstrip().endswith(".") for b, _, _ in bl]
    mixed = 0 < sum(ends) < len(ends)
    rep.add("Bullet punctuation consistent", 3 if not mixed else 1, 3,
            f"{sum(ends)}/{len(ends)} bullets end with a period",
            "End all bullets the same way (all with a period, or none)")

    # ---------------------------------------------------- 5. skills hygiene (15)
    groups = [g for s in sections(content, "skills") for g in s.get("groups", [])]
    rep.add("Skill groups", 4 if 2 <= len(groups) <= 7 else 2, 4, f"{len(groups)} group(s) (ideal 3-7)",
            "Use 3-7 skill groups named after the offer's own categories")
    soup = []
    for g in groups:
        k = len([x for x in re.split(r",(?![^()]*\))", g.get("items", "")) if x.strip()])
        if k > 14:
            soup.append(f"{g.get('label', '?')} ({k})")
    rep.add("Items per group <= 14", max(0, 5 - 2 * len(soup)), 5,
            "ok" if not soup else "skills soup: " + ", ".join(soup),
            "Trim long groups to the 8-14 items that matter for this offer, best first")
    norm_items = [normalize(i).strip() for i in items]
    dups = sorted({i for i, c in Counter(norm_items).items() if c > 1})
    rep.add("No duplicate skills", max(0, 3 - len(dups)), 3,
            "none" if not dups else "duplicated: " + ", ".join(dups), "List each skill once")
    rep.add("Total skills <= 65", 3 if len(items) <= 65 else 1, 3, f"{len(items)} skills listed",
            "Fewer, sharper skills: a recruiter scans the first 3-4 of each group")

    return {"score": rep.score,
            "checks": [dict(zip(("check", "status", "points", "max", "detail"), r)) for r in rep.rows],
            "fixes": list(dict.fromkeys(rep.fixes)), "notes": notes}


# ----------------------------------------------------------------- output --
def print_report(name: str, r: dict):
    icon = {"PASS": "✅", "WARN": "⚠️ ", "FAIL": "❌", "N/A": "➖"}
    print(f"RECRUITER REVIEW: {name}")
    for c in r["checks"]:
        print(f"  {icon[c['status']]} {c['check']:<30} {c['points']:>4}/{c['max']:<2} {c['detail']}")
    ok = r["score"] >= 85 and not any(c["status"] == "FAIL" for c in r["checks"])
    print(f"  SCORE: {r['score']}/100  ({'recruiter-ready' if ok else 'needs fixes'})")
    for title, lines in r["notes"].items():
        print(f"\n  {title}:")
        print("\n".join(f"    - {ln}" for ln in lines))
    if r["fixes"]:
        print("\n  Fixes:")
        print("\n".join(f"    - {f}" for f in r["fixes"]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?", type=Path, help="output/<slug> folder (finds content_*.json)")
    ap.add_argument("--content", type=Path)
    ap.add_argument("--target", help="target role (default: meta.target after the dash)")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)

    path = a.content or (next(iter(sorted(a.folder.glob("content_*.json"))), None) if a.folder else None)
    if not path or not Path(path).is_file():
        print("No content JSON found: pass output/<slug> or --content.", file=sys.stderr)
        return 1
    content = json.loads(Path(path).read_text(encoding="utf-8"))
    target = a.target
    if not target:
        t = content.get("meta", {}).get("target", "")
        is_base = re.search(r"\bbase\b|copy of|copie de", t, re.I)
        target = re.split(r"\s[–—-]\s", t, maxsplit=1)[1] if re.search(r"\s[–—-]\s", t) and not is_base else None

    r = check(content, target)
    print_report(Path(path).name, r)
    if a.json:
        a.json.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = r["score"] >= 85 and not any(c["status"] == "FAIL" for c in r["checks"])
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
