"""Script mode (AI_PROVIDER=script): everything the AI model did, done by rules. No key, no model,
nothing leaves the computer, and an application takes seconds.

Each function returns the same JSON shape as the matching prompt in prompts.py, so the pipeline
cleans, tests and saves the result exactly like a model's answer:

  assess()     fit verdict          <- offer_metrics.py measurements + evidence found in the CVs
  write()      tailored CV + letter <- the base CV's own sentences, selected, reordered and trimmed to
                                       one page, a one-sentence profile and a you / me / us letter
                                       built from templates filled with the CV's strongest proofs
  fix_cv(), fix_letter(), fix_text()  <- mechanical fixes of what text_check.py reports
  feedback()   recruiter feedback   <- ats_check.py + recruiter_review.py results and the assessment

What it guarantees: it never writes a fact that is not in the profile (it only copies, selects,
reorders, cuts and fills templates). What it cannot do: reword a weak bullet or tell a better story
than the CV already tells. A well-written base CV gives a well-written tailored CV.
"""

from __future__ import annotations

import copy
import datetime as dt
import re
import tempfile
from collections import Counter
from pathlib import Path

from . import paths  # noqa: F401  (makes tools/ importable)
from .ui_text import comma, evidence as ev_text, join as ui_join, months as months_text, pct, tr, val

import ats_check  # noqa: E402
import cv_builder  # noqa: E402
import offer_metrics  # noqa: E402
import recruiter_review  # noqa: E402
import text_check  # noqa: E402
from skills_taxonomy import PATTERNS, find_skills, keyword_in, normalize  # noqa: E402

VERSION = "rules v1"
MONTHS = {"en": ["January", "February", "March", "April", "May", "June", "July", "August", "September",
                 "October", "November", "December"],
          "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
                 "novembre", "décembre"],
          # Tunisian / Maghreb month names (also what the interface shows in Arabic)
          "ar": ["جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان", "جويلية", "أوت", "سبتمبر", "أكتوبر", "نوفمبر",
                 "ديسمبر"]}
KIND = {"en": {"pfe": "end-of-study internship", "internship": "internship", "alternance": "work-study apprenticeship",
               "job": "position"},
        "fr": {"pfe": "stage de fin d'études", "internship": "stage", "alternance": "contrat en alternance",
               "job": "poste"},
        "ar": {"pfe": "تربص ختم الدروس", "internship": "تربص", "alternance": "تكوين بالتداول", "job": "منصب"}}
TITLES = {"en": {"summary": "Profile", "skills": "Skills"}, "fr": {"summary": "Profil", "skills": "Compétences"},
          "ar": {"summary": "الملف الشخصي", "skills": "المهارات"}}
LANGUAGE_GROUPS = ("languages", "langues", "spoken languages", "langues parlees") + tuple(
    normalize(x) for x in ("اللغات", "لغات", "اللغات المحكية"))
KEY_SKILLS = {"en": "Key skills", "fr": "Compétences clés", "ar": "المهارات الأساسية"}
ARABIC_RX = re.compile(r"[\u0600-\u06FF]")

CONTRACT_RX = re.compile(
    r"\b(intern(ship)?s?|stages?|stagiaires?|pfe|end[- ]of[- ]stud(y|ies)|fin d['’]?[ée]tudes?|alternan(ce|t|te)s?|"
    r"apprenti(e|ce|ssage)?s?|work[- ]study|cdi|cdd|trainee|graduate program(me)?|freelance|full[- ]time|part[- ]time|"
    r"temps (plein|partiel)|تربص|متربصة?|ختم الدروس|تكوين بالتداول)\b", re.I)
ROLE_WORDS = re.compile(
    r"\b(intern(ship)?|engineer|developer|analyst|scientist|consultant|manager|designer|architect|specialist|"
    r"assistant|officer|technician|administrator|lead|devops|data|product|marketing|sales|accountant|auditor|"
    r"researcher|stage|stagiaire|ing[ée]nieur|d[ée]veloppeu(r|se)|analyste|charg[ée]e?|chef|responsable|"
    r"alternan(ce|t)|apprenti|technicien|comptable|auditeur|chercheu(r|se)|business|software|cloud|ai|ml|"
    r"machine learning|web|full[- ]?stack|back[- ]?end|front[- ]?end|mobile|security|s[ée]curit[ée])\b", re.I)
ROLE_VOCAB = {
    "software", "developer", "developers", "consultant", "manager", "designer", "architect", "scientist",
    "specialist", "assistant", "officer", "technician", "administrator", "product", "marketing", "sales",
    "financial", "finance", "junior", "senior", "lead", "full", "stack", "back", "front", "web", "mobile",
    "security", "network", "networks", "systems", "system", "operations", "quality", "test", "tester",
    "support", "digital", "program", "programme", "apprentice", "trainee", "graduate", "embedded", "applied",
    "information", "technology", "technologies", "application", "applications", "infrastructure", "reliability",
    "site", "integration", "automation", "insights", "intelligence", "strategy", "operational", "operation",
    "risk", "audit", "auditor", "accountant", "controller", "engineering", "scientific", "researcher",
    "ingenieur", "developpeur", "developpeuse", "charge", "chargee", "chef", "responsable", "analyste",
    "alternant", "alternante", "conseil", "consultante", "commercial", "commerciale", "comptable", "technicien",
    "technicienne", "logiciel", "reseau", "reseaux", "securite", "informatique", "systemes", "projet",
    "assistante", "chercheur", "chercheuse", "auditeur", "auditrice", "controleur", "affaires", "ingenierie",
}
SMALL = {"de", "du", "des", "en", "in", "of", "for", "pour", "as", "a", "an", "the", "le", "la", "les", "et", "and"}
NOT_COMPANY = {
    "we", "our", "the", "you", "your", "this", "nous", "vous", "notre", "votre", "le", "la", "les", "un", "une",
    "linkedin", "indeed", "welcome", "glassdoor", "job", "jobs", "offre", "offer", "stage", "internship", "data",
    "team", "equipe", "apply", "postuler", "english", "french", "anglais", "francais", "remote", "hybrid",
    "full", "about", "description", "missions", "profile", "profil", "requirements", "benefits", "avantages",
    "europe", "monday", "today", "company", "entreprise", "us", "them", "it", "they", "our team", "we are",
}
NOT_COMPANY |= {normalize(m) for lang in MONTHS.values() for m in lang}
NOT_COMPANY |= set(offer_metrics.TN_CITIES) | set(offer_metrics.ABROAD) | set(offer_metrics.COUNTRY_KEYS)


# ================================================================ helpers ====
def _s(v) -> str:
    return str(v).strip() if v is not None else ""


def plain(t: str) -> str:
    return _s(t).replace("**", "")


def place(text: str) -> str:
    """'lyon, villeurbanne' -> 'Lyon, Villeurbanne' (the offer reader stores city names in lowercase)."""
    t = _s(text)
    if not t.islower() or normalize(t) in ("not stated", "unknown"):
        return t
    return ", ".join(" ".join(w[:1].upper() + w[1:] for w in part.split()) for part in t.split(", "))


def month_label(ym: str | None, lang: str) -> str:
    m = re.fullmatch(r"(\d{4})-(\d{2})", ym or "")
    if not m or not 1 <= int(m.group(2)) <= 12:
        return ""
    return f"{MONTHS[lang][int(m.group(2)) - 1]} {m.group(1)}"


def join_list(items: list[str], lang: str) -> str:
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    if lang == "ar":  # "و" sticks to an Arabic word, a space keeps a Latin keyword readable ("و Docker")
        last = items[-1]
        return "، ".join(items[:-1]) + (" و" if ARABIC_RX.match(last) else " و ") + last
    return ", ".join(items[:-1]) + (" et " if lang == "fr" else " and ") + items[-1]


def ar_months(n: int) -> str:
    """Arabic number agreement: 1 شهر, 2 شهرين, 3-10 أشهر, 11+ شهرًا."""
    return "شهر واحد" if n == 1 else "شهرين" if n == 2 else f"{n} أشهر" if n <= 10 else f"{n} شهرًا"


def article(word: str) -> str:
    return "an" if re.match(r"[aeio]", word.strip().lower()) else "a"


def is_brand(word: str) -> bool:
    """NLP, PyTorch, iOS, Python: words that keep their capitals."""
    if len(word) > 1 and (word.isupper() or any(c.isupper() for c in word[1:])):
        return True
    return bool(find_skills(word)) and not normalize(word) in text_check.COMMON


def soft(text: str) -> str:
    """Lowercase the generic words of a job title or a degree for use inside a sentence
    ("Data Engineer" -> "data engineer"), keeping acronyms, tools and names."""
    def low(m):
        w = m.group(0)
        n = normalize(w)
        if w[0].isupper() and not is_brand(w) and (n in text_check.COMMON or n in ROLE_VOCAB):
            return w.lower()
        return w
    return re.sub(r"[^\W\d_][\w'’]*", low, _s(text))


VOWEL = "aeiouyàâäéèêëîïôöùûüAEIOUYÀÂÄÉÈÊËÎÏÔÖÙÛÜ"


def fr_elide(text: str) -> str:
    """French elision: 'que assistant' -> "qu'assistant", 'de ingénieur' -> "d'ingénieur",
    'à ENSI' -> "à l'ENSI" (an acronym starting with a vowel takes the article)."""
    t = re.sub(rf"\b(qu|d|l|j|n|s|m|t)e\s+(?=[{VOWEL}])", lambda m: m.group(1) + "’", text)
    t = re.sub(rf"\b(Qu|D|L|J|N|S|M|T)e\s+(?=[{VOWEL}])", lambda m: m.group(1) + "’", t)
    t = re.sub(rf"\bla\s+(?=[{VOWEL}][a-zà-ÿ])", "l’", t)
    t = re.sub(rf"\b([àÀ]|de)\s+(?=[AEIOUY][A-Z]{{1,6}}\b)", lambda m: ("d’" if m.group(1) == "de" else m.group(1) + " l’"), t)
    t = re.sub(r"d’l’", "de l’", t)
    return t


def lower_first(text: str) -> str:
    t = _s(text)
    m = re.match(r"[^\W\d_][\w'’]*", t)
    if not m or is_brand(m.group(0)):
        return t
    w = m.group(0)
    if w[1:].islower() or len(w) == 1:
        return w[0].lower() + t[1:]
    return t


def upper_first(text: str) -> str:
    t = _s(text)
    return t[:1].upper() + t[1:] if t else t


def quantified(text: str) -> bool:
    return recruiter_review.quantified(text)


def sentences(text: str) -> list[str]:
    """Split a text into sentences (abbreviations such as e.g. and numbers such as 4.2 are kept)."""
    t = _s(text)
    scan = text_check.masked(t)
    cuts, prev, out = [], 0, []
    for m in re.finditer(r"[.!?؟]+\s+(?=[\"“«(]?[A-ZÀ-Ý0-9\u0621-\u064A])", scan):
        if not text_check.is_abbrev(scan, m.start()):
            cuts.append(m.end())
    for c in cuts:
        out.append(t[prev:c].strip())
        prev = c
    out.append(t[prev:].strip())
    return [p for p in out if p]


def date_sort(entries: list[dict]) -> list[dict]:
    """Newest first (end date, then start date), stable for entries without dates."""
    def key(e):
        start, end = recruiter_review.split_range(e.get("dates", ""))
        return (recruiter_review.date_key(end) or 0, recruiter_review.date_key(start) or 0)
    if not entries or not all(key(e) != (0, 0) for e in entries):
        return entries
    return sorted(entries, key=key, reverse=True)


def canon_of(keyword: str) -> str | None:
    found = find_skills(keyword)
    return next(iter(found), None)


def has_kw(keyword: str, text: str, canon: str | None = None) -> bool:
    """The keyword (or the same skill under another alias) appears in the text."""
    if canon and canon in PATTERNS and PATTERNS[canon].search(plain(text)):
        return True
    return keyword_in(keyword, normalize(plain(text)))


# ========================================================= text fixing ====
def mechanical(text: str, lang: str) -> str:
    """Safe fixes of the house style: semicolons, spaces, % typography, apostrophes, doubled marks."""
    t = _s(text)
    t = t.replace("’", "'") if lang == "en" else re.sub(r"(?<=\w)'(?=\w)", "’", t)
    if lang == "ar":
        t = re.sub(r"\s*[;؛]\s*", "، ", t)
    t = re.sub(r"\s*;\s*([^\W\d_][\w'’]*)", lambda m: _semicolon(m.group(1), lang), t)
    t = re.sub(r"\s*;\s*", ", ", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"(?<=\S)[ \t]+([,.،])(?![\d.])", r"\1", t)
    t = re.sub(r"،(?=[^\W\d_])", "، ", t)
    t = re.sub(r"\([ \t]+", "(", t)
    t = re.sub(r"[ \t]+\)", ")", t)
    t = re.sub(r"(?<![\w.]\w)(?<=[^\W\d_]),(?=[^\W\d_])", ", ", t)
    t = re.sub(r"(?<=[a-zà-ÿ])\.(?=[A-ZÀ-Ý][a-zà-ÿ])", ". ", t)
    t = re.sub(r"(?<!\.)\.\.(?!\.)", ".", t)
    t = re.sub(r",\.|\.,", ".", t)
    t = re.sub(r",{2,}", ",", t)
    t = re.sub(r"(\d)[   ]+%", r"\1%", t) if lang in ("en", "ar") else re.sub(r"(\d)%", r"\1 %", t)
    return t.strip()


def _semicolon(word: str, lang: str) -> str:
    """'...for the Sales team; reduced reporting time' -> '...for the Sales team, and reduced reporting time'."""
    if lang == "ar":
        return "، " + word
    n = normalize(word)
    verb = ((n.endswith("ed") and len(n) > 3) or n in ats_check.EN_IRREGULAR or n in EN_VERB_EXTRA) if lang == "en" \
        else (word.lower().endswith("é") or n in FR_PARTICIPLE)
    return ((", and " if lang == "en" else ", et ") if verb else ", ") + word


def the_org(org: str, lang: str) -> str:
    """'National School of Computer Science' -> 'the National School of ...' (English only)."""
    if lang == "en" and " of " in f" {org.lower()} " and re.match(
            r"(university|school|institute|college|faculty|national|higher|polytechnic|academy|department|"
            r"conservatory|graduate)\b", org, re.I):
        return "the " + org
    return org


def _locate(t: str, excerpt: str, word: str) -> int:
    pre = excerpt.split("[", 1)[0].lstrip("…")
    i = t.find(pre + word)
    return i + len(pre) if i >= 0 else t.find(word)


def fix_text(text: str, lang: str, name: str, prose: bool = True) -> str:
    """Fix what text_check.py reports, as far as a script can do it truthfully."""
    t = mechanical(text, lang)
    for _ in range(8):
        c = text_check.Checker(lang, name)
        if prose:
            c.prose(t, "text", one_sentence=False)
        else:
            c.punctuation(t, "text")
        errs = [i for i in c.issues if i["severity"] == "error"]
        new = t
        for e in errs:
            msg = e["message"]
            if "takes no capital" in msg or "lowercase letter after a period" in msg:
                new = new.replace("**", "")  # positions are those of the text without bold markers
            if "takes no capital" in msg:
                w = re.match(r"'([^']+)'", msg).group(1)
                i = _locate(new, e["excerpt"], w)
                if i >= 0:
                    new = new[:i] + w.lower() + new[i + len(w):]
            elif "write your name with a capital" in msg:
                part = re.search(r"'([^']+)'\s*$", msg.split(":", 1)[1]).group(1)
                new = re.sub(rf"(?<![\w@.]){re.escape(part)}(?![\w@])", part, new, flags=re.I)
            elif "starts with a lowercase letter" in msg:
                m = re.search(r"[^\W\d_]", new)
                if m:
                    new = new[:m.start()] + new[m.start()].upper() + new[m.start() + 1:]
            elif "lowercase letter after a period" in msg:
                pre = e["excerpt"].split("[", 1)[0].lstrip("…")
                inside = e["excerpt"].split("[", 1)[1].split("]", 1)[0]
                i = new.find(pre + inside)
                if i >= 0:
                    j = i + len(pre) + len(inside) - 1
                    new = new[:j] + new[j].upper() + new[j + 1:]
            elif "unbalanced ** " in msg:
                new = new.replace("**", "")
        new = mechanical(new, lang)
        if new == t:
            break
        t = new
    return t


TECH_RX = re.compile(r"^\s*(?:stack|tech(?:nolog(?:y|ies))?|technos?|tools|outils|technologies|"
                     r"environnement(?: technique)?|environment|built with)\s*:\s*(.+?)\.?\s*$", re.I)


def join_sentences(parts: list[str]) -> str:
    """Several sentences -> one: 'A. B.' -> 'A, b.' (keeps the first letter of a name or acronym)."""
    comma = "، " if ARABIC_RX.search(parts[0]) else ", "
    out = parts[0].rstrip(" .!?؟")
    for p in parts[1:]:
        out += comma + lower_first(p).rstrip(" .!?؟")
    return out + "."


def limit_bold(texts: list[str]) -> list[str]:
    """Max one **bold** per text and 10 on the page (recruiter_review.py 'Bold used sparingly')."""
    out, total = [], 0
    for t in texts:
        parts = t.split("**")
        if len(parts) >= 3 and total < 10:
            keep = "**".join(parts[:3]) + "".join(parts[3:])
            total += 1
            out.append(keep)
        else:
            out.append(t.replace("**", ""))
    return out


def fix_cv(cv: dict, lang: str) -> dict:
    """One sentence per line, clean punctuation and capitals in every field of a CV content JSON."""
    cv = copy.deepcopy(cv)
    name = cv.get("name", "")
    cv["headline"] = fix_text(cv.get("headline", ""), lang, name, prose=False)
    for s in cv.get("sections", []):
        s["title"] = fix_text(s.get("title", ""), lang, name, prose=False)
        kind = s.get("type")
        if kind in ("summary", "text"):
            parts = sentences(s.get("text", ""))
            text = join_sentences(parts) if len(parts) > 1 else s.get("text", "")
            s["text"] = fix_text(text, lang, name)
        elif kind in ("experience", "education", "projects"):
            for e in s.get("entries", []):
                for f in ("org", "name", "role", "location", "tech"):
                    if e.get(f):
                        e[f] = fix_text(e[f], lang, name, prose=False)
                extra = []
                if e.get("text"):  # a project text keeps its first sentence, the others become bullets
                    parts = sentences(e["text"]) or [e["text"]]
                    e["text"] = fix_text(parts[0], lang, name)
                    extra = parts[1:]
                if extra or e.get("bullets"):
                    lines = [p for b in extra + list(e.get("bullets", [])) for p in sentences(b) if p.strip()]
                    if kind == "projects":  # "Stack: Python, pandas" is the project's tech line, not a bullet
                        for p in [p for p in lines if TECH_RX.match(plain(p))]:
                            lines.remove(p)
                            tech = TECH_RX.match(plain(p)).group(1)
                            if not e.get("tech"):
                                e["tech"] = fix_text(tech, lang, name, prose=False)
                    e["bullets"] = [fix_text(p, lang, name) for p in lines]
        elif kind == "skills":
            for g in s.get("groups", []):
                g["label"] = fix_text(g.get("label", ""), lang, name, prose=False)
                g["items"] = fix_text(g.get("items", ""), lang, name, prose=False)
        elif kind == "list":
            s["items"] = [fix_text(i, lang, name, prose=False) for i in s.get("items", [])]
    # bold markers: max one per text, ten on the page
    refs = []
    for s in cv.get("sections", []):
        for e in s.get("entries", []):
            refs += [(e, "bullets", i) for i in range(len(e.get("bullets", [])))]
            if e.get("text"):
                refs.append((e, "text", None))
    texts = [r[0][r[1]][r[2]] if r[2] is not None else r[0][r[1]] for r in refs]
    for (obj, key, i), new in zip(refs, limit_bold(texts)):
        if i is None:
            obj[key] = new
        else:
            obj[key][i] = new
    return cv


def fix_letter(letter: dict, lang: str, name: str) -> dict:
    out = dict(letter)
    out["paragraphs"] = [fix_text(p, lang, name) for p in letter.get("paragraphs", [])]
    for k in ("greeting", "closing"):
        out[k] = fix_text(letter.get(k, ""), lang, name)
    out["recipient"] = [fix_text(r, lang, name) for r in letter.get("recipient", [])]
    out["subject"] = fix_text(letter.get("subject", ""), lang, name, prose=False)
    return out


# ====================================================== offer reading ====
def offer_body(md: str) -> str:
    return offer_metrics.strip_noise(md.split("\n## ", 1)[-1])


def _is_name(p: str) -> bool:
    p = p.strip()
    words = p.split()
    return (1 <= len(words) <= 5 and bool(re.match(r"[A-Z0-9]", p)) and not re.search(r"[.!?:;]\s|\d{4}", p)
            and normalize(p) not in NOT_COMPANY and normalize(words[0]) not in NOT_COMPANY
            and not ROLE_WORDS.search(p) and len(p) <= 50)


def find_company(md: str, metrics: dict | None) -> str:
    c = _s((metrics or {}).get("company"))
    if c and normalize(c) not in ("not stated", "non precise"):
        return c
    title = (md.splitlines() or [""])[0].lstrip("# ").strip()
    body = offer_body(md)
    cands: Counter = Counter()
    for p in re.split(r"\s+[-–—|@]\s+|\s+(?:at|chez)\s+", title)[1:]:
        p = re.sub(r"\([^)]*\)", "", p).split(",")[0].strip(" -,.")  # "Hooli Systems, Lyon" -> "Hooli Systems"
        if _is_name(p):
            cands[p] += 4
    name = r"((?:[A-ZÀ-Ý][\w&'’.-]*|[0-9][\w&'’-]*)(?:[ \t]+(?:&[ \t]+)?[A-ZÀ-Ý][\w&'’.-]*){0,3})"
    for rx, w in ((rf"(?:Company|Entreprise|Société|Employer|Employeur|Organi[sz]ation)\s*[:\-–]\s*{name}", 4),
                  (rf"\b(?:at|At|chez|Chez|join|Join|rejoindre|Rejoindre|rejoignez|Rejoignez|rejoins|Rejoins)\s+{name}", 2),
                  (rf"{name}\s+(?:is hiring|is looking|is recruiting|recrute|recherche|is an?\b|est une?\b|is the\b)", 2),
                  (rf"(?:About|À propos de|A propos de|Qui est)\s+{name}", 3),
                  (rf"^{name}\s*,\s*[A-Z][a-zé]+", 1)):
        for m in re.finditer(rx, body, re.M):
            p = re.sub(r"^(?:La |Le |L['’])?(?:Société|Societe|Company|Groupe|Group|Entreprise)[ \t]+(?=\S)", "", m.group(1).strip(" .,'’"))
            if _is_name(p):
                cands[p] += w
    for p in list(cands):
        cands[p] += min(3, body.count(p))
    if not cands:  # an Arabic offer: "شركة أكمي تنتدب..." / "مهندس بيانات - شركة Acme"
        stop = {"تنتدب", "تبحث", "توظف", "تعلن", "تطلب", "ترغب", "عن", "في", "من", "الى", "إلى", "لـ", "على"}
        for m in re.finditer(r"(?:شركة|مؤسسة|مجمع|بنك|مصرف|مكتب)\s+((?:[\u0621-\u064A]+|[A-Z][\w&'.-]*)"
                             r"(?:\s+(?:[\u0621-\u064A]+|[A-Z][\w&'.-]*))?)", title + "\n" + body):
            words = [w for w in m.group(1).split()]
            while words and words[-1] in stop:
                words.pop()
            if words and words[0] not in stop:
                cands[" ".join(words)] += 1
    return cands.most_common(1)[0][0] if cands else ""


def _drop_company(text: str, company: str) -> str:
    parts = [p.strip() for p in re.split(r"\s+[-–—|@]\s+|\s+(?:at|chez)\s+", text) if p.strip()]
    if company:
        parts = [p for p in parts if normalize(company) not in normalize(p)]
    roles = [p for p in parts if ROLE_WORDS.search(p)]
    return (roles or parts or [text])[0]


def tidy_role(text: str) -> str:
    t = re.sub(r"[#*_`]+", "", _s(text))
    t = re.sub(r"\((?=[^)]*\d)[^)]*\)", "", t)            # (6 months), (2027)
    t = re.sub(r"\(\s*(?:remote|hybrid|hybride|on[- ]site|t[ée]l[ée]travail|cdi|cdd|full[- ]time|part[- ]time|"
               r"temps (?:plein|partiel)|stage|internship|alternance|freelance)[^)]*\)", "", t, flags=re.I)
    t = re.sub(r"\(\s*[hfmwdx](\s*/\s*[hfmwdx]){1,3}\s*\)|\b[hfmwd](/[hfmwdx]){1,3}\b", "", t, flags=re.I)
    t = re.sub(r"\s{2,}", " ", t).strip(" -–—|,:/")
    return t[:90]


JOB_NOUN = re.compile(
    r"\b(engineer|developer|analyst|scientist|consultant|manager|designer|architect|specialist|assistant|officer|"
    r"technician|administrator|accountant|auditor|researcher|programmer|tester|intern|trainee|devops|product owner|"
    r"scrum master|ing[ée]nieure?|d[ée]veloppeu(r|se)|analyste|charg[ée]e? (de|d['’])|chef de projet|responsable|"
    r"technicien(ne)?|comptable|auditeu(r|rice)|chercheu(r|se)|consultante?|architecte|stagiaire|alternante?|"
    r"apprentie?|data (engineer|analyst|scientist)|مهندس|مهندسة|مطور|مطورة|محلل|محللة|مستشار|مستشارة|مدير|مديرة|"
    r"مسؤول|مسؤولة|تقني|تقنية|باحث|باحثة|مصمم|مصممة|متربص|متربصة|محاسب|محاسبة)\b", re.I)


def _job_title(text: str) -> str:
    """The text as a job title, or '' when it reads like a sentence, a task or a contract word only."""
    if re.match(r"^\s*[-*•·]", text):
        return ""
    t = tidy_role(text)
    if not t or t.endswith(".") or len(t.split()) > 8 or not JOB_NOUN.search(t):
        return ""
    return t


def find_role(md: str, metrics: dict | None, company: str) -> str:
    title = _s((metrics or {}).get("title")) or (md.splitlines() or ["Role"])[0].lstrip("# ")
    body = offer_body(md)
    cands = [p for p in re.split(r"\s+[-–—|@]\s+|\s+(?:at|chez)\s+", title)
             if not company or normalize(company) not in normalize(p)]
    cands += [m.group(1) for m in re.finditer(r"(?im)^\W*(?:job title|position|poste|intitul[ée] du poste|titre du poste|"
                                              r"role|r[ôo]le)\s*[:\-–]\s*(.{3,90})$", body)]
    cands += [m.group(1) for m in re.finditer(
        r"(?:is hiring|is looking for|are looking for|is recruiting|recrute|recherchons|recherche|تنتدب|تبحث عن|توظف)\s+"
        r"(?:an?|un|une|our|a new|un\(e\))?\s*(.{3,70}?)(?=\s+(?:to|who|in|for|with|pour|qui|afin|au sein|dans|à|en)\b|[.,!(\n])",
        body, re.I)]
    cands += [ln for ln in body.splitlines()[:15] if 3 < len(ln.strip()) <= 90]
    for c in cands:
        r = _job_title(c)
        if r:
            return upper_first(r)
    return tidy_role(_drop_company(title, company)) or "Role"


def role_core(role: str) -> str:
    """'Stage Data Engineer (H/F)' -> 'Data Engineer'."""
    r = tidy_role(role)
    r = CONTRACT_RX.sub(" ", r)
    for _ in range(3):
        r = re.sub(r"\s{2,}", " ", r).strip(" -–—|,:/'’")
        r = re.sub(r"^(?:de|du|des|en|of|in|as|en tant que|d['’])\s+", "", r, flags=re.I)
        r = re.sub(r"\s+(?:de|du|des|en|of|in|for|pour|d['’])$", "", r, flags=re.I)
    return r or tidy_role(role)


def offer_spellings(md: str, skills: dict) -> list[str]:
    """Each skill as the offer writes it (most frequent spelling), in the order the offer lists them."""
    body = offer_body(md)
    out = []
    for canon, hits in skills.items():
        hits = [h for h in hits if h.strip()] or [canon]
        best = max(hits, key=lambda h: (body.count(h), h != h.lower(), -len(h)))
        pos = body.find(best)
        out.append((pos if pos >= 0 else 10 ** 6, best))
    seen, res = set(), []
    for _, kw in sorted(out):
        if normalize(kw) not in seen:
            seen.add(normalize(kw))
            res.append(kw)
    return res


# ============================================================ evidence ====
class Evidence:
    """Where the candidate's profile proves a skill: an experience or a project (strong), or only a
    list, the skills section, a certification or the fact sheet (partial)."""

    def __init__(self, prof: dict, lang: str):
        self.strong: list[tuple[str, str]] = []
        self.partial: list[tuple[str, str]] = []
        cvs = [prof.get(f"cv_{lang}")] + [prof.get(f"cv_{x}") for x in ("en", "fr") if x != lang]
        for cv in [c for c in cvs if c]:
            for s in cv.get("sections", []):
                if s.get("type") == "experience":
                    for e in s.get("entries", []):
                        label = f"used at {e.get('org', '')}" + (f" ({e.get('role')})" if e.get("role") else "")
                        self.strong.append((label, " ".join([e.get("role", "")] + e.get("bullets", []))))
                elif s.get("type") == "projects":
                    for p in s.get("entries", []):
                        self.strong.append((f"project {p.get('name', '')}",
                                            " ".join([p.get("name", ""), p.get("text", ""), p.get("tech", "")]
                                                     + p.get("bullets", []))))
                elif s.get("type") == "skills":
                    self.partial.append(("listed in your skills", " ".join(g.get("items", "") for g in s.get("groups", []))))
                elif s.get("type") == "list":
                    self.partial.append(("in your certifications", " ".join(s.get("items", []))))
                elif s.get("type") == "education":
                    self.partial.append(("from your studies", " ".join(e.get("role", "") + " " + " ".join(e.get("bullets", []))
                                                                    for e in s.get("entries", []))))
        facts = re.split(r"^## (To confirm|Facts to add)", prof.get("master_profile") or "", flags=re.M)[0]
        self.partial.append(("in your profile", facts))

    def find(self, keyword: str) -> tuple[str, str]:
        """("strong" | "partial" | "related" | "none", where). Strong and partial need the exact word.
        A synonym from the skills dictionary ("finance" for "banking") is only "related": it counts half
        in the score but is never written on the CV or claimed in the letter."""
        lit = lambda text: keyword_in(keyword, normalize(plain(text)))  # noqa: E731
        for label, text in self.strong:
            if lit(text):
                return "strong", label
        for label, text in self.partial:
            if lit(text):
                return "partial", label
        canon = canon_of(keyword)
        if canon and canon in PATTERNS:
            for label, text in self.strong + self.partial:
                if PATTERNS[canon].search(plain(text)):
                    return "related", f"related: {label}"
        return "none", ""


class Matcher:
    """Relevance of a text for one offer: must-have keywords weigh 3, nice-to-have 1, role words 0.5."""

    def __init__(self, must: list[str], nice: list[str], role: str):
        self.must = [(k, canon_of(k)) for k in must]
        self.nice = [(k, canon_of(k)) for k in nice]
        stop = recruiter_review.ROLE_STOP
        self.role = [w[:6] for w in re.findall(r"[a-z]{3,}", normalize(role)) if w not in stop]

    def hits(self, text: str) -> tuple[list[str], list[str]]:
        return ([k for k, c in self.must if has_kw(k, text, c)], [k for k, c in self.nice if has_kw(k, text, c)])

    def score(self, text: str) -> float:
        must, nice = self.hits(text)
        words = {w[:6] for w in re.findall(r"[a-z]{3,}", normalize(plain(text)))}
        return 3 * len(must) + len(nice) + 0.5 * sum(r in words for r in self.role) + (0.6 if quantified(text) else 0)


# ========================================================== assessment ====
def _contract_kind(contract_type: str, prefs: dict) -> str:
    t = normalize(contract_type or "")
    if t.startswith("pfe"):
        return "pfe"
    if t.startswith("internship"):
        return "internship"
    if t.startswith("work-study"):
        return "alternance"
    if t.startswith("job"):
        return "job"
    want = normalize(prefs.get("contract") or "")
    if re.search(r"fin d'etudes|end[- ]of[- ]stud|pfe|final[- ]year", want):
        return "pfe"
    if re.search(r"intern|stage", want):
        return "internship"
    if re.search(r"alternan|apprenti|work[- ]study", want):
        return "alternance"
    return "job" if want else "internship"


def assess(md: str, metrics: dict, prof: dict, ui: str = "en") -> dict:
    """The fit verdict, as prompts.ASSESS_SYSTEM asks a model to return it. Its sentences are in the
    interface language `ui` (en / fr / ar); labels and keys stay in English for the interface to translate."""
    prefs = prof.get("preferences") or {}
    olang = metrics["offer_language"].lower()
    ev = Evidence(prof, "fr" if olang == "fr" else "ar" if olang == "ar" and prof.get("cv_ar") else "en")
    company = find_company(md, metrics)
    role = find_role(md, metrics, company)
    must = offer_spellings(md, metrics["skills"]["must"])
    nice = offer_spellings(md, metrics["skills"]["nice"])
    parts = metrics["score"]["parts"]

    reqs, found = [], {}
    for kw, typ in [(k, "must") for k in must] + [(k, "nice") for k in nice]:
        match, where = ev.find(kw)
        found[kw] = (match, where)
        reqs.append({"requirement": kw, "type": typ, "evidence": where or "none", "match": match,
                     "evidence_text": ev_text(ui, where) if where else val(ui, "none")})

    def coverage(kws):
        strong = [k for k in kws if found[k][0] == "strong"]
        partial = [k for k in kws if found[k][0] in ("partial", "related")]
        missing = [k for k in kws if found[k][0] == "none"]
        return strong, partial, missing, ((len(strong) + 0.5 * len(partial)) / len(kws) if kws else None)

    ms, mp, mm, mcov = coverage(must)
    ns, np_, nm, ncov = coverage(nice)
    mcov = 0.5 if mcov is None else mcov
    ncov = mcov if ncov is None else ncov

    def why_cov(strong, partial, missing, label):
        if not (strong or partial or missing):
            return tr(ui, f"no {label} skill found in the offer")
        bits = []
        if strong:
            bits.append(tr(ui, "proven: {items}", items=comma(strong, ui)))
        if partial:
            bits.append(tr(ui, "only listed or related: {items}", items=comma(partial, ui)))
        if missing:
            bits.append(tr(ui, "missing: {items}", items=comma(missing, ui)))
        return " · ".join(bits)

    title = normalize(role)
    targets = [r for r in prefs.get("target_roles", []) if _s(r)]
    accept = [r for r in prefs.get("acceptable_roles", []) if _s(r)]
    unwanted = [r for r in prefs.get("not_interested", []) if _s(r)]

    def role_in(roles):
        for r in roles:
            words = [w[:5] for w in re.findall(r"[a-z]{3,}", normalize(r)) if w not in SMALL]
            if words and all(any(t.startswith(w) for t in re.findall(r"[a-z]{3,}", title)) for w in words):
                return r
        return None

    hit_t, hit_a, hit_u = role_in(targets), role_in(accept), role_in(unwanted)
    if hit_u:
        role_pts, role_why = 3, tr(ui, "'{role}' is a role you do not want ({hit})", role=role, hit=hit_u)
    elif hit_t:
        role_pts, role_why = 15, tr(ui, "'{role}' matches your target role ({hit})", role=role, hit=hit_t)
    elif hit_a:
        role_pts, role_why = 9, tr(ui, "'{role}' is an acceptable role for you ({hit})", role=role, hit=hit_a)
    else:
        role_pts = 9 if mcov >= 0.6 else 6 if mcov >= 0.4 else 3
        role_why = tr(ui, "'{role}' is not in your target roles ({targets}), judged on the skills overlap "
                          "({pct} of the must-haves)", role=role,
                      targets=comma(targets, ui) or tr(ui, "none set"), pct=pct(ui, mcov))

    c, d, st = metrics["contract"], metrics["duration"], metrics["start"]
    loc = {**metrics["location"], "location": place(metrics["location"]["location"])}
    yrs = metrics["experience"]["years_required"]
    langs, money, dates = metrics["languages"], metrics["money"], metrics["dates"]
    if prof.get("cv_ar"):  # an Arabic CV shows the candidate writes Arabic: an offer written in Arabic is no barrier
        langs = [{**l, "status": "ok", "gap": 0, "candidate": l["candidate"] if l["candidate"] != "none" else "CV"}
                 if l["language"] == "arabic" and l.get("note") and l["status"] != "ok" else l for l in langs]
    window = prefs.get("start_window") or []
    dm = prefs.get("duration_months") or {}
    start_txt = month_label(st["month"], ui) or val(ui, st["text"])
    dur_txt = months_text(ui, d["min"], d["max"]) or val(ui, d["text"])
    dims = [
        {"name": "Must-have skills", "max": 35, "points": round(35 * mcov, 1), "why": why_cov(ms, mp, mm, "must-have")},
        {"name": "Nice-to-have skills", "max": 10, "points": round(10 * ncov, 1), "why": why_cov(ns, np_, nm, "nice-to-have")},
        {"name": "Role / domain alignment", "max": 15, "points": role_pts, "why": role_why},
        {"name": "Level / seniority", "max": 10, "points": "LEVEL",
         "why": tr(ui, "{type}, {years} year(s) of experience asked", type=val(ui, c["type"]), years=yrs) if yrs
                else tr(ui, "{type}, no experience asked", type=val(ui, c["type"]))},
        {"name": "Timing", "max": 10, "points": parts["timing: start + duration (10)"],
         "why": tr(ui, "start {start}, duration {duration} (you: {window}, {months})", start=start_txt,
                   duration=dur_txt, window=comma([month_label(w, ui) for w in window], ui) or tr(ui, "no start set"),
                   months=months_text(ui, dm.get("min"), dm.get("max")) or "?")},
        {"name": "Location & work mode", "max": 10, "points": parts["location & work mode (10)"],
         "why": f"{val(ui, loc['location'])} ({val(ui, loc['zone'])}, {val(ui, loc['mode'])})"},
        {"name": "Languages", "max": 5, "points": parts["languages (5)"],
         "why": comma([tr(ui, "{language} {required} (you: {candidate})", language=val(ui, l["language"]),
                          required=l["required"], candidate=val(ui, l["candidate"])) for l in langs], ui)
                or tr(ui, "none asked")},
        {"name": "Opportunity quality", "max": 5, "points": parts["opportunity quality (5)"],
         "why": tr(ui, "stipend {stipend}", stipend=val(ui, money["stipend"]))
                + (", " + comma([val(ui, x) for x in money["perks"]], ui) if money["perks"] else "")},
    ]

    # hard criteria
    hard = []
    kind = _contract_kind(c["type"], prefs)
    want = normalize(prefs.get("contract") or "")
    want_kind = _contract_kind("", prefs) if want else None
    level_pts = parts["level / seniority (10)"]
    ctype = val(ui, c["type"])
    if yrs >= 2 and not c["internship"]:
        hard.append(("Contract & level", tr(ui, "{type}, {years}+ years of experience", type=ctype, years=yrs),
                     "dealbreaker", tr(ui, "far more experience than you have")))
        level_pts = 0
    elif want_kind in ("pfe", "internship") and kind == "job":
        hard.append(("Contract & level", ctype, "dealbreaker",
                     tr(ui, "this is a job, you are looking for: {contract}", contract=prefs.get("contract"))))
        level_pts = 0
    elif want_kind and want_kind != kind and not {want_kind, kind} <= {"pfe", "internship"}:
        hard.append(("Contract & level", ctype, "risk",
                     tr(ui, "you are looking for: {contract}", contract=prefs.get("contract"))))
        level_pts = min(level_pts, 5)
    else:
        hard.append(("Contract & level", ctype, "ok", tr(ui, "matches what you are looking for")))
    start_ok = not st["month"] or not window or st["month"] in window
    nego = st["month"] in (prefs.get("start_negotiable") or [])
    dur_ok = d["min"] is None or not dm.get("min") or not dm.get("max") or (dm["min"] <= d["max"] and d["min"] <= dm["max"])
    hard.append(("Dates", tr(ui, "start {start}, {duration}", start=start_txt, duration=dur_txt),
                 "ok" if start_ok and dur_ok else "risk",
                 tr(ui, "fits your availability" if start_ok and dur_ok else
                    ("start date negotiable for you" if nego and dur_ok else "start date or duration outside your preferences"))))
    loc_pts = parts["location & work mode (10)"]
    hard.append(("Location & work permit", f"{val(ui, loc['location'])} ({val(ui, loc['mode'])})",
                 "dealbreaker" if loc_pts == 0 else "risk" if loc["work_permit_required"] or loc["zone"] in
                 ("abroad", "home country (other city)") else "ok",
                 tr(ui, "residency required or abroad, which you do not want" if loc_pts == 0 else
                    "work authorization asked: check it" if loc["work_permit_required"] else
                    "another city than yours" if loc["zone"] == "home country (other city)" else
                    "abroad" if loc["zone"] == "abroad" else "fits your location preferences")))
    worst = max(langs, key=lambda l: l["gap"], default=None)
    if worst:
        hard.append(("Languages", comma([f"{val(ui, l['language'])} {l['required']}" for l in langs], ui),
                     worst["status"], tr(ui, "your levels match") if worst["status"] == "ok" else
                     tr(ui, "{language}: {required} asked, you have {candidate}", language=val(ui, worst["language"]),
                        required=worst["required"], candidate=val(ui, worst["candidate"]))))
    edu = metrics["education"]
    hard.append(("Education", val(ui, edu), "risk" if "completed degree required" in edu else "ok",
                 tr(ui, "a completed degree is asked: check your graduation date" if "completed degree required" in edu
                    else "no blocking requirement")))
    deadline = tr(ui, "deadline {deadline}", deadline=val(ui, dates["deadline"]))
    if dates["closed"]:
        hard.append(("Status", deadline, "dealbreaker", tr(ui, "the offer looks closed or its deadline has passed")))
    elif dates["days_left"] is not None and dates["days_left"] <= 7:
        hard.append(("Status", deadline, "risk", tr(ui, "only {n} day(s) left: apply now", n=dates["days_left"])))
    else:
        hard.append(("Status", deadline, "ok", tr(ui, "open")))
    flags = money["red_flags"]
    scam = [f for f in flags if f.startswith("asks the candidate")]
    trap = any("hidden instructions" in f for f in flags)
    shown_flags = comma([val(ui, f) for f in flags], ui)
    hard.append(("Legitimacy", shown_flags or tr(ui, "no red flag"), "dealbreaker" if scam else "risk" if flags else "ok",
                 tr(ui, "the offer asks you for money: a likely scam") if scam else
                 tr(ui, "the offer hides instructions for AI tools: write your application yourself and follow only "
                        "the real instructions") if trap else shown_flags if flags else tr(ui, "looks legitimate")))
    hard_criteria = [{"criterion": a, "offer_says": b, "status": s, "comment": cm} for a, b, s, cm in hard]
    for dim in dims:
        if dim["points"] == "LEVEL":
            dim["points"] = level_pts

    score = round(sum(x["points"] for x in dims))
    breaker = [h for h in hard_criteria if h["status"] == "dealbreaker"]
    verdict = ("NOT SUITABLE" if breaker or score < 45 else "STRONG FIT" if score >= 75 else
               "GOOD FIT" if score >= 60 else "STRETCH")
    lead = tr(ui, {"STRONG FIT": "Apply: this offer matches your profile well.",
                   "GOOD FIT": "Worth applying: most of what the offer asks is in your profile.",
                   "STRETCH": "A stretch: apply only if this role really interests you.",
                   "NOT SUITABLE": "Not suitable for you."}[verdict])
    if must:
        have = ms + [k for k in mp if found[k][0] == "partial"]
        close = [k for k in mp if found[k][0] == "related"]
        cov = tr(ui, "You have {n} of the {total} must-have skills", n=len(have), total=len(must))
        cov += f" ({comma(have, ui)})" if have else ""
        cov += tr(ui, ", {items} only in a related form", items=ui_join(close, ui)) if close else ""
        cov += tr(ui, " and lack {items}.", items=ui_join(mm, ui)) if mm else "."
    else:
        cov = tr(ui, "The offer lists no technical must-have that the script recognises: read it yourself.")
    risks = [h for h in hard_criteria if h["status"] == "risk"]
    tail = (tr(ui, "Blocking point: {comment}.", comment=breaker[0]["comment"]) if breaker else
            tr(ui, "To check: {items}.", items=comma([h["comment"] for h in risks[:2]], ui)) if risks else
            tr(ui, "Contract, dates, location and languages fit your preferences."))

    strengths = [tr(ui, "{skill}: {where}", skill=k, where=ev_text(ui, found[k][1])) for k in ms][:4]
    strengths += [tr(ui, "{skill} (nice-to-have): {where}", skill=k, where=ev_text(ui, found[k][1])) for k in ns][:2]
    if loc["zone"] == "home area" or (loc["mode"] in ("remote", "remote option") and prefs.get("open_to_remote")):
        strengths.append(tr(ui, "Location fits you: {location}", location=val(ui, loc["location"])))
    gaps = [{"gap": k, "how_to_handle": tr(ui, "Not in your profile: do not claim it. If you have used it somewhere "
                                               "(course, project), add it to your profile first, otherwise say how "
                                               "you would learn it.")} for k in mm]
    gaps += [{"gap": k, "how_to_handle": tr(ui, "Only listed, never shown in an experience or project: be ready to "
                                                "give a concrete example in the interview.")}
             for k in mp if found[k][0] == "partial"]
    gaps += [{"gap": k, "how_to_handle": tr(ui, "Not on your CV as such, but close to what you did ({what}): explain "
                                                "the link in your own words, never write the keyword if it is not true.",
                                            what=ev_text(ui, found[k][1][9:]))}
             for k in mp if found[k][0] == "related"]
    gaps += [{"gap": k, "how_to_handle": tr(ui, "Nice-to-have only: it does not block the application.")} for k in nm[:3]]
    gaps += [{"gap": val(ui, h["criterion"]), "how_to_handle": h["comment"]} for h in risks if h["criterion"] != "Status"]

    questions = []
    if money["stipend"] == "not stated" and kind != "job":
        questions.append("Is the internship paid, and how much is the stipend?")
    if money["stipend"] == "not stated" and kind == "job":
        questions.append("What is the salary range for this position?")
    if not st["month"]:
        questions.append("When does the position start, and is the start date flexible?")
    if d["min"] is None and kind != "job":
        questions.append("How long is the internship?")
    if loc["mode"] == "not stated":
        questions.append("Is remote or hybrid work possible?")
    if kind in ("pfe", "internship", "alternance") and "hiring possibility" not in money["perks"]:
        questions.append("Is there a possibility of a job offer at the end?")
    questions.append("Which team would I join, and who would supervise my work?")
    questions = [tr(ui, q) for q in questions]

    return {
        "company": company, "role": role,
        "slug": f"{company}-{role_core(role)}" if company else role_core(role),
        "offer_language": olang, "ui_language": ui,
        "summary": f"{lead} {cov} {tail}",
        "metrics": {"contract": c["type"], "duration": d["text"], "start": st["text"], "location": loc["location"],
                    "work_mode": loc["mode"],
                    "languages": ", ".join(f"{l['language']} {l['required']}" for l in langs),
                    "experience_required": f"{yrs} year(s)" if yrs else "none stated", "education": edu,
                    "deadline": dates["deadline"], "salary": money["stipend"], "red_flags": flags},
        "dimensions": dims, "hard_criteria": hard_criteria, "requirements": reqs,
        "strengths": strengths, "gaps": gaps, "questions_for_recruiter": questions[:5],
        "keywords": {"must": must, "nice": nice},
    }


# ============================================================= writing ====
class Offer:
    """What the documents need to know about the offer (from the measurements brief) and the candidate."""

    def __init__(self, a: dict, prefs: dict, mb: dict | None, base: dict, lang: str):
        mb = mb or {}
        self.lang = lang
        self.company = _s(a.get("company"))
        if normalize(self.company) in ("company", "not stated", ""):
            self.company = ""
        self.role = _s(a.get("role")) or "Role"
        self.core = role_core(self.role)
        self.field = False  # the role is a field ("in data engineering"), not a job title
        if lang != "ar" and ARABIC_RX.search(self.role):
            # an offer written in Arabic, documents in French or English: the candidate's own target role
            roles = [_s(r) for r in prefs.get("target_roles") or [] if _s(r) and not ARABIC_RX.search(_s(r))]
            own = next((r for r in roles if JOB_NOUN.search(r)), roles[0] if roles else "")
            if own:
                self.role = self.core = own
                self.field = not JOB_NOUN.search(own)  # "data engineering": a field, not a job title
        self.kind = _contract_kind(_s(mb.get("contract")), prefs)
        dm = prefs.get("duration_months") or {}
        nums = [int(x) for x in re.findall(r"\d+", _s(mb.get("duration")))]
        offer_months = max(nums) if nums and max(nums) <= 36 else None
        self.months = None if self.kind == "job" else (offer_months or dm.get("ideal") or dm.get("max"))
        window = prefs.get("start_window") or []
        m = re.search(r"\((\d{4}-\d{2})\)", _s(mb.get("start")))
        offer_start = m.group(1) if m else None
        self.start = offer_start if offer_start and (not window or offer_start in window) else (window[0] if window else offer_start)
        city = re.split(r"\s*[,(]", _s(mb.get("location")))[0].strip()
        if not city or normalize(city) in ("not stated", "unknown"):
            city = _s(prefs.get("home_city"))
        self.city = city.title() if city.islower() else city
        self.home = _s(prefs.get("home_city"))
        edu = [e for s in base.get("sections", []) if s.get("type") == "education" for e in s.get("entries", [])]
        edu = date_sort(edu)
        e0 = edu[0] if edu else {}
        self.school = re.split(r"\s*\(", _s(e0.get("org")))[0].strip()
        degree = re.sub(r"\b(?!bac\s?\+)\w*\d\w*\b", "", _s(e0.get("role")), flags=re.I)
        self.degree = soft(re.sub(r"\s{2,}", " ", degree).strip(" ,-–"))
        end = recruiter_review.date_key(recruiter_review.split_range(_s(e0.get("dates")))[1]) or 0
        today = dt.date.today()
        self.graduated = bool(end) and end != 999999 and (end // 100 < today.year or
                                                         (end % 100 and end < today.year * 100 + today.month))

    def kind_label(self) -> str:
        return KIND[self.lang][self.kind]

    def contract_phrase(self, definite: bool = False) -> str:
        """'a 6-month end-of-study internship' / 'un stage de fin d'études de 6 mois' (definite: the / le)."""
        k = self.kind_label()
        if self.lang == "ar":  # "تربص ختم الدروس لمدة 6 أشهر" (the article comes from the sentence)
            return k + (f" لمدة {ar_months(self.months)}" if self.months and self.kind != "job" else "")
        if self.lang == "fr":
            return ("le " if definite else "un ") + k + (f" de {self.months} mois" if self.months and self.kind != "job" else "")
        if self.months and self.kind != "job":
            return ("the" if definite else "a") + f" {self.months}-month {k}"
        return ("the" if definite else article(k)) + f" {k}"


def profile_sentence(base: dict, o: Offer) -> str:
    """CV profile = one simple sentence: name, studies, what they look for (contract, duration, start,
    domain, city). Nothing else (CLAUDE.md rule)."""
    name = base.get("name", "")
    role = soft(o.core)
    start = month_label(o.start, o.lang)
    if o.lang == "ar":
        # first-person verbs (أتابع, أبحث, تخرجت) are the same for a woman and a man
        if o.school:
            who = (f"{name}، تخرجت في {o.school}" if o.graduated else f"{name}، أتابع دراستي في {o.school}") + \
                  (f" ({o.degree})" if o.degree else "") + "، وأبحث عن "
        else:
            who = f"{name}، أبحث عن "
        sentence = who + o.contract_phrase() + (f" بصفة {o.core}" if o.kind != "job" else f" {o.core}")
        if start:
            sentence += f" ابتداءً من {start}"
        if o.city:
            sentence += f" في {o.city}"
        return re.sub(r"\s{2,}", " ", sentence) + "."
    if o.lang == "fr":
        if not o.school:
            who = name
        elif o.graduated:  # "diplômé / diplômée" would need the gender: say it without
            who = f"{name} ({', '.join(x for x in (o.degree, o.school) if x)})"
        else:
            who = f"{name}, en formation à {o.school}" + (f" ({o.degree})" if o.degree else "") + ","
        sentence = f"{who} recherche {o.contract_phrase()}"
        sentence += f" en {role}" if o.field else f" en tant que {role}" if o.kind != "job" else f" de {role}"
        if start:
            sentence += f" à partir de {start}"
        if o.city:
            sentence += f" à {o.city}"
        return fr_elide(re.sub(r"\s{2,}", " ", sentence).replace(" ,", ",")) + "."
    if o.school:
        school = the_org(o.school, "en")
        who = (f"{name}, graduate of {school}" if o.graduated else f"{name}, student at {school}") + \
              (f" ({o.degree})" if o.degree else "") + ","
    else:
        who = f"{name},"
    sentence = f"{who} is looking for {o.contract_phrase()} " + (f"in {role}" if o.field else f"as {article(role)} {role}")
    if start:
        sentence += f" from {start}"
    if o.city:
        sentence += f" in {o.city}"
    return sentence + "."


def make_headline(base: dict, o: Offer) -> str:
    h = _s(base.get("headline"))
    stems = [w[:6] for w in re.split(r"[^\w/'-]+|/", normalize(o.role)) if len(w) >= 2 and w not in recruiter_review.ROLE_STOP]
    stems = list(dict.fromkeys(stems))
    have = {w[:6] for w in re.split(r"[^\w'-]+", normalize(h)) if w}
    if h and stems and sum(s in have for s in stems) >= min(2, len(stems)):
        return h
    core = o.core
    tag = {"en": {"pfe": f"{core} end-of-study internship", "internship": f"{core} internship",
                  "alternance": f"{core} work-study", "job": f"Target role: {core}"},
           "fr": {"pfe": f"Stage de fin d'études {core}", "internship": f"Stage {core}",
                  "alternance": f"Alternance {core}", "job": f"Poste visé : {core}"},
           "ar": {"pfe": f"تربص ختم الدروس: {core}", "internship": f"تربص: {core}",
                  "alternance": f"تكوين بالتداول: {core}", "job": f"المنصب المستهدف: {core}"}}[o.lang][o.kind]
    out = f"{h} | {tag}" if h else tag
    return out if len(out) <= 100 else tag


def _section_order(kind: str) -> int:
    return {"summary": 0, "experience": 1, "projects": 2, "skills": 3, "education": 4, "list": 5, "text": 6}.get(kind, 7)


def tailor_cv(base: dict, a: dict, prof: dict, o: Offer, lang: str, ui: str = "en") -> tuple[dict, list[str], list[str]]:
    """Returns (cv, changes, gaps_not_added). Only the base CV's own content is used."""
    cv = copy.deepcopy(base)
    cv["meta"] = {**cv.get("meta", {}), "language": lang, "target": f"{a.get('company')} – {a.get('role')}"}
    must, nice = a["keywords"]["must"], a["keywords"]["nice"]
    mt = Matcher(must, nice, o.role)
    ev = Evidence(prof, lang)
    changes: list[str] = []

    old_head = cv.get("headline", "")
    cv["headline"] = make_headline(base, o)
    if cv["headline"] != old_head:
        changes.append(tr(ui, "Headline aimed at the offer: '{headline}'.", headline=cv["headline"]))

    secs = cv.get("sections", [])
    summary = next((s for s in secs if s.get("type") == "summary"), None)
    if not summary:
        summary = {"type": "summary", "title": TITLES[lang]["summary"], "text": ""}
        secs.insert(0, summary)
    summary["text"] = profile_sentence(cv, o)
    changes.append(tr(ui, "Profile written as one sentence: your studies, the contract, the start month and the city."))

    for s in secs:
        if s.get("type") in ("experience", "education"):
            s["entries"] = date_sort(s.get("entries", []))
    moved = []
    for s in secs:
        if s.get("type") != "experience":
            continue
        for e in s["entries"]:
            parts = [p for b in e.get("bullets", []) for p in sentences(b)]
            order = sorted(range(len(parts)), key=lambda i: (-mt.score(parts[i]), i))
            if order != list(range(len(parts))):
                moved.append(e.get("org", ""))
            e["bullets"] = [parts[i] for i in order]
    if moved:
        changes.append(tr(ui, "Bullets reordered so the proof of the offer's skills comes first ({items}).",
                          items=comma(list(dict.fromkeys(moved)), ui)))

    for s in secs:
        if s.get("type") != "projects":
            continue
        original = list(s.get("entries", []))
        scored = sorted(((mt.score(" ".join([p.get("name", ""), p.get("text", ""), p.get("tech", "")] + p.get("bullets", []))), i)
                         for i, p in enumerate(original)), key=lambda x: (-x[0], x[1]))
        keep = [i for sc, i in scored if sc > 0.6][:4]
        for _, i in scored:  # at least two projects (or all of them when there are fewer)
            if len(keep) >= min(2, len(scored)):
                break
            if i not in keep:
                keep.append(i)
        dropped = [original[i].get("name", "") for _, i in scored if i not in keep]
        s["entries"] = [original[i] for i in keep]
        if dropped:
            changes.append(tr(ui, "Projects kept: {kept}. Left out (no link with the offer): {dropped}.",
                              kept=comma([original[i].get("name", "") for i in keep], ui), dropped=comma(dropped, ui)))
        elif keep and keep[0] != 0:
            changes.append(tr(ui, "Most relevant project first: {name}.", name=original[keep[0]].get("name", "")))

    for s in secs:
        if s.get("type") == "list":
            items = s.get("items", [])
            s["items"] = [x for _, _, x in sorted(((mt.score(x), i, x) for i, x in enumerate(items)), key=lambda t: (-t[0], t[1]))]

    # skills: the offer's words first, with the offer's spelling, and the keywords you have but did not list
    cv_text = " ".join(_strings(cv))
    to_add = [k for k in must + nice if not has_kw(k, cv_text, canon_of(k)) and ev.find(k)[0] in ("strong", "partial")]
    respelled = []
    skills = next((s for s in secs if s.get("type") == "skills"), None)
    if skills is None and (to_add or must):
        skills = {"type": "skills", "title": TITLES[lang]["skills"], "groups": []}
        secs.append(skills)
    if skills is not None:
        groups = skills.get("groups", [])
        kw_c = [(k, canon_of(k)) for k in must + nice]

        def rank(item: str) -> int:
            """Position of the first offer keyword the item matches (99: none)."""
            return next((i for i, (k, kc) in enumerate(kw_c) if has_kw(k, item, kc)), 99)

        for g in groups:
            items = [x.strip() for x in re.split(r",(?![^()]*\))", g.get("items", "")) if x.strip()]
            out = []
            for it in items:
                c = canon_of(it)
                same = next((k for k, kc in kw_c if c and kc == c and normalize(re.sub(r"\(.*?\)", "", it)).strip()
                             != normalize(k) and len(it.split()) <= 3 and "(" not in it), None)
                if same and not any(normalize(x) == normalize(same) for x in items):
                    respelled.append(f"{it} -> {same}")
                    it = same
                out.append(it)
            out = sorted(out, key=lambda it: (rank(it), out.index(it)))
            g["_items"] = list(dict.fromkeys(out))
        target = [g for g in groups if normalize(g.get("label", "")).strip() not in LANGUAGE_GROUPS]
        if to_add:
            if not target:
                target = [{"label": KEY_SKILLS.get(lang, "Key skills"), "_items": []}]
                groups.insert(0, target[0])
            best = max(target, key=lambda g: sum(rank(x) < 99 for x in g["_items"]))
            best["_items"] = [x for x in best["_items"] if rank(x) < 99] + to_add + [x for x in best["_items"] if rank(x) == 99]
            changes.append(tr(ui, "Added to your skills (they are in your profile and the offer asks for them): {items}.",
                              items=comma(to_add, ui)))
        seen = set()
        for g in groups:
            items = []
            for x in g.pop("_items"):
                if normalize(x) not in seen:
                    seen.add(normalize(x))
                    items.append(x)
            g["items"] = ", ".join(items[:14])
        lang_groups = [g for g in groups if normalize(g.get("label", "")).strip() in LANGUAGE_GROUPS]
        others = sorted([g for g in groups if g not in lang_groups],
                        key=lambda g: -sum(rank(x.strip()) < 99 for x in g["items"].split(",")))
        skills["groups"] = [g for g in others + lang_groups if g["items"]]
        if respelled:
            changes.append(tr(ui, "Skills written the way the offer writes them: {items}.", items=comma(respelled, ui)))
        hits = [k for k, _ in kw_c if any(has_kw(k, g["items"], canon_of(k)) for g in skills["groups"])]
        if hits:
            changes.append(tr(ui, "Skills reordered: the offer's keywords first ({items}).", items=comma(hits[:6], ui)))

    if skills is not None:
        dropped = trim_unbacked_skills(cv, skills, must + nice)
        if dropped:
            changes.append(tr(ui, "Left out of the skills (shown nowhere else on the CV and not asked by the offer): "
                                  + ("{items} and {n} more." if len(dropped) > 10 else "{items}."),
                              items=comma(dropped[:10], ui), n=len(dropped) - 10))
    cv["sections"] = sorted(secs, key=lambda s: _section_order(s.get("type", "")))
    cv = fix_cv(cv, lang)
    trimmed = fit_one_page(cv, mt)
    if trimmed:
        changes.append(tr(ui, "Cut to fit one page: {items}.", items=comma(trimmed[:6], ui)))
    gaps = [k for k in must + nice if ev.find(k)[0] in ("none", "related")]
    return cv, changes[:8], gaps


def _strings(node):
    yield from ats_check.strings(node)


def trim_unbacked_skills(cv: dict, skills: dict, keywords: list[str], target: float = 0.5) -> list[str]:
    """Recruiters trust a listed skill when a bullet or a project shows it (recruiter_review.py wants at
    least 45 %). Drop listed skills that nothing on the CV shows and the offer does not ask for, least
    useful last items first, until half of the list is backed. Offer keywords and languages always stay."""
    prose = []
    for s in cv.get("sections", []):
        if s.get("type") in ("summary", "text"):
            prose.append(s.get("text", ""))
        for e in s.get("entries", []):
            prose += [e.get("text", ""), e.get("tech", "")] + list(e.get("bullets", []))
        prose += list(s.get("items", []))
    evidence = normalize(plain(" ".join([cv.get("headline", "")] + prose)))

    def backed(item: str) -> bool:
        name = re.sub(r"\(.*?\)", "", item).strip()
        return any(keyword_in(x.strip(), evidence) for x in name.split("/") if x.strip())

    def wanted(item: str) -> bool:
        return any(has_kw(k, item, canon_of(k)) for k in keywords)

    groups = [g for g in skills.get("groups", []) if normalize(g.get("label", "")).strip() not in LANGUAGE_GROUPS]
    split = {id(g): [x.strip() for x in re.split(r",(?![^()]*\))", g["items"]) if x.strip()] for g in groups}
    total = sum(len(v) for v in split.values())
    ok = sum(backed(x) for v in split.values() for x in v)
    dropped = []
    while total and ok / total < target:
        cands = [(g, x) for g in groups for x in reversed(split[id(g)])
                 if not backed(x) and not wanted(x) and len(split[id(g)]) > 3]
        if not cands:
            break
        g, x = max(cands, key=lambda c: len(split[id(c[0])]))  # from the longest group first
        split[id(g)].remove(x)
        dropped.append(x)
        total -= 1
    for g in groups:
        g["items"] = ", ".join(split[id(g)])
    return dropped


def trim_once(cv: dict, mt: Matcher) -> str | None:
    """Remove the least relevant thing left: interests, extra list items, extra projects, then the
    least relevant bullet of the longest entries, long skill groups, old education entries."""
    secs = cv["sections"]
    for i, s in enumerate(secs):
        if s["type"] == "text":
            secs.pop(i)
            return f"section {s.get('title', '')}"
    for s in secs:
        if s["type"] == "list" and len(s.get("items", [])) > 2:
            return f"certification {s['items'].pop()}"
    for s in secs:
        if s["type"] == "projects" and len(s.get("entries", [])) > 2:
            return f"project {s['entries'].pop().get('name', '')}"
    cands = []
    for s in secs:
        if s["type"] in ("experience", "projects"):
            for n, e in enumerate(s.get("entries", [])):
                if len(e.get("bullets", [])) > (1 if s["type"] == "experience" else 0):
                    for j, b in enumerate(e["bullets"]):
                        cands.append((mt.score(b), -len(e["bullets"]), -n, -j, e, j))
    if cands:
        _, _, _, _, e, j = min(cands, key=lambda c: c[:4])
        return f"a bullet of {e.get('org') or e.get('name', '')}: {plain(e['bullets'].pop(j))[:50]}…"
    for s in secs:
        if s["type"] == "skills":
            for g in sorted(s.get("groups", []), key=lambda g: -len(g["items"].split(","))):
                items = [x.strip() for x in g["items"].split(",") if x.strip()]
                if len(items) > 6:
                    plain_items = [x for x in items if mt.score(x) == 0]
                    if plain_items:
                        items.remove(plain_items[-1])
                        g["items"] = ", ".join(items)
                        return f"skill {plain_items[-1]}"
    for s in secs:
        if s["type"] == "list" and len(s.get("items", [])) > 1:
            return f"certification {s['items'].pop()}"
    for s in secs:
        if s["type"] == "projects" and len(s.get("entries", [])) > 1:
            return f"project {s['entries'].pop().get('name', '')}"
    for s in secs:
        if s["type"] == "education" and len(s.get("entries", [])) > 1:
            return f"education {s['entries'].pop().get('org', '')}"
    return None


def fit_one_page(cv: dict, mt: Matcher) -> list[str]:
    trimmed = []
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "cv.pdf"
        for _ in range(40):
            try:
                pages, scale, _ = cv_builder.build_report(cv, pdf)
            except SystemExit:
                break
            if pages == 1 and scale >= 0.97:
                break
            cut = trim_once(cv, mt)
            if not cut:
                break
            trimmed.append(cut)
    return trimmed


# ------------------------------------------------------------- letter ----
AR_NOUN_START = {"بناء", "كتابة", "نشر", "دراسة", "مشاركة", "صياغة", "جمع", "معالجة", "مراقبة", "متابعة", "وضع",
                 "تصميم", "تطوير"}
EN_VERB_EXTRA = {"ran", "won", "set", "cut", "put", "sent", "spent", "taught", "wrote", "drew", "met", "kept",
                 "held", "made", "built", "led", "found", "grew", "brought", "chose", "took", "gave", "did"}
FR_PARTICIPLE = {"construit", "reduit", "produit", "ecrit", "conduit", "mis", "pris", "acquis", "obtenu", "concu",
                 "fini", "etabli", "ouvert", "suivi", "choisi", "traduit", "introduit", "fait", "assure", "redige"}


def first_person(text: str, lang: str) -> str | None:
    """'Built a pipeline…' -> 'I built a pipeline…' / 'Développé un pipeline…' -> 'j'ai développé un pipeline…'.
    None when the line does not start with a verb that converts safely."""
    t = plain(text).strip().rstrip(".!")
    if not t:
        return None
    w = t.split()[0]
    n = normalize(w)
    if lang == "ar":
        if not ARABIC_RX.match(w):
            return None
        bare = re.sub(r"[\u064B-\u0652]", "", w)  # without short vowels: "طوّرت" -> "طورت"
        if len(bare) >= 3 and bare.endswith("ت"):
            return t  # already a first-person past verb: "طورت", "صممت", "أنجزت"
        if bare.startswith(("ت", "إ", "ا")) or bare in AR_NOUN_START:
            return "عملت على " + t  # a verbal noun: "تطوير ..." -> "عملت على تطوير ..."
        return None
    if lang == "en":
        if (n.endswith("ed") and len(n) > 3) or n in ats_check.EN_IRREGULAR or n in EN_VERB_EXTRA:
            if n in ("build", "design", "develop", "create", "implement", "reduce", "improve", "deploy", "automate", "lead"):
                return None  # present tense: not safe to convert
            return "I " + lower_first(t)
        return None
    if w.lower().endswith("é") or n in FR_PARTICIPLE:   # past participle: "Développé", "Réduit", "Conçu"
        return "j'ai " + lower_first(t)
    if re.fullmatch(r"[a-zà-ÿ]+er", w.lower()) and len(w) > 4:   # infinitive of an -er verb
        return "j'ai " + w[:-2].lower() + "é" + t[len(w):]
    return None


def proof_sentence(p: dict, o: Offer) -> str:
    """One proof from the CV, in the first person: 'At Globex, as a data intern, I built ...'."""
    lang = o.lang
    body = first_person(p["text"], lang)
    also = first_person(p["also"], lang) if p.get("also") else None
    tail = ""
    if body and also and lang != "ar":  # two achievements of the same job: one sentence, or two when one already has "and"
        if ", and " in body + also or ", et " in body + also:
            tail = (" J'ai également " + also[len("j'ai "):] if lang == "fr" else " I also " + also[2:]) + "."
        else:
            body += (", et " if lang == "fr" else ", and ") + also
    plain_text = lower_first(plain(p["text"]).rstrip("."))
    if lang == "ar":
        if body and also:
            body += "، كما " + also
        if p["kind"] == "experience":
            head = f"لدى {p['org']}" + (f"، بصفتي {p['role']}" if p.get("role") else "")
            return f"{head}، {body}." if body else f"{head}، من أبرز ما أنجزته: {plain_text}."
        return (f"في مشروعي «{p['name']}»، {body}." if body else
                f"مشروعي «{p['name']}» مثال جيد على ذلك: {plain_text}.")
    if p["kind"] == "experience":
        role = soft(p["role"])
        if lang == "fr":
            head = f"Chez {p['org']}" + (f", en tant que {role}" if role else "")
            return (f"{head}, {body}.{tail}" if body else f"{head}, voici l'une de mes réalisations : {plain_text}.")
        head = f"At {p['org']}" + (f", as {article(role)} {role}" if role else "")
        return f"{head}, {body}.{tail}" if body else f"{head}, my work included the following: {plain_text}."
    if lang == "fr":
        return (f"Dans mon projet « {p['name']} », {body}." if body else
                f"Mon projet « {p['name']} » en est un bon exemple : {plain_text}.")
    return (f"In my {p['name']} project, {body}." if body else
            f"My {p['name']} project is a good example: {plain_text}.")


def pick_proofs(cv: dict, mt: Matcher, n: int = 3, lang: str = "en") -> list[dict]:
    """The CV's strongest lines for the offer, one per job or project (the first job may give two)."""
    def usable(t):
        return len(plain(t).split()) >= 6 and not TECH_RX.match(plain(t))
    cands = []
    for s in cv.get("sections", []):
        if s.get("type") == "experience":
            for i, e in enumerate(s.get("entries", [])):
                for j, b in enumerate(e.get("bullets", [])):
                    if usable(b):
                        cands.append({"kind": "experience", "org": e.get("org", ""), "role": e.get("role", ""), "text": b,
                                      "src": ("e", i), "rank": (mt.score(b) + (0.5 if first_person(b, lang) else 0), -i, -j)})
        if s.get("type") == "projects":
            for i, p in enumerate(s.get("entries", [])):
                for j, t in enumerate(([p["text"]] if p.get("text") else []) + p.get("bullets", [])):
                    if usable(t):
                        cands.append({"kind": "project", "name": p.get("name", ""), "text": t, "src": ("p", i),
                                      "rank": (mt.score(t + " " + p.get("tech", "")) - 0.3, -i, -j)})
    ranked = sorted(cands, key=lambda c: c["rank"], reverse=True)
    out, used = [], set()
    for c in ranked:
        if c["src"] not in used:
            used.add(c["src"])
            out.append(dict(c))
        if len(out) == n:
            break
    if out and out[0]["kind"] == "experience" and first_person(out[0]["text"], lang):
        second = next((c for c in ranked if c["src"] == out[0]["src"] and c["text"] != out[0]["text"]
                       and c["rank"][0] > 0.6 and first_person(c["text"], lang)), None)
        if second:
            out[0]["also"] = second["text"]
    return out


def tool_like(keyword: str) -> bool:
    """A tool or a named skill ('Airflow', 'Power BI', 'dbt'), not a concept phrase ('pipelines de données')."""
    return len(keyword.split()) == 1 or any(c.isupper() for c in keyword)


def more_proofs(proofs: list[dict], paragraphs: list[str], o: Offer, lead: str) -> str:
    """Extra proofs while the letter is under ~220 words (the target is 220-350)."""
    words = sum(len(p.split()) for p in paragraphs)
    out = []
    for p in proofs:
        if words >= 220:
            break
        s = proof_sentence(p, o)
        out.append(lead + lower_first(s) if not out else s)
        words += len(s.split())
    return " ".join(out)


def write_letter(cv: dict, a: dict, prof: dict, o: Offer, mt: Matcher) -> dict:
    lang, name = o.lang, cv.get("name", "")
    ev = Evidence(prof, lang)
    must = [k for k in a["keywords"]["must"] if tool_like(k)]  # concept phrases would need an article
    strong = [k for k in must if ev.find(k)[0] == "strong"][:4]
    partial = [k for k in must if ev.find(k)[0] == "partial"][:3]
    wheres = {ev.find(k)[1].split(" ")[0] for k in strong}
    role = soft(o.core)
    company = o.company
    start = month_label(o.start, lang)
    proofs = pick_proofs(cv, mt, n=4, lang=lang)

    if lang == "ar":
        at = f"لدى {company}" if company else "في مؤسستكم"
        p1 = (f"يشرفني أن أتقدم بترشحي لمنصب {o.core} {at}." if o.kind == "job" else
              f"يشرفني أن أتقدم بترشحي ل{o.contract_phrase()} بصفة {o.core} {at}.")
        if strong:
            lieu = ("خلال تجاربي المهنية ومشاريعي" if wheres >= {"used", "project"} else
                    "خلال تجاربي المهنية" if "used" in wheres else "في مشاريعي")
            p1 += f" يركز عرضكم على {join_list(strong, 'ar')}، وهي مهارات طبقتها فعليًا {lieu}."
        elif partial:
            p1 += f" يطلب عرضكم {join_list(partial, 'ar')}، وهي من ضمن مهاراتي."
        p2 = [proof_sentence(p, o) for p in proofs[:2]]
        if o.school:
            p2.append((f"تخرجت في {o.school}" if o.graduated else f"أتابع حاليًا دراستي في {o.school}")
                      + (f" ({o.degree})." if o.degree else "."))
        team = f"فريق {company}" if company else "فريقكم"
        p3 = ("في هذا المنصب" if o.kind == "job" else "خلال هذه التجربة") + f"، أطمح إلى وضع خبرتي في خدمة {team}."
        p3 += (f" يمكنني الالتحاق ابتداءً من {start}، ويسعدني أن أناقش معكم ترشحي خلال مقابلة." if start
               else " يسعدني أن أناقش معكم ترشحي خلال مقابلة.")
        paragraphs = [p1, " ".join(p2), p3]
        extra = more_proofs(proofs[2:], paragraphs, o, "إضافة إلى ذلك، ")
        if extra:
            paragraphs.insert(2, extra)
        subject = f"الترشح لمنصب {o.core}" if o.kind == "job" else f"مطلب {o.kind_label()} بصفة {o.core}"
        letter = {"subject": subject,
                  "recipient": ([company] if company else []) + ["إدارة الموارد البشرية"] + ([o.city] if o.city else []),
                  "greeting": "تحية طيبة وبعد،", "paragraphs": paragraphs,
                  "closing": "وتفضلوا بقبول فائق عبارات التقدير والاحترام.", "signature": name}
        return fix_letter(letter, lang, name)

    if lang == "fr":
        at = f"chez {company}" if company else "dans votre entreprise"
        if o.kind == "job":
            p1 = f"Je vous adresse ma candidature pour le poste de {role} {at}."
        else:
            p1 = f"Je vous adresse ma candidature pour {o.contract_phrase(definite=True)} {'en' if o.field else 'en tant que'} {role} {at}."
        if strong:
            lieu = ("pendant mes expériences et mes projets" if wheres >= {"used", "project"} else
                    "pendant mes expériences professionnelles" if "used" in wheres else "dans mes projets")
            p1 += f" Votre offre met l'accent sur {join_list(strong, 'fr')}, des compétences que j'ai déjà mises en pratique {lieu}."
        elif partial:
            p1 += f" Votre offre met l'accent sur {join_list(partial, 'fr')}, qui font déjà partie de mes compétences."
        p2 = [proof_sentence(p, o) for p in proofs[:2]]
        if o.school:
            p2.append(("J'ai obtenu mon diplôme à " if o.graduated else "Je suis actuellement en formation à ")
                      + o.school + (f" ({o.degree})." if o.degree else "."))
        team = f"de l'équipe {company}" if company else "de votre équipe"
        p3 = (f"Pendant ce {o.kind_label()}" + (f" de {o.months} mois" if o.months and o.kind != "job" else "")
              if o.kind != "job" else "Dans ce poste")
        p3 += f", je souhaite mettre cette expérience au service {team}."
        p3 += f" Je suis disponible à partir de {start} et je vous propose d'en discuter lors d'un entretien." if start \
            else " Je vous propose d'en discuter lors d'un entretien."
        paragraphs = [p1, " ".join(p2), p3]
        extra = more_proofs(proofs[2:], paragraphs, o, "Par ailleurs, ")
        if extra:
            paragraphs.insert(2, extra)
        subject = (f"Candidature au poste de {o.core}" if o.kind == "job" else
                   f"Candidature en alternance : {o.core}" if o.kind == "alternance" else f"Candidature au {o.kind_label()} {o.core}")
        letter = {"subject": subject,
                  "recipient": ([company] if company else []) + ["Service recrutement"] + ([o.city] if o.city else []),
                  "greeting": "Madame, Monsieur,", "paragraphs": paragraphs,
                  "closing": "Je vous prie d'agréer, Madame, Monsieur, l'expression de mes salutations distinguées.",
                  "signature": name}
    else:
        at = f"at {company}" if company else "in your company"
        p1 = (f"I am applying for the {role} position {at}." if o.kind == "job" else
              f"I am applying for {o.contract_phrase(definite=True)} {'in' if o.field else 'as ' + article(role)} {role} {at}.")
        if strong:
            where = ("in my previous experience and my projects" if wheres >= {"used", "project"} else
                     "in my previous experience" if "used" in wheres else "in my projects")
            p1 += f" Your offer puts {join_list(strong, 'en')} at the heart of the role, and I have already put these skills into practice {where}."
        elif partial:
            p1 += f" Your offer asks for {join_list(partial, 'en')}, which are already part of my skills."
        p2 = [proof_sentence(p, o) for p in proofs[:2]]
        if o.school:
            p2.append((f"I graduated from {the_org(o.school, 'en')}" if o.graduated else
                       f"I am currently studying at {the_org(o.school, 'en')}")
                      + (f" ({o.degree})." if o.degree else "."))
        p3 = ("In this role" if o.kind == "job" else
              f"During this {o.months}-month {o.kind_label()}" if o.months else f"During this {o.kind_label()}")
        p3 += f", I would like to put this experience to work with {'the ' + company if company else 'your'} team."
        p3 += (f" I am available from {start} and I would welcome the chance to discuss my application with you in an interview."
               if start else " I would welcome the chance to discuss my application with you in an interview.")
        paragraphs = [p1, " ".join(p2), p3]
        extra = more_proofs(proofs[2:], paragraphs, o, "In addition, ")
        if extra:
            paragraphs.insert(2, extra)
        subject = (f"Application for the {o.core} position" if o.kind == "job" else
                   f"Application for the {o.core} {o.kind_label()}")
        letter = {"subject": subject,
                  "recipient": ([company] if company else []) + ["Recruitment team"] + ([o.city] if o.city else []),
                  "greeting": "Dear Hiring Manager,", "paragraphs": paragraphs, "closing": "Kind regards,",
                  "signature": name}
    if lang == "fr":
        letter = {**letter, "subject": fr_elide(letter["subject"]), "paragraphs": [fr_elide(x) for x in letter["paragraphs"]]}
    return fix_letter(letter, lang, name)


def write(md: str, a: dict, prof: dict, lang: str, mb: dict | None, ui: str = "en") -> tuple[dict, dict]:
    """The tailored CV and the letter, in the shapes prompts.tailor_system / letter_system ask for."""
    base = prof[f"cv_{lang}"]
    o = Offer(a, prof.get("preferences") or {}, mb, base, lang)
    cv, changes, gaps = tailor_cv(base, a, prof, o, lang, ui)
    mt = Matcher(a["keywords"]["must"], a["keywords"]["nice"], o.role)
    letter = write_letter(cv, a, prof, o, mt)
    return {"cv": cv, "changes": changes, "gaps_not_added": gaps}, letter


# ============================================================ feedback ====
def linkedin_note(a: dict, cv: dict, prof: dict, o: Offer) -> str:
    ev = Evidence(prof, o.lang)
    strong = [k for k in a["keywords"]["must"] if tool_like(k) and ev.find(k)[0] == "strong"][:2]
    name = cv.get("name", "")
    role = soft(o.core)
    company = o.company
    for kws in (strong, strong[:1], []):
        if o.lang == "ar":
            what = f"لمنصب {o.core}" if o.kind == "job" else f"ل{o.kind_label()} بصفة {o.core}"
            note = f"مرحبًا، لقد تقدمت بترشحي {what}" + (f" لدى {company}" if company else "") + "."
            note += (f" سبق أن طبقت {join_list(kws, 'ar')} عمليًا، ويسعدني التواصل معكم بخصوص هذا الدور." if kws
                     else " يسعدني التواصل معكم بخصوص هذا الدور.")
        elif o.lang == "fr":
            what = f"au poste de {role}" if o.kind == "job" else f"au {o.kind_label()} « {o.core} »"
            note = f"Bonjour, je viens de postuler {what}" + (f" chez {company}" if company else "") + "."
            if kws:
                note += f" J'ai déjà mis en pratique {join_list(kws, 'fr')} et j'aimerais échanger avec vous sur le poste."
            else:
                note += " J'aimerais échanger avec vous sur le poste."
        else:
            what = "position" if o.kind == "job" else o.kind_label()
            note = f"Hello, I have just applied for the {role} {what}" + (f" at {company}" if company else "") + "."
            note += (f" I have already put {join_list(kws, 'en')} into practice and I would be glad to connect."
                     if kws else " I would be glad to connect and discuss the role.")
        note += f" {name}"
        if len(note) <= 300:
            return fix_text(fr_elide(note) if o.lang == "fr" else note, o.lang, name)
    return fix_text(note[:297].rsplit(" ", 1)[0] + "…", o.lang, name)


PITCH = {"en": {"with": " with hands-on {}", "for": ", applying for {}", "at": " at {}"},
         "fr": {"with": " avec une pratique concrète de {}", "for": ", candidature au poste de {}", "at": " chez {}"},
         "ar": {"with": "، مع خبرة عملية في {}", "for": "، وأترشح لمنصب {}", "at": " لدى {}"}}
QUESTIONS = {
    "en": {"work": "Walk me through your work at {}: what exactly did you do, and what was the result?",
           "project": "Tell me about your project {}: what was your part, and what would you do differently?",
           "at": " at {}", "in_project": " in your project {}", "tool": "How did you use {}{}? Give a concrete example.",
           "missing": "The role asks for {}. How would you get up to speed?",
           "why": "Why {0}, and why this {2} {1}?", "our": "our company",
           "start": "Can you confirm your availability from {}{}?", "months": " for {} months"},
    "fr": {"work": "Parlez-moi de votre travail chez {} : qu'avez-vous fait exactement, et quel a été le résultat ?",
           "project": "Parlez-moi de votre projet {} : quel était votre rôle, et que feriez-vous différemment ?",
           "at": " chez {}", "in_project": " dans votre projet {}",
           "tool": "Comment avez-vous utilisé {}{} ? Donnez un exemple concret.",
           "missing": "Le poste demande {}. Comment monteriez-vous en compétence ?",
           "why": "Pourquoi {0}, et pourquoi cette offre de {1} en {2} ?", "our": "notre entreprise",
           "start": "Pouvez-vous confirmer votre disponibilité à partir de {}{} ?", "months": " pour {} mois"},
    "ar": {"work": "حدّثني عن عملك في {}: ماذا فعلت بالضبط، وما كانت النتيجة؟",
           "project": "حدّثني عن مشروعك {}: ما كان دورك، وماذا كنت ستفعل بشكل مختلف؟",
           "at": " في {}", "in_project": " في مشروعك {}", "tool": "كيف استعملت {}{}؟ أعطِ مثالًا ملموسًا.",
           "missing": "الدور يتطلب {}. كيف ستكتسبها بسرعة؟",
           "why": "لماذا {0}، ولماذا هذا العرض ({1} بصفة {2})؟", "our": "شركتنا",
           "start": "هل يمكنك تأكيد توفرك ابتداءً من {}{}؟", "months": " لمدة {} أشهر"},
}


def check_name(ui: str, name: str) -> str:
    """A test name ('Verb variety') in the interface language."""
    return val(ui, name)


def feedback(md: str, a: dict, cv: dict, rep: dict, letter_rep: dict, lang: str, prof: dict, mb: dict | None,
             offer_url: str = "", ui: str = "en") -> dict:
    """Recruiter feedback in the shape prompts.FEEDBACK_SYSTEM asks for, computed from the test reports.
    The advice is in the interface language `ui`; the pitch and the interview questions are in the CV
    language `lang` (the interview is in the offer's language), the LinkedIn note too."""
    o = Offer(a, prof.get("preferences") or {}, mb, cv, lang)
    rc = {c["check"]: c for c in rep["recruiter"]["checks"]}

    def ratio(*names):
        rows = [rc[n] for n in names if n in rc and rc[n]["max"]]
        mx = sum(r["max"] for r in rows)
        return sum(r["points"] for r in rows) / mx if mx else 1.0

    kw = rep["ats"]["keywords"]
    n_must = len(kw["must_found"]) + len(kw["must_missing"])
    cov = len(kw["must_found"]) / n_must if n_must else 1.0
    b = rep["ats"].get("bullets") or {}
    count = b.get("count") or 0
    q, act = b.get("quantified_ratio", 0), b.get("action_ratio", 1)
    groups = [g for s in cv.get("sections", []) if s.get("type") == "skills" for g in s.get("groups", [])]
    lang_listed = any(normalize(g.get("label", "")).strip() in LANGUAGE_GROUPS for g in groups)
    has_edu = any(s.get("type") == "education" for s in cv.get("sections", []))
    risks_h = [h for h in a["hard_criteria"] if h["status"] != "ok"]
    penalty = min(1.0, 0.34 * sum(h["status"] == "risk" for h in risks_h) + sum(h["status"] == "dealbreaker" for h in risks_h))
    card = [
        {"dimension": "Six-second impression", "max": 20,
         "points": round(20 * ratio("Headline echoes the role", "Summary length", "Proof in the top third",
                                    "Availability stated", "First entry shows a result"), 1),
         "why": tr(ui, "headline, one-sentence profile, availability and a number at the top, as recruiter_review.py "
                       "measured them")},
        {"dimension": "Relevance & positioning", "max": 20,
         "points": round(14 * cov + 6 * ratio("Headline echoes the role"), 1),
         "why": tr(ui, "{found}/{total} must-have keywords on the CV, headline aimed at the role",
                   found=len(kw["must_found"]), total=n_must)},
        {"dimension": "Evidence & impact", "max": 20,
         "points": round(10 * min(1, q / 0.6) + 6 * act + 4 * (1 - (b.get("too_long", 0) / count if count else 0)), 1),
         "why": tr(ui, "{q} of bullets with a number, {act} start with an action verb", q=pct(ui, q), act=pct(ui, act))},
        {"dimension": "Knockouts visibly answered", "max": 15,
         "points": round(6 * ratio("Availability stated") + 3 * has_edu + 3 * lang_listed + 3 * (1 - penalty), 1),
         "why": tr(ui, "availability in the profile, education, languages listed") +
                (tr(ui, ", open points: {items}", items=comma([val(ui, h["criterion"]) for h in risks_h], ui))
                 if risks_h else "")},
        {"dimension": "Credibility & defensibility", "max": 15,
         "points": round(15 * ratio("No cliches / buzzwords", "No vague quantifiers", "Skills backed by evidence",
                                    "Few 'in progress' items"), 1),
         "why": tr(ui, "only your own facts, skills shown in bullets, no clichés or vague words")},
        {"dimension": "Polish", "max": 10, "points": round(rep["recruiter"]["score"] / 10), "why": "recruiter_review.py"},
    ]
    doc = round(sum(c["points"] for c in card))
    fit = a["score"]
    breaker = [h for h in a["hard_criteria"] if h["status"] == "dealbreaker"]
    if a["verdict"] == "NOT SUITABLE":
        odds, why = "Low", (breaker[0]["comment"] if breaker else tr(ui, "the fit is low ({fit}/100)", fit=fit))
    elif fit >= 75 and doc >= 80 and cov >= 0.7:
        odds, why = "High", tr(ui, "strong fit ({fit}/100) and {found}/{total} must-have keywords visible on a clean CV",
                               fit=fit, found=len(kw["must_found"]), total=n_must)
    elif fit < 55 or doc < 65:
        odds, why = "Low", (tr(ui, "the fit is low ({fit}/100)", fit=fit) if fit < 55 else
                            tr(ui, "the CV itself scores {doc}/100", doc=doc))
    else:
        weak = (tr(ui, "missing must-have skills: {items}", items=comma(kw["must_missing"], ui)) if kw["must_missing"] else
                tr(ui, "the fit is {fit}/100", fit=fit) if fit < 75 else tr(ui, "the CV scores {doc}/100", doc=doc))
        odds, why = "Medium", weak

    strong = [r["requirement"] for r in a["requirements"] if r["match"] == "strong" and r["type"] == "must"]
    headline = cv.get("headline", "").split("|")[0].strip()
    pitch = (f"{headline}" + (PITCH[lang]["with"].format(join_list(strong[:3], lang)) if strong else "")
             + PITCH[lang]["for"].format(o.role)
             + (PITCH[lang]["at"].format(o.company) if o.company else "")).strip(", ،")

    works = list(a.get("strengths", [])[:3])
    if rep["pages"] == 1:
        works.append(tr(ui, "One page, single column, ATS score {n}/100", n=rep["ats"]["score"]))
    if ratio("Availability stated") >= 1:
        works.append(tr(ui, "The profile states the contract, the start month and the duration in one sentence"))
    if n_must:
        works.append(tr(ui, "{found}/{total} must-have keywords appear on the CV", found=len(kw["must_found"]), total=n_must))
    if not rep["text"]["errors"]:
        works.append(tr(ui, "No language or punctuation error"))

    improvements = []
    for c in rep["recruiter"]["checks"] + rep["ats"]["checks"]:
        if c["status"] in ("WARN", "FAIL") and "keyword" not in c["check"].lower():
            improvements.append(tr(ui, "{check}: {detail}", check=check_name(ui, c["check"]), detail=c["detail"]))
    for t in (b.get("not_quantified") or [])[:2]:
        improvements.append(tr(ui, "If you have a true number for it (volume, time saved, users, accuracy), add it to: "
                                   "'{text}…'", text=t))

    risks = [tr(ui, "The offer asks for {skill} and it is not on your CV: expect a question on it", skill=k)
             for k in kw["must_missing"]]
    risks += [tr(ui, "{criterion}: {comment}", criterion=val(ui, h["criterion"]), comment=h["comment"]) for h in risks_h]
    if letter_rep.get("errors"):
        risks.append(tr(ui, "The letter still has {n} language error(s): read it before sending", n=letter_rep["errors"]))

    proofs = pick_proofs(cv, Matcher(a["keywords"]["must"], a["keywords"]["nice"], o.role), 2, lang)
    qs = []
    if proofs:
        p = proofs[0]
        where = p.get("org") or p.get("name")
        qs.append(QUESTIONS[lang]["work" if p["kind"] == "experience" else "project"].format(where))
    for k in [k for k in strong if tool_like(k)][:2]:
        ev = next((x.get("evidence", "") for x in a["requirements"] if x["requirement"] == k), "")
        place = (QUESTIONS[lang]["at"].format(ev[8:].split(" (")[0]) if ev.startswith("used at ") else
                 QUESTIONS[lang]["in_project"].format(ev[8:]) if ev.startswith("project ") else "")
        qs.append(QUESTIONS[lang]["tool"].format(k, place))
    if kw["must_missing"]:
        qs.append(QUESTIONS[lang]["missing"].format(kw["must_missing"][0]))
    why_q = QUESTIONS[lang]["why"].format(o.company or QUESTIONS[lang]["our"], KIND[lang][o.kind], o.core)
    qs.append(fr_elide(why_q) if lang == "fr" else why_q)
    if o.start:
        qs.append(QUESTIONS[lang]["start"].format(month_label(o.start, lang),
                                                  QUESTIONS[lang]["months"].format(o.months) if o.months else ""))

    host = re.sub(r"^www\.", "", re.sub(r"^https?://", "", offer_url or "")).split("/")[0]
    if "linkedin" in host:
        route = tr(ui, "Apply on LinkedIn, then send the connection note below to the recruiter or the hiring manager "
                       "(find them on the company page).")
    elif host:
        route = tr(ui, "Apply through the posting ({host}), then find the hiring manager or the recruiter on LinkedIn "
                       "and send the note below.", host=host)
    else:
        route = tr(ui, "Apply through the company's careers page or the original posting, then send the note below "
                       "to the recruiter on LinkedIn.")

    days = (mb or {}).get("days_left")
    steps = ([tr(ui, "Apply before {deadline} ({n} days left)", deadline=(mb or {}).get("deadline"), n=days)]
             if isinstance(days, int) and days >= 0 else
             [tr(ui, "No deadline stated: apply this week, early applications are read first")])
    steps += [tr(ui, x) for x in ("Send the CV PDF and the motivation letter (Word versions are in the Export menu if "
                                  "you want to edit them)", "Send the LinkedIn note after applying",
                                  "Prepare an answer to each interview question below")]
    ask = [tr(ui, "Do you have a true number for: '{text}…'? (volume, time saved, accuracy, users)", text=t)
           for t in (b.get("not_quantified") or [])[:2]]
    ask += [tr(ui, "Have you used {skill} anywhere (course, project, internship) that is not in your profile yet?", skill=k)
            for k in kw["must_missing"][:2]]

    return {"pitch": pitch, "scorecard": card, "shortlist_odds": odds, "odds_reason": why, "what_works": works[:8],
            "improvements": list(dict.fromkeys(improvements))[:8], "risks": risks[:8], "interview_questions": qs[:5],
            "application_route": route, "linkedin_note": linkedin_note(a, cv, prof, o), "next_steps": steps,
            "questions_for_you": ask[:6]}
