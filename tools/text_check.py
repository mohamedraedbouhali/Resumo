"""
text_check.py - language and punctuation check for everything written for the candidate: the CV
content JSON (profile, bullets, projects...) or a plain text (LinkedIn message, email, letter).

Usage:
    python tools/text_check.py output/<slug>                      # finds content_<slug>.json
    python tools/text_check.py --content cv.json [--json report.json]
    python tools/text_check.py --file message.txt [--lang fr]     # language auto-detected if omitted
    python tools/text_check.py --text "Bonjour Madame ..." [--lang fr]

Errors (must be fixed):
  punctuation   semicolons; a second sentence inside one CV line ("... solutions. At Acme ...");
                lowercase letter after a period; space before , . ) or after (; missing space
                after , . :; doubled punctuation; unbalanced ( ) « » " **; text starting lowercase
  capitals      a common word capitalized in the middle of a sentence ("in Data Science and
                Artificial Intelligence", "Terms of Reference", "Intelligence Artificielle",
                "Bonjour, Je"); the candidate's name written in lowercase ("dupont")
  language      a line or a word in the other language (French in an English CV, an English
                sentence in a French text); % typography (English "45%", French "45 %")
  profile       the CV profile is one simple sentence: name + what and where they study + what
                they are looking for. No internship, employer, project or metric in it.
Warnings: French space before : ? !, English space before : ? !, mixed apostrophes (' and ’),
profile missing a part or longer than 50 words.

Headline, section titles, skills, certifications, names of schools/companies/projects, letter
subject lines ("Subject: ...", "Objet : ...") and anything inside quotes or URLs are titles: only
their punctuation is checked, not their capitals.

Exit code: 0 if no error, 2 if errors, 1 if the input can't be read.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skills_taxonomy import normalize  # noqa: E402

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

ROOT = Path(__file__).resolve().parent.parent

# Words that take no capital in the middle of a sentence (normalized: lowercase, no accents).
# A capitalized word right after a proper noun ("Europe Procurement", "Acme University") is
# read as part of that name and not flagged. Extend these sets when a new case shows up.
COMMON = {
    # field / study / job vocabulary (EN)
    "artificial", "intelligence", "science", "sciences", "data", "engineering", "engineer", "engineers",
    "student", "students", "degree", "master", "master's", "masters", "bachelor", "bachelor's",
    "internship", "internships", "intern", "interns", "machine", "learning", "deep", "generative",
    "analytics", "analysis", "analyst", "business", "solution", "solutions", "platform", "terms",
    "reference", "procurement", "specialist", "management", "development", "developer", "computer",
    "vision", "natural", "language", "processing", "prompt", "research", "final", "year", "end", "study",
    "studies", "project", "projects", "team", "experience", "skills", "model", "models", "dashboard",
    "dashboards", "pipeline", "pipelines", "tools", "knowledge", "governance", "collection",
    "visualization", "architecture", "cloud",
    # function words (EN)
    "the", "and", "with", "for", "of", "to", "in", "on", "from", "by", "an", "as", "at", "is", "are",
    "was", "which", "that", "this", "we", "you", "my", "our", "your", "their",
    # field / study / job vocabulary (FR)
    "artificielle", "donnees", "ingenieur", "ingenieure", "ingenieurs", "eleve", "etudiant", "etudiante",
    "diplome", "stage", "stages", "stagiaire", "fin", "etudes", "annee", "derniere", "projet", "projets",
    "equipe", "achats", "termes", "appels", "appel", "offres", "offre", "plateforme", "analyse",
    "apprentissage", "automatique", "profond", "generatif", "gouvernance", "collecte", "visualisation",
    "tableau", "tableaux", "bord", "mastere", "recherche", "developpement", "gestion", "specialite",
    # function words (FR)
    "je", "nous", "vous", "il", "elle", "le", "la", "les", "de", "des", "du", "et", "pour", "avec", "en",
    "un", "une", "au", "aux", "dans", "sur", "par", "ce", "cette", "mon", "ma", "mes", "votre", "vos",
    "qui", "que",
}
# tokens that legitimately start with a lowercase letter
LOWER_OK = {"iOS", "iPhone", "iPad", "pH", "e.g.", "i.e.", "macOS", "npm", "pip", "x"}
ABBREV = {"e.g", "i.e", "etc", "vs", "cf", "approx", "no", "dr", "mr", "mrs", "ms", "st", "m", "inc", "ltd",
          "co", "jr", "sr", "p", "al", "fig", "min", "max", "nb"}

EN_STOP = {"the", "and", "with", "for", "of", "to", "from", "by", "which", "that", "this", "into", "using",
           "through", "while", "who", "his", "its", "their", "over", "was", "were", "is", "are", "be", "an"}
FR_STOP = {"le", "la", "les", "des", "du", "de", "et", "avec", "pour", "dans", "sur", "par", "une", "un", "au",
           "aux", "est", "sont", "qui", "que", "cette", "ses", "leur", "je", "vous", "nous", "votre", "mon", "mes"}
# French words that should never appear in an English text (ambiguous ones like "stage" left out)
FR_ONLY = {"eleve", "eleve-ingenieur", "ingenieur", "annee", "projet", "equipe", "avec", "et", "des", "du", "les",
           "donnees", "entreprise", "offres", "achats", "mois", "janvier", "fevrier", "chez", "stagiaire",
           "etudes", "derniere", "recherche", "d'etudes", "cahier", "charges"}
EN_ONLY = {"the", "and", "with", "which", "that", "this", "from", "using", "through", "while"}

FILE_EXT = {"txt", "js", "jsx", "ts", "tsx", "py", "md", "json", "csv", "pdf", "html", "css", "xml", "yaml", "yml",
            "sh", "exe", "ini", "cfg", "log", "png", "jpg", "svg", "docx", "xlsx", "pptx", "net", "ipynb", "env"}
MONTHS = (r"january|february|march|april|may|june|july|august|september|october|november|december|"
          r"janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre")
# Arabic month names, Maghreb (جانفي) and Mashriq (يناير), as normalize() writes them (no hamza)
AR_MONTHS = (r"جانفي|فيفري|مارس|افريل|ماي|جوان|جويلية|اوت|سبتمبر|اكتوبر|نوفمبر|ديسمبر|"
             r"يناير|فبراير|ابريل|مايو|يونيو|يوليو|اغسطس")
ARABIC_RX = re.compile(r"[\u0600-\u06FF]")

URL_RX = re.compile(r"(https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.]+|"
                    r"\b[\w-]+(?:\.[\w-]+)*\.(?:com|app|io|org|net|fr|tn|dev|ai|edu|gov|de|uk)\b(?:/\S*)?)")
QUOTE_RX = re.compile(r"«[^»]*»|“[^”]*”|\"[^\"]*\"")
WORD_RX = re.compile(r"[^\W\d_][\w'’]*")
SUBJECT_RX = re.compile(r"^(subject|objet|object|re)\s*:", re.I)  # a letter's subject line is a title


# ----------------------------------------------------------------- helpers --
def masked(text: str) -> str:
    """Same length as text, with URLs, emails and quoted titles replaced by '_'."""
    out = URL_RX.sub(lambda m: "_" * len(m.group(0)), text)
    return QUOTE_RX.sub(lambda m: m.group(0)[0] + "_" * (len(m.group(0)) - 2) + m.group(0)[-1], out)


def excerpt(text: str, start: int, end: int) -> str:
    a, b = max(0, start - 30), min(len(text), end + 30)
    return ("…" if a else "") + text[a:start] + "[" + text[start:end] + "]" + text[end:b] + ("…" if b < len(text) else "")


def sentence_starts(scan: str) -> set[int]:
    """Index of the first letter of every sentence: text start and after . ! ? (not abbreviations)."""
    starts = set()
    m = re.search(r"[^\W\d_]", scan)
    if m:
        starts.add(m.start())
    for m in re.finditer(r"[.!?]+\s+", scan):
        if is_abbrev(scan, m.start()):
            continue
        n = re.compile(r"[^\W\d_]").search(scan, m.end())
        if n and n.start() == m.end():
            starts.add(n.start())
    return starts


NAME_CONNECTORS = {"of", "for", "and", "de", "du", "des", "et"}


def in_name_with_connectors(words: list, i: int, starts: set[int]) -> bool:
    """True when words[i] continues a proper name joined by of/and/de... ("Institute of Science").

    Walk back over capitalized words and connectors; the name needs a capitalized word that is not
    common vocabulary and not a sentence start ("Institute", "Luxembourg"). Any other lowercase
    word ends the walk, so "in Data Science" and "analysis of Terms of Reference" stay errors.
    """
    j, crossed = i - 1, False
    while j >= 0:
        w = words[j].group(0)
        if normalize(w) in NAME_CONNECTORS and w.islower():
            crossed = True
        elif w[0].isupper():
            if crossed and normalize(w) not in COMMON and words[j].start() not in starts:
                return True
        else:
            return False
        j -= 1
    return False


def is_abbrev(scan: str, dot: int) -> bool:
    tok = re.search(r"([\w.]+)$", scan[:dot])
    if not tok:
        return False
    t = tok.group(1).lower().rstrip(".")
    return t in ABBREV or bool(re.fullmatch(r"[a-z]", t)) or bool(re.fullmatch(r"([a-z]\.)+[a-z]", t))


def detect_lang(text: str) -> str:
    letters = re.findall(r"[^\W\d_]", text)
    if letters and sum(bool(ARABIC_RX.match(c)) for c in letters) / len(letters) > 0.3:
        return "ar"
    toks = [normalize(w) for w in WORD_RX.findall(masked(text))]
    en = sum(t in EN_STOP for t in toks)
    fr = sum(t in FR_STOP for t in toks) + len(re.findall(r"\b[dljqn]['’]", normalize(text)))
    return "fr" if fr > en else "en"


# ------------------------------------------------------------------ checks --
class Checker:
    def __init__(self, lang: str, name: str):
        self.lang = lang
        self.name_parts = [p for p in re.split(r"\s+", name) if len(p) > 1]
        self.issues: list[dict] = []

    def add(self, sev, cat, where, msg, text="", span=None):
        ex = excerpt(text, *span) if span else (text[:90] + ("…" if len(text) > 90 else ""))
        self.issues.append({"severity": sev, "category": cat, "where": where, "message": msg, "excerpt": ex})

    # punctuation that applies to every field, titles included
    def punctuation(self, text: str, where: str):
        scan = masked(text)
        for m in re.finditer(r"[;؛]", scan):
            self.add("error", "punctuation", where, "semicolon: use a comma, 'and', or two lines", text, m.span())
        for m in re.finditer(r"(?<=\S)[ \t]+[,.،](?![\d.])|\([ \t]+|[ \t]+\)", scan):
            self.add("error", "punctuation", where, "space before , . ) or after (", text, m.span())
        for m in re.finditer(r"[,،](?=[^\W\d_])|(?<=[a-zà-ÿ])\.(?=[A-ZÀ-Ý][a-zà-ÿ])|(?<=[^\W\d_]):(?=[^\W\d_])", scan):
            self.add("error", "punctuation", where, "missing space after the punctuation mark", text, m.span())
        for m in re.finditer(r"(?<=[a-zà-ÿ]{2})\.([a-zà-ÿ]{3,})\b", scan):  # "stage.merci", not "robots.txt"
            if m.group(1) not in FILE_EXT:
                self.add("error", "punctuation", where, "missing space after the period", text, m.span())
        for m in re.finditer(r"(?<!\.)\.\.(?!\.)|[,:،]{2,}|[,،]\.|\.[,،]|!{2,}|[?؟]{2,}", scan):
            self.add("error", "punctuation", where, "doubled punctuation", text, m.span())
        for m in re.finditer(r"\S( {2,})\S", scan):
            self.add("error", "punctuation", where, "double space", text, m.span(1))
        for a, b, label in (("(", ")", "( )"), ("«", "»", "« »"), ("“", "”", "“ ”")):
            if scan.count(a) != scan.count(b) and text.count(a) != text.count(b):
                self.add("error", "punctuation", where, f"unbalanced {label}", text)
        if text.count('"') % 2:
            self.add("error", "punctuation", where, 'unbalanced "', text)
        if text.count("**") % 2:
            self.add("error", "punctuation", where, "unbalanced ** (bold marker)", text)
        if self.lang == "ar":
            for m in re.finditer(r"\d[  ]%", scan):
                self.add("error", "language", where, "Arabic: no space before % ('45%')", text, m.span())
            for m in re.finditer(r"(?<=\w)[  ]+[:؟!]", scan):
                self.add("warning", "punctuation", where, "Arabic: no space before : ؟ !", text, m.span())
        elif self.lang == "en":
            for m in re.finditer(r"\d[  ]%", scan):
                self.add("error", "language", where, "English: no space before % ('45%')", text, m.span())
            for m in re.finditer(r"(?<=\w)[  ]+[:?!]", scan):
                self.add("warning", "punctuation", where, "English: no space before : ? !", text, m.span())
        else:
            for m in re.finditer(r"\d%", scan):
                self.add("error", "language", where, "French: space before % ('45 %')", text, m.span())
            for m in re.finditer(r"(?<=[^\W\d_])[?!]|(?<=[^\W\d_]):(?=\s)", scan):
                self.add("warning", "punctuation", where, "French: space before : ? ! ('Objet : …')", text, m.span())
        if "'" in scan and "’" in scan:
            self.add("warning", "punctuation", where, "mixed apostrophes ' and ’: use one style", text)

    # sentences: capitals, sentence breaks, language (prose only)
    def prose(self, text: str, where: str, one_sentence: bool):
        text = text.replace("**", "")
        self.punctuation(text, where)
        scan = masked(text)
        starts = sentence_starts(scan)

        for m in re.finditer(r"[.!?؟]+\s+(?=\S)", scan):
            if is_abbrev(scan, m.start()):
                continue
            nxt = scan[m.end()]
            if one_sentence and (nxt.isalpha() or nxt.isdigit()):
                self.add("error", "punctuation", where,
                         "second sentence inside one line: keep one sentence (use a comma or 'and', or cut)",
                         text, (m.start(), m.end() + 1))
            elif nxt.isalpha() and nxt.islower():
                self.add("error", "punctuation", where, "lowercase letter after a period", text, (m.start(), m.end() + 1))

        if self.lang == "ar":
            # Arabic has no capital letters, and Latin names inside an Arabic text keep their own
            # spelling: only the name, the punctuation and the sentence breaks are checked
            for part in self.name_parts:
                for m in re.finditer(rf"(?<![\w@.]){re.escape(part)}(?![\w@])", scan, re.I):
                    if m.group(0).islower():
                        self.add("error", "capitals", where, f"write your name with a capital: '{part}'", text, m.span())
            return

        first = re.search(r"[^\W\d_][\w.'’]*", scan)
        if first and first.group(0)[0].islower() and first.group(0) not in LOWER_OK:
            self.add("error", "punctuation", where, "starts with a lowercase letter", text, first.span())

        words = list(WORD_RX.finditer(scan))
        for i, m in enumerate(words):
            w = m.group(0)
            if m.start() in starts or not w[0].isupper() or not re.search(r"[a-zà-ÿ]", w[1:] or "a"):
                continue
            if len(w) > 1 and any(c.isupper() for c in w[1:]):
                continue  # LLaMA, PyTorch, IBM: brand casing
            if normalize(w) not in COMMON:
                continue
            prev = words[i - 1] if i else None
            if prev and re.fullmatch(r"[ \t-]", scan[prev.end():m.start()] or "x") and prev.group(0)[0].isupper() \
                    and normalize(prev.group(0)) not in COMMON and prev.start() not in starts:
                continue  # part of a proper name: "Europe Procurement", "Acme University"
            if in_name_with_connectors(words, i, starts):
                continue  # "Institute of Science and Technology", "Institut de Recherche"
            self.add("error", "capitals", where,
                     f"'{w}' takes no capital in the middle of a sentence (write '{w.lower()}' unless it is part of a name)",
                     text, m.span())

        for part in self.name_parts:
            for m in re.finditer(rf"(?<![\w@.]){re.escape(part)}(?![\w@])", scan, re.I):
                if m.group(0).islower():
                    self.add("error", "capitals", where, f"write your name with a capital: '{part}'", text, m.span())

        toks = [(normalize(m.group(0)), m) for m in words]
        en = sum(t in EN_STOP for t, _ in toks)
        fr = sum(t in FR_STOP for t, _ in toks) + len(re.findall(r"\b[dljqn]['’]", normalize(scan)))
        if len(toks) >= 5 and self.lang == "en" and fr >= 2 and fr > en:
            self.add("error", "language", where, "this line reads as French in an English text", text)
        elif len(toks) >= 5 and self.lang == "fr" and en >= 2 and en > fr:
            self.add("error", "language", where, "this line reads as English in a French text", text)
        else:
            foreign, sev = (FR_ONLY, "error") if self.lang == "en" else (EN_ONLY, "warning")
            for t, m in toks:
                if t in foreign:
                    self.add(sev, "language", where,
                             f"{'French' if self.lang == 'en' else 'English'} word in a "
                             f"{'English' if self.lang == 'en' else 'French'} text: '{m.group(0)}'", text, m.span())


def profile_rule(c: Checker, content: dict, summary: str):
    """Profile = name + what/where they study + what they look for. Nothing else."""
    s = summary.replace("**", "")
    ns = normalize(s)
    where = "Profile"
    orgs = []
    for sec in content.get("sections", []):
        if sec.get("type") == "experience":
            for e in sec.get("entries", []):
                org = e.get("org", "")
                orgs += [x.strip() for x in re.split(r"[()]", org) if len(x.strip()) > 1]
    for org in dict.fromkeys(orgs):
        m = re.search(rf"(?<![\w-]){re.escape(normalize(org))}(?![\w-])", ns)
        if m:
            c.add("error", "profile", where, f"mentions a previous internship/employer ({org}): "
                  "keep the profile to your name, your studies and what you are looking for", s, m.span())
    m = re.search(r"\b(intern|interned|internships|stagiaire|stages|تربصات)\b", ns)
    if m:
        c.add("error", "profile", where, "mentions past internships: keep them in Experience", s, m.span())
    for sec in content.get("sections", []):
        if sec.get("type") == "projects":
            for p in sec.get("entries", []):
                pname = re.split(r"\s[–—-]\s", p.get("name", ""))[0].strip()
                m = re.search(rf"(?<![\w-]){re.escape(normalize(pname))}(?![\w-])", ns) if len(pname) > 2 else None
                if m:
                    c.add("error", "profile", where, f"mentions a project ({pname}): keep it in Projects", s, m.span())
    rest = re.sub(r"\b(19|20)\d{2}\b|\b\d+(\s?(?:[-–]|a|to|الى)\s?\d+)?[\s-]?(months?|mois|اشهر|شهرا|شهر)|"
                  r"bac\s?\+\s?\d|\b[abc][12]\b", "", ns)
    m = re.search(r"\d", rest)
    if m:
        c.add("error", "profile", where, "contains a metric: put numbers in Experience or Projects", s)

    name = content.get("name", "")
    if name and normalize(name) not in ns:
        c.add("warning", "profile", where, f"does not start with your name ({name})", s)
    edu = [e.get("org", "") for sec in content.get("sections", []) if sec.get("type") == "education"
           for e in sec.get("entries", [])]
    school = re.split(r"\s*\(", edu[0])[0].strip() if edu else ""
    if school and normalize(school) not in ns:
        c.add("warning", "profile", where, f"does not say where you study ({school})", s)
    if not re.search(r"\b(internship|stage|pfe|end-of-study|fin d'etudes|job|position|poste|alternance|apprenticeship|"
                     r"تربص|منصب|وظيفة|تكوين بالتداول)\b", ns) \
            or not re.search(rf"\b({MONTHS}|{AR_MONTHS})\b", ns):
        c.add("warning", "profile", where, "does not say what you are looking for (contract + start month)", s)
    n = len(s.split())
    if n > 50:
        c.add("warning", "profile", where, f"{n} words: keep it to one short sentence (≤ 50 words)", s)


def check_content(content: dict) -> Checker:
    lang = content.get("meta", {}).get("language", "en")
    c = Checker(lang, content.get("name", ""))
    c.punctuation(content.get("headline", ""), "Headline")
    for sec in content.get("sections", []):
        kind, title = sec.get("type"), sec.get("title", "")
        c.punctuation(title, f"Title '{title}'")
        if kind == "summary":
            c.prose(sec.get("text", ""), "Profile", one_sentence=True)
            profile_rule(c, content, sec.get("text", ""))
        elif kind == "text":
            c.prose(sec.get("text", ""), title, one_sentence=True)
        elif kind in ("experience", "projects", "education"):
            for e in sec.get("entries", []):
                label = e.get("org") or e.get("name", "?")
                for f in ("org", "name", "role", "location", "tech"):
                    if e.get(f):
                        c.punctuation(e[f], f"{title} > {label} > {f}")
                if e.get("text"):
                    c.prose(e["text"], f"{title} > {label}", one_sentence=True)
                for i, b in enumerate(e.get("bullets", []), 1):
                    c.prose(b, f"{title} > {label} > bullet {i}", one_sentence=True)
        elif kind == "skills":
            for g in sec.get("groups", []):  # the builder adds the "label:" colon itself
                c.punctuation(g.get("label", ""), f"{title} > {g.get('label', '')}")
                c.punctuation(g.get("items", ""), f"{title} > {g.get('label', '')}")
        elif kind == "list":
            for i, it in enumerate(sec.get("items", []), 1):
                c.punctuation(it, f"{title} > item {i}")
    return c


def check_text(text: str, lang: str | None, name: str) -> Checker:
    lines = [re.sub(r"^\s*(>\s?)?([-*]\s+)?", "", ln) for ln in text.splitlines()]
    c = Checker(lang or detect_lang(text), name)
    for i, ln in enumerate(lines, 1):
        if SUBJECT_RX.match(ln.strip()):
            c.punctuation(ln.strip(), f"line {i}")
        elif ln.strip():
            c.prose(ln.strip(), f"line {i}", one_sentence=False)
    return c


# ----------------------------------------------------------------- output --
def print_report(name: str, c: Checker) -> int:
    icon = {"error": "❌", "warning": "⚠️ "}
    errors = sum(i["severity"] == "error" for i in c.issues)
    warns = len(c.issues) - errors
    print(f"TEXT CHECK: {name}  (language: {c.lang})")
    for cat in ("punctuation", "capitals", "language", "profile"):
        e = sum(i["category"] == cat and i["severity"] == "error" for i in c.issues)
        w = sum(i["category"] == cat and i["severity"] == "warning" for i in c.issues)
        mark = "❌" if e else "⚠️ " if w else "✅"
        print(f"  {mark} {cat:<12} {e} error(s), {w} warning(s)")
    if c.issues:
        print()
    for i in sorted(c.issues, key=lambda x: x["severity"] != "error"):
        print(f"  {icon[i['severity']]} [{i['where']}] {i['message']}")
        if i["excerpt"]:
            print(f"       {i['excerpt']}")
    print(f"\n  RESULT: {errors} error(s), {warns} warning(s)  ({'clean' if not errors else 'fix the errors'})")
    return errors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?", type=Path, help="output/<slug> folder (finds content_*.json)")
    ap.add_argument("--content", type=Path, help="CV content JSON")
    ap.add_argument("--file", type=Path, help="plain-text message or letter")
    ap.add_argument("--text", help="text to check, inline")
    ap.add_argument("--lang", choices=["en", "fr", "ar"], help="language of a text (default: detected)")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)

    base = ROOT / "profile" / "base_cv_en.json"
    default_name = json.loads(base.read_text(encoding="utf-8")).get("name", "") if base.is_file() else ""
    if a.text is not None or a.file:
        if a.file and not a.file.is_file():
            print(f"File not found: {a.file}", file=sys.stderr)
            return 1
        text = a.text if a.text is not None else a.file.read_text(encoding="utf-8")
        c, label = check_text(text, a.lang, default_name), (a.file.name if a.file else "text")
    else:
        path = a.content or (next(iter(sorted(a.folder.glob("content_*.json"))), None) if a.folder else None)
        if not path or not Path(path).is_file():
            print("Nothing to check: pass output/<slug>, --content, --file or --text.", file=sys.stderr)
            return 1
        c, label = check_content(json.loads(Path(path).read_text(encoding="utf-8"))), Path(path).name

    errors = print_report(label, c)
    if a.json:
        a.json.write_text(json.dumps({"file": label, "language": c.lang, "errors": errors,
                                      "warnings": len(c.issues) - errors, "issues": c.issues},
                                     ensure_ascii=False, indent=2), encoding="utf-8")
    return 2 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
