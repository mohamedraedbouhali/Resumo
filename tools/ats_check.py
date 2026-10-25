"""
ats_check.py - read a CV PDF the way an ATS parser does and score it /100.

Usage:
    python tools/ats_check.py output/<slug>          # finds the PDF, content JSON, assessment keywords
    python tools/ats_check.py --pdf cv.pdf [--content content.json] [--must "a, b"] [--nice "c, d"]
                              [--base profile/base_cv_en.json] [--json report.json]

Checks (points):
  text extraction (15) - single-column reading order (10) - standard headings (10)
  contact details (10) - dates (5) - no images / fonts embedded (5)
  1 page + metadata + file name (5) - must-have keywords (25) - nice-to-have keywords (5)
  bullet quality (10): quantified results, action-verb starts, length
Also reports keyword coverage of the base CV vs the tailored CV (the "enhancement").

Exit code: 0 if score >= 85 and no FAIL, 2 otherwise.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skills_taxonomy import keyword_in, normalize  # noqa: E402

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    sys.exit("PyMuPDF is missing: pip install pymupdf")

ROOT = Path(__file__).resolve().parents[1]
HEADING_WORDS = ["profil", "profile", "summary", "resume", "about", "objective", "a propos", "experience",
                 "stages", "internships", "employment", "work history", "education", "formation", "parcours",
                 "academic", "skills", "competences", "projects", "projets", "certification", "certificat",
                 "languages", "langues", "awards", "distinctions", "publications", "volunteer", "benevolat",
                 "interests", "centres d'interet", "activities", "activites", "achievements", "realisations"]
# Arabic section titles, written the way normalize() writes them (no hamza, no short vowels)
HEADING_WORDS += ["الملف الشخصي", "نبذة", "الملخص", "الخبرة", "الخبرات", "التجارب", "التربصات", "التعليم",
                  "التكوين", "المؤهلات", "الدراسة", "المسار", "المهارات", "الكفاءات", "المشاريع", "الشهادات",
                  "اللغات", "الانشطة", "الجوائز", "الاهتمامات", "التطوع", "المنشورات", "الانجازات"]
WEAK_STARTS = ["participated", "participe", "contribue", "contributed", "helped", "aide", "assisted", "assiste",
               "worked", "travaille", "responsible", "responsable", "charge de", "in charge", "immersion",
               "took part", "various", "divers", "involved", "implique",
               "شاركت", "المشاركة", "مشاركة", "ساعدت", "المساعدة", "مساعدة", "ساهمت", "المساهمة", "مسؤول",
               "مكلف", "عملت", "العمل"]
EN_IRREGULAR = {"built", "led", "wrote", "ran", "drove", "made", "won", "took", "grew", "cut", "set", "began",
                "taught", "spoke", "brought", "chose", "found", "held", "kept", "lead", "build", "design",
                "develop", "create", "implement", "reduce", "improve", "deploy", "automate"}
FR_PREFIX_VERB = re.compile(r"^(mis|mise|pris|fait|conduit|construit|produit|reduit|conçu|concu|obtenu|"
                            r"cree|elabore|deploye|ecrit|dirige|lance|automatise|realise|optimise|developpe|"
                            r"concevoir|developper|mettre|realiser|piloter|pilote|integre|entraine|evalue|"
                            r"analyse|ameliore|renforce|accelere|structure|livre|coordonne|encadre|teste)\b")


# ------------------------------------------------------------------ input --
def strings(node, skip=("meta", "url", "contact")):
    if isinstance(node, str):
        yield node
    elif isinstance(node, list):
        for x in node:
            yield from strings(x, skip)
    elif isinstance(node, dict):
        for k, v in node.items():
            if k not in skip:
                yield from strings(v, skip)


def keywords_from_assessment(path: Path) -> tuple[list[str], list[str]]:
    text = path.read_text(encoding="utf-8")
    sect = text.split("## ATS keywords", 1)[-1]

    def grab(label):
        m = re.search(rf"{label}\s*:\s*(.+)", sect, re.I)
        return [k.strip(" .") for k in re.split(r"[,;]", m.group(1)) if k.strip(" .")] if m else []
    return grab(r"must[- ]have"), grab(r"nice[- ]to[- ]have")


def discover(folder: Path) -> dict:
    pick = lambda pat: next(iter(sorted(folder.glob(pat))), None)  # noqa: E731
    # the CV is <name>_<slug>.pdf; other PDFs in the folder (cover letter...) must not be scored
    cv = pick(f"*_{folder.name}.pdf")
    if not cv or re.search(r"letter|lettre", cv.name, re.I):
        cv = next((p for p in sorted(folder.glob("*.pdf")) if not re.search(r"letter|lettre", p.name, re.I)), None)
    return {"pdf": cv, "content": pick("content_*.json"), "assessment": pick("assessment_*.md")}


# ----------------------------------------------------------------- checks --
class Report:
    def __init__(self):
        self.rows: list[tuple[str, str, float, int, str]] = []
        self.fixes: list[str] = []

    def add(self, name, pts, maxp, detail, fix=None, fail_below=0.5):
        ratio = pts / maxp if maxp else 1
        status = "N/A" if maxp == 0 else "PASS" if ratio >= 0.999 else ("FAIL" if ratio < fail_below else "WARN")
        self.rows.append((name, status, round(pts, 1), maxp, detail))
        if fix and status in ("WARN", "FAIL"):
            self.fixes.append(fix)

    @property
    def score(self) -> int:
        """Percentage of the points that could be measured (keywords are N/A without a job)."""
        measured = sum(r[3] for r in self.rows)
        return round(100 * sum(r[2] for r in self.rows) / measured) if measured else 0


def check(pdf: Path, content: dict | None, must: list[str], nice: list[str], base: dict | None) -> dict:
    doc = fitz.open(str(pdf))
    raw = "\n".join(p.get_text("text") for p in doc)
    visual = "\n".join(p.get_text("text", sort=True) for p in doc)
    norm = normalize(raw)
    rep = Report()

    # 1. text extraction
    bad = raw.count("�") + len(re.findall(r"[-]", raw)) + raw.count("(cid:")
    ligs = len(re.findall(r"[ﬀ-ﬆ]", raw))
    pts = 15 if len(raw) > 800 and bad == 0 else (8 if len(raw) > 800 else 0)
    pts -= min(5, ligs)
    rep.add("Text extraction", max(pts, 0), 15,
            f"{len(raw):,} chars, {bad} broken glyphs, {ligs} ligatures",
            "Text is not cleanly extractable: avoid images of text / exotic fonts" if bad or len(raw) <= 800
            else "Ligature glyphs (ﬁ, ﬂ) can break keyword matching")

    # 2. reading order (single column): raw stream order == visual order
    rl = [l.strip() for l in raw.splitlines() if l.strip()]
    # compare word sequences: line grouping differs between modes, word order must not
    ratio = difflib.SequenceMatcher(None, raw.split(), visual.split(), autojunk=False).ratio()
    titles = [normalize(s.get("title", "")).strip() for s in (content or {}).get("sections", []) if s.get("title")]
    line_norm = [normalize(l).strip() for l in rl]
    pos = [line_norm.index(t) if t in line_norm else -1 for t in titles]  # headings are their own line
    in_order = all(p >= 0 for p in pos) and pos == sorted(pos)
    if (content or {}).get("meta", {}).get("language") == "ar" and in_order:
        ratio = 1.0  # right-to-left lines: the two extraction modes order words differently, not the parser
    rep.add("Reading order (1 column)", 10 * (0.6 * ratio + (0.4 if in_order or not titles else 0)), 10,
            f"raw vs visual order {ratio:.0%}" + (", sections in order" if in_order else
                                                  ", sections out of order" if titles else ""),
            "Use a single-column layout so parsers read sections in order")

    # 3. standard headings
    if titles:
        known = [t for t in titles if any(w in t for w in HEADING_WORDS)]
        unknown = [t for t in titles if t not in known]
        rep.add("Standard section headings", 10 * len(known) / len(titles), 10,
                f"{len(known)}/{len(titles)} recognised" + (f" (unknown: {', '.join(unknown)})" if unknown else ""),
                "Rename creative section titles to standard ones (Experience, Education, Skills...)")
    else:
        found = [w for w in ("experience", "education|formation", "skills|competences") if re.search(w, norm)]
        rep.add("Standard section headings", 10 * len(found) / 3, 10, f"{len(found)}/3 core sections found",
                "Add standard Experience / Education / Skills sections")

    # 4. contact details, near the top
    top = norm[:700]
    email = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", top)
    phone = re.search(r"\+?\d[\d\s().-]{7,}\d", top)
    linkedin = "linkedin.com/in/" in top
    rep.add("Contact details", 4 * bool(email) + 3 * bool(phone) + 3 * linkedin, 10,
            f"email {'✓' if email else '✗'}, phone {'✓' if phone else '✗'}, LinkedIn {'✓' if linkedin else '✗'}"
            " (in the first lines)", "Put email, phone and LinkedIn as plain text at the top (not in a header image)")

    # 5. dates
    entries = [e for s in (content or {}).get("sections", []) if s.get("type") in ("experience", "education")
               for e in s.get("entries", [])]
    if entries:
        dated = [e for e in entries if re.search(r"\b(19|20)\d{2}\b", e.get("dates", ""))]
        fmts = {re.sub(r"\d", "9", e.get("dates", "")).split("–")[0].strip() for e in dated}
        pts = 5 * len(dated) / len(entries) - (1 if len(fmts) > 2 else 0)
        rep.add("Dates", max(pts, 0), 5, f"{len(dated)}/{len(entries)} entries dated, {len(fmts)} format(s)",
                "Give every experience/education entry a date range in one consistent format")
    else:
        years = re.findall(r"\b(?:19|20)\d{2}\b", raw)
        rep.add("Dates", 5 if len(years) >= 4 else 2, 5, f"{len(years)} years found")

    # 6. images / fonts
    images = sum(len(p.get_images()) for p in doc)
    fonts = [f for p in doc for f in p.get_fonts()]
    not_emb = [f[3] for f in fonts if f[1] == "n/a"]
    rep.add("No images, fonts embedded", (3 if images == 0 else 0) + (2 if not not_emb else 0), 5,
            f"{images} image(s), {len(fonts)} font(s), {len(not_emb)} not embedded",
            "Remove images/icons/photos (ATS ignore them) and embed fonts")

    # 7. pages, metadata, file name
    meta = doc.metadata or {}
    name_ok = bool(re.fullmatch(r"[A-Za-z0-9_.-]+", pdf.name))
    name_parts = [normalize(w).strip() for w in re.split(r"[\s_-]+", (content or {}).get("name", "")) if len(w) > 1]
    file_norm = normalize(pdf.name.replace("_", " "))
    surname_ok = any(p and p in file_norm for p in name_parts) if name_parts else True
    if name_parts and not re.search(r"[a-z]", " ".join(name_parts)):
        surname_ok = True  # a name in Arabic letters cannot be in an ASCII file name
    pts = (2 if len(doc) == 1 else 0) + (1 if meta.get("title") and meta.get("author") else 0) + \
        (1 if name_ok else 0) + (1 if surname_ok else 0)
    page = doc[0]
    bottom = max((b[3] for b in page.get_text("blocks")), default=0)
    fill = bottom / (page.rect.height - 22)
    rep.add("1 page, metadata, file name", pts, 5,
            f"{len(doc)} page(s), {fill:.0%} filled, metadata {'✓' if meta.get('author') else '✗'}, "
            f"file name {'✓' if name_ok and surname_ok else 'has spaces/accents' if not name_ok else 'no surname'}",
            "Keep 1 page; name the file Firstname_LASTNAME_<target>.pdf (no spaces or accents)")

    # 8-9. keywords (literal, as most ATS match)
    def coverage(words, text):
        hit = [w for w in words if keyword_in(w, text)]
        return hit, [w for w in words if w not in hit]
    must_hit, must_miss = coverage(must, norm)
    nice_hit, nice_miss = coverage(nice, norm)
    if must:
        rep.add("Must-have keywords", 25 * len(must_hit) / len(must), 25,
                f"{len(must_hit)}/{len(must)} ({len(must_hit) / len(must):.0%})"
                + (f" missing: {', '.join(must_miss)}" if must_miss else ""),
                "Add missing must-have keywords in context (only if true)", fail_below=0.6)
    else:
        rep.add("Must-have keywords", 0, 0, "not measured: no job keywords (--must or assessment)")
    if nice:
        rep.add("Nice-to-have keywords", 5 * len(nice_hit) / len(nice), 5,
                f"{len(nice_hit)}/{len(nice)}" + (f" missing: {', '.join(nice_miss)}" if nice_miss else ""),
                fail_below=0)  # nice-to-have gaps never block
    else:
        rep.add("Nice-to-have keywords", 0, 0, "not measured")

    # 10. bullet quality
    bq = bullet_metrics(content) if content else None
    if bq and bq["count"]:
        pts = 4 * min(1, bq["quantified_ratio"] / 0.4) + 4 * bq["action_ratio"] + \
            2 * (1 - bq["too_long"] / bq["count"])
        rep.add("Bullet quality", pts, 10,
                f"{bq['count']} bullets, {bq['quantified_ratio']:.0%} quantified, {bq['action_ratio']:.0%} "
                f"action verbs, avg {bq['avg_words']:.0f} words",
                "Start bullets with a strong verb and add true numbers (%, volumes, time saved)")
    else:
        rep.add("Bullet quality", 5, 10, "no content JSON: not measured")

    result = {
        "pdf": str(pdf), "score": rep.score,
        "checks": [dict(zip(("check", "status", "points", "max", "detail"), r)) for r in rep.rows],
        "fixes": rep.fixes,
        "keywords": {"must_found": must_hit, "must_missing": must_miss,
                     "nice_found": nice_hit, "nice_missing": nice_miss},
        "bullets": bq,
    }
    if base and (must or nice):
        btext = normalize(" ".join(strings(base)))
        result["base_vs_tailored"] = {
            "must": [len(coverage(must, btext)[0]), len(must_hit), len(must)],
            "nice": [len(coverage(nice, btext)[0]), len(nice_hit), len(nice)],
        }
    return result


def bullet_metrics(content: dict) -> dict:
    bullets, texts = [], []
    for s in content.get("sections", []):
        if s.get("type") == "experience":
            for e in s.get("entries", []):
                bullets += e.get("bullets", [])
        if s.get("type") == "projects":
            for p in s.get("entries", []):
                bullets += p.get("bullets", [])
                texts += [p["text"]] if p.get("text") else []
    allb = bullets + texts

    def quantified(t):
        t = re.sub(r"ISO(/IEC)?\s?\d+|IEC\s?\d+|EX\d+|\b\d{1,2}/\d{1,2}/\d{4}\b|\b(19|20)\d{2}\b|CER/WER", "", t)
        return bool(re.search(r"\d|\b(hundreds|centaines|thousands|milliers|dizaines|dozens|millions?|"
                              r"مئات|الاف|عشرات|ملايين|مليون)\b", t, re.I))

    def first_words(t):
        return [w.strip(",;:.()") for w in normalize(t.replace("**", "")).split()[:2]]

    def action(t):
        w = first_words(t)
        if not w:
            return False
        s = " ".join(w)
        if any(s.startswith(x) for x in WEAK_STARTS):
            return False
        if content.get("meta", {}).get("language") == "ar" and re.match(r"[؀-ۿ]", w[0]):
            return True  # an Arabic verb ("طورت") or verbal noun ("تطوير") that is not a weak start
        return w[0].endswith("ed") or w[0] in EN_IRREGULAR or bool(FR_PREFIX_VERB.match(w[0])) or \
            bool(re.fullmatch(r"\w+(e|i|u|is|it)", w[0]) and len(w[0]) > 4 and content.get("meta", {}).get("language") == "fr")
    weak = [b for b in bullets if not action(b)]
    unquant = [b for b in allb if not quantified(b)]
    words = [len(b.replace("**", "").split()) for b in allb]
    return {
        "count": len(allb),
        "quantified_ratio": (len(allb) - len(unquant)) / len(allb) if allb else 0,
        "action_ratio": (len(bullets) - len(weak)) / len(bullets) if bullets else 1,
        "avg_words": sum(words) / len(words) if words else 0,
        "too_long": sum(w > 40 for w in words),
        "weak_starts": [b[:70] for b in weak],
        "not_quantified": [b[:70] for b in unquant],
    }


# ----------------------------------------------------------------- output --
def print_report(r: dict):
    icon = {"PASS": "✅", "WARN": "⚠️ ", "FAIL": "❌", "N/A": "➖"}
    print(f"ATS CHECK: {Path(r['pdf']).name}")
    for c in r["checks"]:
        print(f"  {icon[c['status']]} {c['check']:<28} {c['points']:>4}/{c['max']:<3} {c['detail']}")
    verdict = "ATS-ready" if r["score"] >= 85 and not any(c["status"] == "FAIL" for c in r["checks"]) \
        else "needs fixes"
    print(f"  SCORE: {r['score']}/100  ({verdict})")
    bt = r.get("base_vs_tailored")
    if bt:
        m, n = bt["must"], bt["nice"]
        pct = lambda a, t: f"{a / t:.0%}" if t else "-"  # noqa: E731
        print(f"\n  KEYWORD MATCH  base CV -> tailored CV:  must {pct(m[0], m[2])} -> {pct(m[1], m[2])}"
              f"   |   nice {pct(n[0], n[2])} -> {pct(n[1], n[2])}")
    b = r.get("bullets")
    if b and b["count"]:
        if b["weak_starts"]:
            print("\n  Weak bullet starts (use an action verb):")
            print("\n".join(f"    - {w}..." for w in b["weak_starts"]))
        if b["not_quantified"]:
            print("  Bullets without a number (ask the user for a real metric):")
            print("\n".join(f"    - {w}..." for w in b["not_quantified"]))
    if r["fixes"]:
        print("\n  Fixes:")
        print("\n".join(f"    - {f}" for f in dict.fromkeys(r["fixes"])))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?", type=Path, help="output/<slug> folder (auto-discovers files)")
    ap.add_argument("--pdf", type=Path)
    ap.add_argument("--content", type=Path)
    ap.add_argument("--must", default="")
    ap.add_argument("--nice", default="")
    ap.add_argument("--base", type=Path, help="base CV JSON to compare keyword coverage with")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)

    found = discover(a.folder) if a.folder else {}
    pdf = a.pdf or found.get("pdf")
    if not pdf or not Path(pdf).is_file():
        print("No PDF found. Build the CV first or pass --pdf.", file=sys.stderr)
        return 1
    content_path = a.content or found.get("content")
    content = json.loads(Path(content_path).read_text(encoding="utf-8")) if content_path else None
    must = [k.strip() for k in re.split(r"[,;]", a.must) if k.strip()]
    nice = [k.strip() for k in re.split(r"[,;]", a.nice) if k.strip()]
    if not must and found.get("assessment"):
        must, nice2 = keywords_from_assessment(found["assessment"])
        nice = nice or nice2
    base_path = a.base
    if not base_path and content:
        lang = content.get("meta", {}).get("language", "en")
        cand = ROOT / "profile" / f"base_cv_{lang}.json"
        base_path = cand if cand.is_file() and Path(content_path).resolve() != cand.resolve() else None
    base = json.loads(Path(base_path).read_text(encoding="utf-8")) if base_path else None

    r = check(Path(pdf), content, must, nice, base)
    print_report(r)
    if a.json:
        a.json.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = r["score"] >= 85 and not any(c["status"] == "FAIL" for c in r["checks"])
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
