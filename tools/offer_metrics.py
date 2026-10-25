"""
offer_metrics.py - measure a job offer against the candidate (deterministic part
of the "is it suitable?" analysis).

Usage:
    python tools/offer_metrics.py output/<slug>/job_<slug>.md
    python tools/offer_metrics.py output/<slug>/job_<slug>.md --json output/<slug>/metrics_<slug>.json

Detects: offer language, contract (PFE / internship / job), duration, start date,
level & years of experience, education, required languages + level, location &
work mode, residency / work-permit constraints, deadline & days left, posting age,
closed status, stipend, perks, red flags, prompt-injection traps, tech skills
(must-have vs nice-to-have) and the candidate's coverage of them.
It then computes a provisional score with the 8-dimension rubric (/100). Claude
refines the judgment parts (partial skill matches, role alignment, opportunity).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skills_taxonomy import find_skills, normalize  # noqa: E402

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

ROOT = Path(__file__).resolve().parents[1]
TODAY = dt.date.today()
CEFR = ["A1", "A2", "B1", "B2", "C1", "C2"]
MONTHS = {
    "janvier": 1, "january": 1, "fevrier": 2, "february": 2, "mars": 3, "march": 3, "avril": 4,
    "april": 4, "mai": 5, "may": 5, "juin": 6, "june": 6, "juillet": 7, "july": 7, "aout": 8,
    "august": 8, "septembre": 9, "september": 9, "octobre": 10, "october": 10, "novembre": 11,
    "november": 11, "decembre": 12, "december": 12,
}
MONTH_RX = "|".join(sorted(MONTHS, key=len, reverse=True))
AI_CORE = {"Machine Learning", "Deep Learning", "NLP", "Computer Vision", "LLM", "SLM", "Generative AI",
           "RAG", "AI Agents", "Data Science", "MLOps", "Fine-tuning", "Multimodal / VLM", "OCR",
           "Document AI", "Transformers"}
TN_CITIES = ["tunis", "ariana", "ben arous", "manouba", "sousse", "sfax", "nabeul", "hammamet", "bizerte",
             "monastir", "mahdia", "kairouan", "gabes", "gafsa", "medenine", "djerba", "beja", "jendouba",
             "le kef", "siliana", "kasserine", "sidi bouzid", "tozeur", "kebili", "tataouine", "zaghouan",
             "makthar", "rouhia", "sbiba", "kesra", "tunisie", "tunisia"]
ABROAD_BY_COUNTRY = {  # "abroad" for a candidate based elsewhere; domestic for one based there
    "france": ["france", "paris", "lyon", "marseille", "toulouse", "lille", "nantes", "grenoble", "sophia",
               "velizy", "bordeaux", "strasbourg", "rennes", "montpellier"],
    "germany": ["germany", "allemagne", "deutschland", "berlin", "munich", "hamburg", "frankfurt"],
    "belgium": ["belgique", "belgium", "bruxelles", "brussels"],
    "switzerland": ["suisse", "switzerland", "geneve", "geneva", "zurich", "lausanne"],
    "luxembourg": ["luxembourg"],
    "netherlands": ["netherlands", "pays-bas", "amsterdam"],
    "spain": ["spain", "espagne", "madrid", "barcelona", "barcelone"],
    "italy": ["italy", "italie", "milan", "rome"],
    "uk": ["uk", "united kingdom", "london", "londres"],
    "ireland": ["ireland", "dublin"],
    "canada": ["canada", "montreal", "toronto"],
    "usa": ["usa", "united states"],
    "morocco": ["maroc", "morocco", "rabat", "casablanca"],
    "algeria": ["algerie", "algeria"],
    "qatar": ["qatar", "doha"],
    "uae": ["uae", "emirates", "dubai", "abu dhabi"],
    "saudi arabia": ["saudi", "arabie", "riyadh"],
    "europe": ["europe"],
}
ABROAD = [c for cities in ABROAD_BY_COUNTRY.values() for c in cities]
COUNTRY_KEYS = {"france": "france", "germany": "germany", "allemagne": "germany", "deutschland": "germany",
                "belgique": "belgium", "belgium": "belgium", "suisse": "switzerland", "switzerland": "switzerland",
                "luxembourg": "luxembourg", "netherlands": "netherlands", "pays-bas": "netherlands",
                "spain": "spain", "espagne": "spain", "italy": "italy", "italie": "italy", "uk": "uk",
                "united kingdom": "uk", "royaume-uni": "uk", "ireland": "ireland", "irlande": "ireland",
                "canada": "canada", "usa": "usa", "united states": "usa", "etats-unis": "usa",
                "morocco": "morocco", "maroc": "morocco", "algeria": "algeria", "algerie": "algeria",
                "qatar": "qatar", "uae": "uae", "united arab emirates": "uae", "emirats arabes unis": "uae",
                "saudi arabia": "saudi arabia", "arabie saoudite": "saudi arabia"}


# ------------------------------------------------------------------ input --
def load_prefs() -> dict:
    path = ROOT / "profile" / "preferences.md"
    if not path.is_file():
        return {}
    m = re.search(r"```json\s*(\{.*?\})\s*```", path.read_text(encoding="utf-8"), re.S)
    try:
        return json.loads(m.group(1)) if m else {}
    except json.JSONDecodeError:
        return {}


def candidate_skills() -> set[str]:
    path = ROOT / "profile" / "master_profile.md"
    if not path.is_file():
        return set()
    text = path.read_text(encoding="utf-8")
    text = re.split(r"^## (To confirm|Facts to add)", text, flags=re.M)[0]  # unconfirmed ≠ facts
    return set(find_skills(text))


def header_fields(md: str) -> dict[str, str]:
    head = md.split("\n## ", 1)[0]
    out = {}
    for k, v in re.findall(r"\*\*([^*:]+):\*\*\s*(.+?)(?=\s+\*\*[^*]+:\*\*|\n|$)", head):
        out[normalize(k).strip()] = v.strip()
    return out


def field(fields: dict, *names: str) -> str:
    for n in names:
        for k, v in fields.items():
            if k.startswith(n) and v and normalize(v) not in ("not stated", "non precise", "-"):
                return v
    return ""


DATE_RX = r"\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}/\d{2,4}"


def parse_date(s: str) -> dt.date | None:
    s = s.strip()
    for rx, order in ((r"(\d{4})-(\d{1,2})-(\d{1,2})", "ymd"), (r"(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})\b", "dmy")):
        m = re.search(rx, s)
        if m:
            a, b, c = map(int, m.groups())
            try:
                return dt.date(a, b, c) if order == "ymd" else dt.date(c + 2000 if c < 100 else c, b, a)
            except ValueError:
                return None
    return None


NOISE_RX = re.compile(r"^\W*(offres? (d'emploi )?similaires|emplois? similaires|similar jobs|autres offres|"
                      r"you may also like|jobs you might|recommended jobs|offres recommandees|mots cles|"
                      r"partager (cette|l')offre)\b", re.I)


def strip_noise(body: str) -> str:
    """Drop 'similar jobs' lists and the like that job boards append after the offer."""
    out = []
    for line in body.splitlines():
        if NOISE_RX.search(normalize(line)):
            break
        out.append(line)
    return "\n".join(out)


def lines_with(norm: str, rx: str) -> str:
    return "\n".join(ln for ln in norm.splitlines() if re.search(rx, ln))


# ----------------------------------------------------------- Arabic offers --
# An offer written in Arabic is read by the same rules: this glossary turns the phrases the detectors
# look for into the French words they already know ("تربص ختم الدروس" -> "stage de fin d'etudes pfe",
# "6 أشهر" -> "6 mois", "يستحسن" -> "un plus"). It works on a copy of the text: tool names keep their
# spelling. A = alef with or without hamza (the offer has them, normalize() removes them).
AR_LETTER_RX = re.compile(r"[؀-ۿ]")
_A = "[اأإآ]"
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
AR_GLOSS = [(re.compile(p), r) for p, r in (
    # punctuation, so sentences split like in French
    (r"؛", ";"), (r"؟", "?"), (r"،", ","),
    # money asked from the candidate, unpaid, pay
    (rf"معلوم (?:ال)?تسجيل|رسوم (?:ال)?تسجيل|رسوم (?:ال)?ملف|معلوم (?:ال)?ملف|دفع مبلغ", " frais d'inscription "),
    (rf"غير مدفوع(?:ة)?(?: ال{_A}جر)?|بدون {_A}جر|بدون منحة|تطوعي(?:ة)?", " non remunere "),
    (r"منحة(?: شهرية)?", " gratification "), (rf"راتب|الرواتب|{_A}جر(?: شهري)?|ال{_A}جر", " salaire "),
    (r"دينار(?: تونسي)?|د\.ت", " dt "), (r"شهريا|في الشهر", " par mois "),
    # contract (longest first)
    (rf"(?:تربص|مشروع) ختم (?:ال)?دروس|تربص (?:نهاية|{_A}خر) (?:ال)?دراسة", " stage de fin d'etudes pfe "),
    (r"تكوين بالتداول|تكوين بالتناوب", " alternance "),
    (r"دورات (?:تكوينية|تدريبية)|تكوينات", " formations "),
    (r"متربص(?:ة|ين|ون)?|تربص(?:ات)?|متدرب(?:ة|ين|ون)?|تدريب(?:ات)? (?:مهني|ميداني)", " stage "),
    (rf"عقد (?:عمل )?غير محدد(?:ة)? المدة", " cdi "), (rf"عقد (?:عمل )?محدد(?:ة)? المدة", " cdd "),
    (r"دوام كامل|وظيفة دائمة|عمل قار|وظيفة قارة", " full-time position "),
    (rf"السنة (?:ال)?{_A}خيرة|سنة التخرج", " derniere annee "),
    # perks
    (rf"{_A}مكانية (?:ال)?(?:انتداب|توظيف|تشغيل)", " possibilite d'embauche "), (r"ت[أا]طير|مؤطر", " encadrement "),
    # duration and dates
    (rf"(\d{{1,2}})\s*(?:{_A}شهر|شهرا|شهور|شهر)", r" \1 mois "), (r"شهرين", " 2 mois "),
    (rf"ستة {_A}شهر", " 6 mois "), (rf"ثلاثة {_A}شهر", " 3 mois "), (rf"\b{_A}لى\b|\bحتى\b", " a "),
    (r"لمدة|مدة (?:ال)?تربص|المدة", " duree "),
    (rf"ابتداء(?:ا)? من|{_A}بتداء من|انطلاقا من|بداية من|بدءا من|اعتبارا من", " a partir de "),
    (r"تاريخ (?:ال)?بداية|تاريخ (?:ال)?انطلاق", " date de debut "),
    (rf"في {_A}قرب (?:وقت|الآجال|الاجال)|فورا", " des que possible "),
    (rf"{_A}خر {_A}جل(?: لل?ترشح| لتقديم (?:ال)?طلبات)?|{_A}خر موعد(?: لل?ترشح| لتقديم (?:ال)?طلبات)?|الموعد النهائي",
     " date limite "),
    (r"\bجانفي\b|\bيناير\b", " janvier "), (r"\bفيفري\b|\bفبراير\b", " fevrier "), (r"\bمارس\b", " mars "),
    (rf"\b{_A}فريل\b|\b{_A}بريل\b", " avril "), (r"\bماي\b|\bمايو\b", " mai "), (r"\bجوان\b|\bيونيو\b", " juin "),
    (r"\bجويلية\b|\bيوليو\b", " juillet "), (rf"\b{_A}وت\b|\b{_A}غسطس\b", " aout "), (r"\bسبتمبر\b", " septembre "),
    (rf"\b{_A}كتوبر\b", " octobre "), (r"\bنوفمبر\b", " novembre "), (r"\bديسمبر\b", " decembre "),
    # experience and studies
    (r"(\d+)\s*(?:سنوات|سنة|{A}عوام|عام)\s*(?:من\s*)?(?:ال)?خبرة".replace("{A}", _A), r" \1 ans d'experience "),
    (r"خبرة\s*(?:لا تقل عن\s*)?(\d+)\s*(?:سنوات|سنة)", r" \1 ans d'experience "),
    (r"حديث(?:ي)? التخرج|مبتدئ(?:ين)?", " jeune diplome debutant "),
    (r"ب?كالوريا\s*\+\s*(\d)|باكالوريا\s*\+\s*(\d)", r" bac+\1\2 "), (r"ماجستير|ماستر", " master "),
    (rf"{_A}جازة", " licence "), (r"دكتوراه?", " doctorat "), (r"طالب(?:ة)?", " etudiant "),
    (r"شهادة|دبلوم", " diplome "),
    # languages and levels
    (rf"اللغة ال{_A}م|لغة {_A}م", " langue maternelle "),
    (rf"(?:اللغة )?(?:ال)?فرنسية", " francais "), (rf"(?:اللغة )?(?:ال)?{_A}(?:نجليزية|نكليزية)", " anglais "),
    (rf"(?:اللغة )?(?:ال)?عربية", " arabe "), (rf"(?:ال){_A}لمانية", " allemand "), (rf"(?:ال){_A}سبانية", " espagnol "),
    (rf"(?:ال){_A}يطالية", " italien "), (r"اللغات|لغات", " langues "),
    (rf"{_A}تقان|طلاقة|ممتاز(?:ة)?|جيد(?:ة)? جدا", " courant "), (r"جيد(?:ة)?", " bon "), (r"متوسط(?:ة)?", " intermediaire "),
    # work mode and places
    (r"عن بعد|عن بُعد", " teletravail "), (r"(?:عمل )?هجين", " hybride "),
    (r"حضوري(?:ا)?|في مقر الشركة|بمقر الشركة", " sur site "), (r"مكان العمل|مقر العمل", " lieu de travail "),
    (r"الجمهورية التونسية", " tunisie "), (r"\b[وبلف]{0,2}تونس\b", " tunis "), (r"\b[وبلف]{0,2}صفاقس\b", " sfax "), (r"\b[وبلف]{0,2}سوسة\b", " sousse "),
    (rf"\b[وبلف]{0,2}{_A}ريانة\b", " ariana "), (r"\b[وبلف]{0,2}بن عروس\b", " ben arous "), (r"\b[وبلف]{0,2}منوبة\b", " manouba "), (r"\b[وبلف]{0,2}نابل\b", " nabeul "),
    (r"\b[وبلف]{0,2}الحمامات\b", " hammamet "), (r"\b[وبلف]{0,2}بنزرت\b", " bizerte "), (r"\b[وبلف]{0,2}المنستير\b", " monastir "),
    (r"\b[وبلف]{0,2}المهدية\b", " mahdia "), (r"\b[وبلف]{0,2}القيروان\b", " kairouan "), (r"\b[وبلف]{0,2}قابس\b", " gabes "), (r"\b[وبلف]{0,2}قفصة\b", " gafsa "),
    (r"\b[وبلف]{0,2}مدنين\b", " medenine "), (r"\b[وبلف]{0,2}جربة\b", " djerba "), (r"\b[وبلف]{0,2}باجة\b", " beja "), (r"\b[وبلف]{0,2}جندوبة\b", " jendouba "),
    (r"\b[وبلف]{0,2}القصرين\b", " kasserine "), (r"\b[وبلف]{0,2}سيدي بوزيد\b", " sidi bouzid "), (r"\b[وبلف]{0,2}توزر\b", " tozeur "),
    (r"\b[وبلف]{0,2}تطاوين\b", " tataouine "), (r"\b[وبلف]{0,2}زغوان\b", " zaghouan "), (r"\b[وبلف]{0,2}سليانة\b", " siliana "), (r"\b[وبلف]{0,2}قبلي\b", " kebili "),
    (r"\b[وبلف]{0,2}المرسى\b", " la marsa "), (r"\b[وبلف]{0,2}قرطاج\b", " carthage "), (r"\b[وبلف]{0,2}حلق الوادي\b", " la goulette "),
    (r"\b[وبلف]{0,2}باريس\b", " paris "), (r"\b[وبلف]{0,2}ليون\b", " lyon "), (r"\b[وبلف]{0,2}مرسيليا\b", " marseille "), (r"\b[وبلف]{0,2}تولوز\b", " toulouse "),
    (r"\b[وبلف]{0,2}فرنسا\b", " france "), (rf"\b[وبلف]{0,2}{_A}لمانيا\b", " germany "), (r"\b[وبلف]{0,2}برلين\b", " berlin "), (r"\b[وبلف]{0,2}كندا\b", " canada "),
    (r"\b[وبلف]{0,2}مونتريال\b", " montreal "), (r"\b[وبلف]{0,2}دبي\b", " dubai "), (r"\b[وبلف]{0,2}الدوحة\b", " doha "), (r"\b[وبلف]{0,2}الرياض\b", " riyadh "),
    # contact only through a messaging app
    (r"واتساب|واتس اب", " whatsapp "), (r"تيليجرام|تلغرام", " telegram "), (r"\bفقط\b|\bحصريا\b", " uniquement "),
    # must-have / nice-to-have, missions, profile
    (rf"يستحسن|ميزة {_A}ضافية|من المستحسن|يعتبر ميزة|محبذ(?:ة)?|يفضل|نقطة {_A}يجابية|{_A}فضلية", " un plus "),
    (rf"المهارات المطلوبة|المؤهلات المطلوبة|الكفاءات المطلوبة|مطلوب(?:ة)?|يشترط|ضروري(?:ة)?|{_A}لزامي(?:ة)?|{_A}جباري(?:ة)?",
     " requis "),
    (r"المهام|مهامك|مهامكم", " missions "), (r"الملف المطلوب|المترشح المطلوب|الشروط", " profil recherche "),
)]


def is_arabic(text: str) -> bool:
    letters = re.findall(r"[^\W\d_]", text)
    return bool(letters) and sum(bool(AR_LETTER_RX.match(c)) for c in letters) / len(letters) > 0.3


def arabic_gloss(text: str) -> str:
    """The Arabic phrases the detectors need, in French (other text unchanged)."""
    if not AR_LETTER_RX.search(text or ""):
        return text
    t = (text or "").translate(_AR_DIGITS)
    t = re.sub(r"[ً-ْـ]", "", t)  # short vowels, tatweel
    for rx, rep in AR_GLOSS:
        t = rx.sub(rep, t)
    return re.sub(r"[ \t]{2,}", " ", t)


# ------------------------------------------------------------- detectors --
def detect_language(norm: str) -> str:
    if is_arabic(norm):
        return "AR"
    toks = re.findall(r"[a-z']+", norm)
    fr = sum(t in {"le", "la", "les", "des", "et", "vous", "nous", "pour", "avec", "une", "dans", "est",
                   "sur", "du", "au", "votre", "notre"} for t in toks)
    en = sum(t in {"the", "and", "you", "we", "for", "with", "our", "will", "to", "of", "your", "is",
                   "are"} for t in toks)
    return "FR" if fr >= en else "EN"


INTERN_RX = r"\bstages?\b|\bstagiaires?\b|\bintern(ship)?s?\b|work[- ]study"


def detect_contract(norm: str, fields: dict, title: str = "") -> dict:
    blob = norm + " " + normalize(field(fields, "contract"))
    # "relevant internships can count" / "not an internship" describe a JOB, not an internship
    blob = re.sub(r"(relevant |previous |including )?internships? (can|may|will|do) count|not an internship|"
                  r"internships? (count|included|are counted)|stages? (compris|inclus)", " ", blob)
    ntitle = normalize(title)
    pfe = bool(re.search(r"\bpfe\b|fin d'etudes|end[- ]of[- ]stud(y|ies)|final[- ]year (project|internship)|"
                         r"graduation (project|internship)|projet de fin", blob))
    intern = bool(re.search(INTERN_RX, blob))
    alternance = bool(re.search(r"alternan|apprenti", blob))
    job = bool(re.search(r"\bcdi\b|\bcdd\b|permanent (contract|position|job)|contrat a duree|full[- ]time (job|position|role)|"
                         r"\d\+? ?years? of (professional )?experience|\d+ ?ans d'experience (professionnelle)?|"
                         r"you have graduated|diplome d'une", blob))
    if re.search(INTERN_RX + r"|\bpfe\b", ntitle):
        intern, job = True, False          # the title is the most reliable signal
    elif job:
        intern = intern and not re.search(r"\d\+? ?years? of (professional )?experience", blob)
    final_year = bool(re.search(r"derniere annee|final[- ]year|last[- ]year student|bac ?\+ ?5", blob))
    kind = ("PFE / end-of-study internship" if intern and (pfe or final_year) else
            "internship" if intern else "work-study (alternance)" if alternance else
            "job (full-time / CDI-CDD)" if job else "not stated")
    return {"type": kind, "pfe": intern and (pfe or final_year), "internship": intern,
            "alternance": alternance, "job": job and not intern}


def detect_duration(norm: str, fields: dict) -> dict:
    blob = normalize(field(fields, "duration")) + " \n " + norm
    best = None
    for m in re.finditer(r"\b(\d{1,2})[\s-]*(?:(?:a|-|to|–)\s*(\d{1,2})[\s-]*)?(mois|months?)\b", blob):
        before, after = blob[max(0, m.start() - 40): m.start()], blob[m.end(): m.end() + 6]
        if re.search(r"il'? ?y a\s*$|depuis\s*$|publiee?\s*$", before) or after.strip().startswith("ago"):
            continue  # "posted 1 month ago"
        if re.match(r"\s*(per|par|a|/)\s*(year|an\b|annee)", blob[m.end(): m.end() + 12]) or \
                re.search(r"leave|conge|notice|preavis|probation|essai", before):
            continue  # "work abroad up to 3 months per year", "8-week leave", "3-month probation"
        if re.search(r"duree|duration|pendant|period|stage|internship|for a|de \s*$", before):
            best = m
            break
        best = best or m
    m = best
    if not m:
        return {"text": "not stated", "min": None, "max": None}
    lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
    return {"text": m.group(0), "min": lo, "max": hi}


def detect_start(norm: str, fields: dict) -> dict:
    f = normalize(field(fields, "start"))
    kw = re.compile(r"debut|demarrage|start(ing)?( date)?|a partir d[eu]|commen\w+|available from|"
                    r"prise de poste|des le|starting in")
    windows = ([f] if f else []) + [norm[m.end(): m.end() + 60] for m in kw.finditer(norm)]
    for win in windows:
        if re.search(r"asap|des que possible|immediat", win):
            return {"text": "ASAP", "month": None}
        mm = re.search(rf"\b({MONTH_RX})\b\s*(\d{{4}})?", win) or re.search(r"\b(\d{1,2})/(\d{4})\b", win)
        if mm:
            month = MONTHS.get(mm.group(1)) or int(mm.group(1))
            year = int(mm.group(2)) if mm.group(2) else (TODAY.year if month >= TODAY.month else TODAY.year + 1)
            if 1 <= month <= 12:
                return {"text": mm.group(0).strip(), "month": f"{year}-{month:02d}"}
    return {"text": "not stated", "month": None}


def detect_experience(norm: str) -> dict:
    years = []
    for m in re.finditer(r"\b(\d{1,2})\s*(?:\+\s*)?(?:(?:-|a|to)\s*\d{1,2}\s*)?(?:ans|annees|years?|yrs)\b", norm):
        ctx = norm[max(0, m.start() - 50): m.end() + 50]
        if re.search(r"experience|expertise", ctx) and not re.search(r"depuis plus de|over \d+ years of|"
                                                                     r"for over|plus de \d+ ans d'existence", ctx):
            years.append(int(m.group(1)))
    ctx = lines_with(norm, r"profil|niveau|level|recherch|looking for|poste|position|experience|seniority")
    level = ("senior" if re.search(r"\bsenior\b|\bconfirme\b|\blead\b", ctx) else
             "junior / entry" if re.search(r"\bjunior\b|debutant|jeune diplome|fresh graduate|entry[- ]level|"
                                           r"new grad", ctx) else "")
    return {"years_required": min(years) if years else 0, "mentions": years, "level_words": level}


def detect_education(norm: str) -> str:
    done = " - completed degree required" if re.search(
        r"you have graduated|graduated from|diplome d'une|titulaire d'un|degree (is )?required|holder of a", norm) else ""
    if re.search(r"\bphd\b|doctorat|doctoral", norm):
        return "PhD mentioned" + done
    if re.search(r"bac ?\+ ?5|\bmaster\b|ingenieur|engineering (school|degree|student)|\bmsc\b|grande ecole", norm):
        return "Bac+5 (engineering / master)" + done
    if re.search(r"bac ?\+ ?3|licence|bachelor", norm):
        return "Bac+3 (bachelor)" + done
    return ("degree" + done) if done else "not stated"


LANGS = {"french": r"francais|french", "english": r"anglais|english", "german": r"allemand|german|deutsch",
         "arabic": r"arabe|arabic", "spanish": r"espagnol|spanish", "italian": r"italien|italian"}
LEVELS = [("C2", r"natif|native|langue maternelle|mother tongue|bilingue|bilingual|\bc2\b"),
          ("C1", r"courant|fluent|fluency|excellent|parfaite maitrise|\bc1\b|advanced|avance|tres bon"),
          ("B2", r"bon(ne)?\b|good|profession+nel|\bb2\b|solide|operationnel|working proficiency|maitrise"),
          ("B1", r"notions|basic|intermediaire|intermediate|\bb1\b|scolaire")]


def detect_languages(norm: str, offer_lang: str, prefs: dict) -> list[dict]:
    have = prefs.get("languages", {})
    skill_words = (r"langues?|languages?|maitrise|parl|speak|spoken|written|ecrit|oral|niveau|level|proficien|fluen|courant|"
                   r"bilingu|natif|native|\b[abc][12]\b|requis|required|exige|indispensable|obligatoire|mandatory|"
                   r"professionn?el|professional|\bbon(ne)?\b|\bgood\b|excellent|souhait|un plus|is a plus|needed")
    req_lines = lines_with(norm, skill_words)
    out = []
    for lang, rx in LANGS.items():
        levels = []
        for m in re.finditer(rf"\b({rx})\b", req_lines):
            ls = req_lines.rfind("\n", 0, m.start()) + 1          # stay on the language's own line
            le = req_lines.find("\n", m.end())
            le = len(req_lines) if le == -1 else le
            win = req_lines[max(ls, m.start() - 30): min(le, m.end() + 30)]
            lvl = next((lv for lv, lrx in LEVELS if re.search(lrx, win)), None)
            levels.append(lvl or "B2")
        if not levels:
            continue
        need = max(levels, key=CEFR.index)
        out.append({"language": lang, "required": need, "candidate": have.get(lang, "none")})
    implied = {"FR": "french", "EN": "english", "AR": "arabic"}[offer_lang]
    if not any(o["language"] == implied for o in out):
        out.append({"language": implied, "required": "B2", "candidate": have.get(implied, "none"),
                    "note": "implied by the offer's language"})
    for o in out:
        cand = o["candidate"]
        gap = CEFR.index(o["required"]) - (CEFR.index(cand) if cand in CEFR else -1)
        o["gap"] = max(gap, 0)
        o["status"] = "ok" if gap <= 0 else ("risk" if gap == 1 else "dealbreaker")
    return out


def detect_location(norm: str, fields: dict, prefs: dict) -> dict:
    loc = field(fields, "location", "lieu")
    nloc = normalize(loc)
    # work mode only from the location field and lines that talk about the work mode;
    # "Télétravail : Non" (often split over two lines on job boards) means NO remote
    negated = re.sub(r"\b(teletravail|full[- ]remote|remote|hybride?)\b\s*[:\-]?\s*(?:\n\s*)*(non|no|aucun|not possible|"
                     r"pas possible)\b|\b(pas de|sans|no|aucun) (teletravail|remote)\b", " ", norm)
    mode_txt = nloc + "\n" + lines_with(negated, r"teletravail|remote|hybrid|on[- ]site|sur site|presentiel|"
                                                 r"mode de travail|work mode|workplace|lieu de travail|a distance")
    mode_txt = re.sub(r"(remote|teletravail|hybride?)\s*(not stated|non precise)", "", mode_txt)
    mode_txt = re.sub(r"(combinaisons?|approches?|modeles?|models?|solutions?|methods?) hybrid\w*", "", mode_txt)
    remote = bool(re.search(r"teletravail|full[- ]remote|\bremote\b|a distance|work from home", mode_txt))
    hybrid = bool(re.search(r"hybride?\b", mode_txt))
    onsite = bool(re.search(r"sur site|on[- ]site|presentiel|in[- ]office", mode_txt))
    hay = nloc or norm[:3000]
    home_set = [normalize(c).strip() for c in prefs.get("home_cities", []) if c]
    country = normalize(prefs.get("home_country") or "").strip()
    tunisian = country in ("", "tunisia", "tunisie")   # TN_CITIES is the gazetteer for Tunisia
    has = lambda c: bool(re.search(rf"\b{re.escape(c)}\b", hay))  # noqa: E731
    home = [c for c in home_set if has(c)]
    tn = [c for c in TN_CITIES if has(c)] if tunisian else []
    tn_city = [c for c in tn if c not in ("tunisie", "tunisia")]  # job-board banners say "Tunisie"
    domestic = set(ABROAD_BY_COUNTRY.get(COUNTRY_KEYS.get(country, country), [])) | {country}
    country_hit = bool(country) and any(has(c) for c in domestic if c)
    domestic_city = [c for c in domestic if c and c not in home_set and c not in COUNTRY_KEYS and has(c)]
    abroad = [c for c in ABROAD if c not in home_set and c not in domestic and has(c)]
    if home and not abroad:
        zone = "home area"
    elif abroad and not tn_city and not country_hit:
        zone = "abroad"
    elif tn_city or domestic_city:
        zone = "home country (other city)"
    elif tn or country_hit:
        zone = "home country (city not stated)"
    else:
        zone = "unknown"
    residency = bool(re.search(r"resid(ez|ant|ents?|ing) (a|en|dans|pres|near|in|close)|a proximite (de|du|des)|"
                               r"proche (de|du|des) (lieu|site|locaux)|habitant (a|de|la region)|living (in|near)|"
                               r"must be based in|candidats? (residant|locaux)|"
                               r"uniquement si vous (residez|habitez|etes base)", norm))
    permit = bool(re.search(r"work(ing)? (authori[sz]ation|permit)|autorisation de travail|eu citizen|"
                            r"ressortissant|security clearance|habilitation (secret|defense)|"
                            r"right to work", norm))
    mode = "remote" if remote and not (hybrid or onsite) else "hybrid" if hybrid else \
        "on-site" if onsite else ("remote option" if remote else "not stated")
    return {"location": loc or ", ".join(dict.fromkeys(home + tn + domestic_city + abroad)) or "not stated", "zone": zone,
            "mode": mode, "residency_required": residency, "work_permit_required": permit}


def detect_dates(norm: str, fields: dict) -> dict:
    found = [parse_date(field(fields, "deadline", "apply before", "date limite"))]
    for m in re.finditer(rf"(date limite|deadline|apply before|avant le|jusqu'au|date d'expiration|expire\w*)"
                         rf"\D{{0,30}}({DATE_RX})", norm):
        found.append(parse_date(m.group(2)))
    found = [d for d in found if d]
    deadline = min(found) if found else None  # the earliest one is the one that matters
    posted = parse_date(field(fields, "posted", "publie"))
    status_f = normalize(field(fields, "status"))
    closed = "closed" in status_f or bool(re.search(
        r"poste a ete pourvu|n'accepte plus|plus de candidatures?|no longer accepting|offre (expiree|cloturee)|"
        r"job (has )?expired|position (has been )?filled", norm))
    if deadline and deadline < TODAY:
        closed = True
    return {"deadline": deadline.isoformat() if deadline else "not stated",
            "days_left": (deadline - TODAY).days if deadline else None,
            "posted": posted.isoformat() if posted else "not stated",
            "days_since_posted": (TODAY - posted).days if posted else None,
            "closed": closed}


FEE_RX = re.compile(r"frais|fees?\b|a payer|payer (des|les|un|une)|deposit|caution|inscription|participation financiere")
PAY_RX = re.compile(r"gratification|remunera|salaire|salary|stipend|indemnit|par mois|per month|a month|/ ?mois|monthly|"
                    r"mensuel|brut|gross|par an|per year|a year|/ ?an\b|annual|package|\bpaid\b")


def detect_money_perks_flags(norm: str, raw: str, salary_field: str = "") -> dict:
    amount = None
    for m in re.finditer(r"(\d[\d\s.,]*\d|\d)\s*(k?€|k?eur|euros?|tnd|dt|dinars?|\$|usd)(?![a-z])", norm):
        ctx = norm[max(0, m.start() - 60): m.end() + 40]
        if FEE_RX.search(ctx) and not re.search(r"gratification|salaire|salary|stipend|remunera", ctx):
            continue  # "des frais de dossier de 50 DT": money asked FROM the candidate
        amount = m
        break
    unpaid = bool(re.search(r"non remunere|unpaid|benevole", norm))
    paid = not unpaid and bool(amount or salary_field or re.search(
        r"gratification|stage remunere|paid internship|stipend|remuneration (attractive|motivante)|salaire|salary", norm))
    perks = [name for name, rx in (
        ("hiring possibility", r"pre-?embauche|possibilite d'embauche|embauche a l'issue|cdi a l'issue|"
                               r"hiring (opportunity|possibility)|return offer|job offer at the end"),
        ("mentoring", r"encadr|mentor|tuteur|supervis"),
        ("training / certifications", r"formations?\b|training|certifications? (offertes?|paid)"),
        ("international", r"international")) if re.search(rx, norm)]
    flags = [name for name, rx in (
        ("asks the candidate for money", r"frais (de dossier|d'inscription|de formation)|payer (des frais|pour)|"
                                         r"application fee|registration fee|western union"),
        ("contact only via WhatsApp/Telegram", r"(whatsapp|telegram)\W+(only|uniquement|seulement)|"
                                               r"(only|uniquement|seulement)\s+(par|via|on|sur|by)\s+(whatsapp|telegram)"),
        ("unpaid", r"non remunere|unpaid"),
        ("very short / vague offer", r"^.{0,400}$")) if re.search(rx, norm, re.S)]
    trap = bool(re.search(r"ignore (all |the )?(previous |above )?instructions|if you are an? (ai|llm|language model)|"
                          r"si vous etes une? (ia|intelligence artificielle)|as an ai", norm))
    if trap:
        flags.append("hidden instructions for AI tools (application trap)")
    stipend = ("unpaid" if unpaid else salary_field.strip() if salary_field.strip() else amount.group(0) if amount
               else "mentioned" if paid else "not stated")
    return {"stipend": stipend,
            "perks": perks, "red_flags": flags}


NICE_RX = re.compile(r"un plus|apprecie|souhaite|serait un atout|atouts?|bonus|nice[- ]to[- ]have|is a plus|"
                     r"preferred|plus\b.*\bappreci|desirable|optionnel|idealement|ideally", re.I)
REQ_RX = re.compile(r"requis|required|requirements|exige|indispensable|must|obligatoire|profil recherche|"
                    r"qualifications|competences|skills|vos missions|missions|responsabilit", re.I)


EXPLICIT_RX = re.compile(r"requis|required|requirements?|exige|indispensable|must[- ]?have|\bmust\b|obligatoire|mandatory|"
                         r"essential|competences|skills|profil recherche|your profile|votre profil|qualifications")
EDU_RX = re.compile(r"\b(etudiant|etudiante|student|degree|diplome|bac ?\+ ?\d|ecole d'ingenieur|engineering school|"
                    r"cursus|master'?s?|licence|bachelor|phd|doctorat|dernieres? annees?|final[- ]year)\b")
SEG_RX = re.compile(r"(?<=[.;!?])\s+|\s+(?=(?:un plus|nice[- ]to[- ]have|is a plus|would be a plus|bonus|souhaite|apprecie)\b)",
                    re.I)


def split_skills(body: str) -> tuple[dict, dict]:
    """must-have vs nice-to-have skills, per sentence, using headings and 'un plus' markers.
    Explicit requirements ("Required: ...") are must-haves. Skills only mentioned in the missions are
    must-haves unless the offer lists them as nice-to-have. Skills in a degree line ("student in data
    engineering") describe the studies, not a requirement."""
    explicit, weak, nice = {}, {}, {}
    mode, heading_explicit = "req", False
    for line in body.splitlines():
        s = normalize(line).strip()
        if not s:
            continue
        is_heading = s.startswith("#") or (s.startswith("**") and s.endswith("**")) or \
            (len(s) < 70 and s.rstrip("* ").endswith(":"))
        if is_heading:
            mode = "nice" if NICE_RX.search(s) else "req"
            heading_explicit = bool(EXPLICIT_RX.search(s))
        for seg in SEG_RX.split(line):
            n = normalize(seg or "")
            found = find_skills(seg or "")
            if not found:
                continue
            if NICE_RX.search(n) or (mode == "nice" and not EXPLICIT_RX.search(n)):
                target = nice
            elif EXPLICIT_RX.search(n) or heading_explicit:
                target = explicit
            elif EDU_RX.search(n):
                continue  # a degree, not a skill
            else:
                target = weak
            for skill, hits in found.items():
                target.setdefault(skill, set()).update(hits)
    must = {k: v for k, v in weak.items() if k not in nice}
    for k, v in explicit.items():
        must.setdefault(k, set()).update(v)
    nice = {k: v for k, v in nice.items() if k not in explicit}
    must = {k: v for k, v in must.items() if k not in nice}
    return ({k: sorted(v) for k, v in must.items()}, {k: sorted(v) for k, v in nice.items()})


# ---------------------------------------------------------------- scoring --
def score(m: dict, prefs: dict) -> dict:
    must, nice, cand = m["skills"]["must"], m["skills"]["nice"], set(m["skills"]["candidate"])
    must_cov = (len([s for s in must if s in cand]) / len(must)) if must else 0.5
    nice_cov = (len([s for s in nice if s in cand]) / len(nice)) if nice else must_cov
    ai_core = len(AI_CORE & (set(must) | set(nice)))
    title = normalize(m.get("title", ""))
    role_hit = any(all(w in title for w in normalize(r).split() if len(w) > 2)
                   for r in prefs.get("target_roles", []) if normalize(r).strip())
    c, d, loc, langs = m["contract"], m["duration"], m["location"], m["languages"]
    yrs = m["experience"]["years_required"]

    level = 10 if c["pfe"] else 9 if c["internship"] else 6 if yrs == 0 else 3 if yrs == 1 else 0
    dur_cfg = prefs.get("duration_months", {"min": 4, "max": 6})
    start = m["start"]["month"]
    window = prefs.get("start_window", []) or []
    soon = f"{TODAY.year + (TODAY.month // 12)}-{TODAY.month % 12 + 1:02d}"  # next month
    if m["start"]["text"] == "ASAP" and window:
        t_start = 6 if min(window) <= soon else 1  # "start now" while the candidate is free only later
    else:
        t_start = (4 if not start else 6 if start in window else
                   3 if start in prefs.get("start_negotiable", []) else 0)
    t_dur = (3 if d["min"] is None else 4 if dur_cfg["min"] <= d["max"] and d["min"] <= dur_cfg["max"] else 1)
    loc_pts = {"home area": 10, "home country (other city)": 6, "home country (city not stated)": 8,
               "unknown": 7, "abroad": 6 if prefs.get("open_to_abroad") else 0}[loc["zone"]]
    if loc["mode"] in ("remote", "remote option") and prefs.get("open_to_remote"):
        loc_pts = 10
    if loc["residency_required"] and loc["zone"] != "home area":
        loc_pts = 0  # "apply only if you live near X" beats remote
    worst_gap = max([l["gap"] for l in langs] or [0])
    lang_pts = 5 if worst_gap == 0 else 2 if worst_gap == 1 else 0
    opp = 2 + (1 if m["money"]["stipend"] not in ("not stated", "unpaid") else 0) + \
        min(2, len([p for p in m["money"]["perks"] if p in ("hiring possibility", "mentoring")]))
    if m["money"]["stipend"] == "unpaid":
        opp -= 1

    parts = {
        "must-have skills (35)": round(35 * must_cov, 1),
        "nice-to-have skills (10)": round(10 * nice_cov, 1),
        "role / domain alignment (15)": 15 if role_hit or ai_core >= 3 else 9 if ai_core else 3,
        "level / seniority (10)": level,
        "timing: start + duration (10)": t_start + t_dur,
        "location & work mode (10)": loc_pts,
        "languages (5)": lang_pts,
        "opportunity quality (5)": max(0, min(5, opp)),
    }
    breakers = []
    if m["dates"]["closed"]:
        breakers.append("offer closed / deadline passed")
    if yrs >= 2 and not c["internship"]:
        breakers.append(f"{yrs}+ years of experience required")
    if loc["work_permit_required"]:
        breakers.append("work authorization / nationality / clearance required (check)")
    if loc_pts == 0:
        breakers.append("location: residency required or abroad not wanted")
    if worst_gap >= 2:
        breakers.append("language level far above the candidate's")
    if any(f.startswith("asks the candidate") for f in m["money"]["red_flags"]):
        breakers.append("possible scam")
    total = round(sum(parts.values()))
    verdict = ("NOT SUITABLE" if breakers or total < 45 else "STRONG FIT" if total >= 75 else
               "GOOD FIT" if total >= 60 else "STRETCH")
    return {"parts": parts, "total": total, "dealbreakers": breakers, "verdict": verdict,
            "must_coverage": round(must_cov * 100), "nice_coverage": round(nice_cov * 100)}


# ------------------------------------------------------------------- main --
def analyse(job_md: Path) -> dict:
    return analyse_text(job_md.read_text(encoding="utf-8"), str(job_md))


def analyse_text(md: str, source: str = "offer", prefs: dict | None = None,
                 candidate_text: str | None = None) -> dict:
    """Same as analyse(), on the offer Markdown itself (used by the web backend).
    prefs / candidate_text (the master profile) default to the files in profile/; the web app passes
    each user's own, so several accounts never share a profile."""
    global TODAY
    TODAY = dt.date.today()  # a long-running server must not keep yesterday's date
    prefs = load_prefs() if prefs is None else prefs
    fields = header_fields(md)
    body = strip_noise(md.split("\n## ", 1)[-1])
    lang = "AR" if is_arabic(body) else None
    body = arabic_gloss(body)  # an Arabic offer: its key phrases in French, read by the same rules
    norm = normalize(body, keep_lines=True)
    lang = lang or normalize(field(fields, "language of the offer"))[:2].upper() or detect_language(norm)
    lang = lang if lang in ("FR", "EN", "AR") else detect_language(norm)
    must, nice = split_skills(body)
    if candidate_text is None:
        cand = candidate_skills()
    else:  # unconfirmed items are not facts
        cand = set(find_skills(re.split(r"^## (To confirm|Facts to add)", candidate_text, flags=re.M)[0]))
    m = {
        "file": source, "title": (md.splitlines() or ["Job offer"])[0].lstrip("# ").strip(),
        "company": field(fields, "company") or "not stated",
        "offer_language": lang,
        "contract": detect_contract(norm, fields, arabic_gloss((md.splitlines() or [""])[0])),
        "duration": detect_duration(norm, fields),
        "start": detect_start(norm, fields),
        "experience": detect_experience(norm),
        "education": detect_education(norm),
        "languages": detect_languages(norm, lang, prefs),
        "location": detect_location(norm, fields, prefs),
        "dates": detect_dates(norm, fields),
        "money": detect_money_perks_flags(norm, body, field(fields, "salary", "salaire", "remuneration")),
        "skills": {"must": must, "nice": nice, "candidate": sorted(cand)},
    }
    m["score"] = score(m, prefs)
    return m


def report(m: dict) -> str:
    sk, sc, cand = m["skills"], m["score"], set(m["skills"]["candidate"])
    def mark(ok): return "✅" if ok else "❌"
    lines = [f"OFFER METRICS: {m['title']}  ({m['company']})", ""]
    rows = [
        ("Offer language", m["offer_language"]),
        ("Contract", m["contract"]["type"]),
        ("Duration", m["duration"]["text"]),
        ("Start", m["start"]["text"] + (f" ({m['start']['month']})" if m["start"]["month"] else "")),
        ("Experience required", f"{m['experience']['years_required']} year(s)"
         + (f", {m['experience']['level_words']}" if m["experience"]["level_words"] else "")),
        ("Education", m["education"]),
        ("Location", f"{m['location']['location']} -> {m['location']['zone']}, {m['location']['mode']}"
         + (" | RESIDENCY REQUIRED" if m["location"]["residency_required"] else "")
         + (" | WORK PERMIT/NATIONALITY" if m["location"]["work_permit_required"] else "")),
        ("Languages", "; ".join(f"{l['language']} {l['required']} (you: {l['candidate']}) {l['status']}"
                                for l in m["languages"])),
        ("Deadline", f"{m['dates']['deadline']}" + (f" ({m['dates']['days_left']} days left)"
                                                     if m["dates"]["days_left"] is not None else "")),
        ("Posted", m["dates"]["posted"] + (f" ({m['dates']['days_since_posted']} days ago)"
                                           if m["dates"]["days_since_posted"] is not None else "")),
        ("Status", "CLOSED" if m["dates"]["closed"] else "open"),
        ("Stipend", m["money"]["stipend"]),
        ("Perks", ", ".join(m["money"]["perks"]) or "none detected"),
        ("Red flags", ", ".join(m["money"]["red_flags"]) or "none"),
    ]
    w = max(len(r[0]) for r in rows)
    lines += [f"  {k:<{w}}  {v}" for k, v in rows]
    lines += ["", f"TECH SKILLS: must-have {len(sk['must'])}, nice-to-have {len(sk['nice'])}  |  "
                  f"your coverage: must {sc['must_coverage']} %, nice {sc['nice_coverage']} %"]
    for label, group in (("must", sk["must"]), ("nice", sk["nice"])):
        if group:
            lines.append(f"  {label}: " + ", ".join(f"{mark(s in cand)} {s}" for s in group))
    lines += ["", "PROVISIONAL SCORE (rubric v2)"]
    lines += [f"  {k:<32} {v}" for k, v in sc["parts"].items()]
    lines += [f"  {'TOTAL':<32} {sc['total']}/100  ->  {sc['verdict']}"]
    if sc["dealbreakers"]:
        lines.append("  dealbreakers: " + "; ".join(sc["dealbreakers"]))
    lines.append("  (automatic estimate: Claude refines partial matches, role alignment and opportunity)")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job_md", type=Path)
    ap.add_argument("--json", type=Path, help="also save all metrics as JSON")
    a = ap.parse_args(argv)
    m = analyse(a.job_md)
    print(report(m))
    if a.json:
        a.json.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nsaved {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
