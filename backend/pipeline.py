"""The two pipelines of the app.

1. extract_profile: uploaded CVs (FR + EN) -> tools/cv_extract.py (rules, no AI) -> profile/ files
                    (+ checks of the current CV); a missing language is translated by Grok if a key is set
2. apply_offer:     offer -> metrics -> Grok assessment -> Grok CV + letter -> tests and fix loop
                    (cv_builder, ats_check, recruiter_review, text_check) -> Grok recruiter feedback
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import re
import time
import unicodedata
import urllib.error
from pathlib import Path
import shutil
from urllib.parse import urlparse

from . import grok, prompts, script_ai
from . import profile_store as store
from .db import DB, clean
from .documents import DocumentError, read_document
from .jobs import Job, PipelineError
from .letter_pdf import build_letter, letter_lines

import ats_check  # noqa: E402  (tools/, see paths.py)
import cv_builder  # noqa: E402
import cv_extract  # noqa: E402
import fetch_job  # noqa: E402
import offer_metrics  # noqa: E402
import recruiter_review  # noqa: E402
import text_check  # noqa: E402
from skills_taxonomy import keyword_in, normalize  # noqa: E402

MAX_FIX_ROUNDS = 2
SECTION_TYPES = ("summary", "experience", "education", "projects", "skills", "list", "text")
LANG_NAME = prompts.LANG_NAME
VERDICT_EMOJI = {"STRONG FIT": "✅", "GOOD FIT": "🟢", "STRETCH": "🟠", "NOT SUITABLE": "❌"}


def today() -> str:
    return dt.date.today().isoformat()


def ai() -> str:
    """Name of the model provider in use (Grok, Groq, Local, or "The script"), for messages."""
    return "The script" if grok.is_script() else grok.provider()["short"]


# ================================================================ cleaning ====
def _s(v) -> str:
    return str(v).strip() if v is not None else ""


def polish(text: str, lang: str) -> str:
    """Safe, mechanical fixes of the house style (the rest is fixed by Grok in the fix loop)."""
    t = _s(text)
    t = t.replace("’", "'") if lang == "en" else re.sub(r"(?<=\w)'(?=\w)", "’", t)  # one apostrophe style
    t = re.sub(r"\s*[;؛]\s*", "، " if lang == "ar" else ", ", t)  # no semicolons
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\s+([,)])", r"\1", t)
    t = re.sub(r"\(\s+", "(", t)
    t = re.sub(r"\s+\.(?=\s|$)", ".", t)
    if lang in ("en", "ar"):
        t = re.sub(r"(\d)[   ]+%", r"\1%", t)
    else:
        t = re.sub(r"(\d)%", r"\1 %", t)
    return t.strip()


def _url_for(text: str) -> str:
    t = text.strip()
    if re.fullmatch(r"[\w.+-]+@[\w-]+\.[\w.-]+", t):
        return f"mailto:{t}"
    digits = re.sub(r"[^\d+]", "", t)
    if re.fullmatch(r"\+?[\d\s().-]{8,}", t) and len(digits) >= 8:
        return f"tel:{digits}"
    if re.match(r"(https?://)?(www\.)?[\w-]+(\.[\w-]+)+(/\S*)?$", t) and "." in t and " " not in t:
        return t if t.startswith("http") else f"https://{t}"
    return ""


def clean_contact(raw) -> list[list[dict]]:
    if isinstance(raw, dict):
        raw = [[{"text": v} for v in raw.values() if isinstance(v, str)]]
    if isinstance(raw, list) and raw and not any(isinstance(x, list) for x in raw):
        raw = [raw]  # a flat list of items is one line (re-split by 3 below)
    items: list[list[dict]] = []
    for line in raw if isinstance(raw, list) else []:
        line = line if isinstance(line, list) else [line]
        out = []
        for it in line:
            it = {"text": it} if isinstance(it, str) else it
            if not isinstance(it, dict) or not _s(it.get("text")):
                continue
            text = re.sub(r"^(https?://)?(www\.)?", "", _s(it["text"])).rstrip("/")
            url = _s(it.get("url")) or _url_for(_s(it["text"]))
            out.append({"text": text, "url": url} if url else {"text": text})
        if out:
            items.append(out)
    lines = []
    for line in items:  # max 3 items per line, or the header overflows
        lines += [line[i:i + 3] for i in range(0, len(line), 3)]
    return lines[:3]


def _items(v) -> str:
    if isinstance(v, list):
        return ", ".join(_s(x) for x in v if _s(x))
    return _s(v)


def _ar_items(items: str, lang: str, label=None) -> str:
    """Arabic CV: tool lists use "," like the other languages (every check splits skills on ","); the
    spoken-languages group keeps the Arabic comma, it is a sentence."""
    if lang != "ar" or normalize(_s(label)).strip() in ("اللغات", "لغات", "اللغات المحكية"):
        return items
    return re.sub(r"\s*،\s*", ", ", items)


def clean_cv(raw, lang: str, *, base_cv: dict | None = None, target: str | None = None,
             tailored: bool = False) -> dict:
    """Coerce a CV JSON from Grok into the exact cv_builder schema."""
    if not isinstance(raw, dict) or not isinstance(raw.get("sections"), list) or not raw["sections"]:
        raise PipelineError(f"{ai()} returned a CV without any section. Please try again.")
    meta = raw.get("meta") if isinstance(raw.get("meta"), dict) else {}
    font = meta.get("font") if meta.get("font") in cv_builder.FONT_SETS else "palatino"
    fix = (lambda t: polish(t, lang)) if tailored else _s  # noqa: E731
    cv = {
        "meta": {"language": lang, "font": font,
                 "target": target or _s(meta.get("target")) or f"Base CV ({LANG_NAME[lang]})"},
        "name": _s((base_cv or raw).get("name")),
        "headline": fix(raw.get("headline")),
        "contact": (base_cv or {}).get("contact") if base_cv else clean_contact(raw.get("contact")),
        "sections": [],
    }
    if not cv["name"]:
        raise PipelineError("No name found in the CV. Check that the file is your CV.")

    def bullets(v, period: bool):
        out = [fix(b) for b in (v if isinstance(v, list) else [v] if _s(v) else []) if _s(b)]
        if period:
            out = [b if b.endswith((".", "!", "?")) else b + "." for b in out]
        return out

    for sec in raw["sections"]:
        if not isinstance(sec, dict) or sec.get("type") not in SECTION_TYPES:
            continue
        kind = sec["type"]
        s = {"type": kind, "title": _s(sec.get("title"))}
        if kind in ("summary", "text"):
            s["text"] = fix(sec.get("text"))
            ok = bool(s["text"])
        elif kind in ("experience", "education"):
            s["entries"] = [{"org": fix(e.get("org")), "role": fix(e.get("role")), "dates": _s(e.get("dates")),
                             "location": fix(e.get("location")),
                             "bullets": bullets(e.get("bullets"), tailored and kind == "experience")}
                            for e in sec.get("entries") or [] if isinstance(e, dict) and _s(e.get("org"))]
            ok = bool(s["entries"])
        elif kind == "projects":
            s["entries"] = []
            for p in sec.get("entries") or []:
                if not isinstance(p, dict) or not _s(p.get("name")):
                    continue
                e = {"name": fix(p.get("name"))}
                for k in ("role", "dates"):
                    if _s(p.get(k)):
                        e[k] = fix(p.get(k))
                if _s(p.get("text")):
                    e["text"] = fix(p.get("text"))
                if _items(p.get("tech")):
                    e["tech"] = _ar_items(fix(_items(p.get("tech"))), lang)
                if p.get("bullets"):
                    e["bullets"] = bullets(p.get("bullets"), tailored)
                s["entries"].append(e)
            ok = bool(s["entries"])
        elif kind == "skills":
            s["groups"] = [{"label": fix(g.get("label")), "items": _ar_items(fix(_items(g.get("items"))), lang, g.get("label"))}
                           for g in sec.get("groups") or [] if isinstance(g, dict) and _items(g.get("items"))]
            ok = bool(s["groups"])
        else:  # list
            s["items"] = [fix(i) for i in sec.get("items") or [] if _s(i)]
            ok = bool(s["items"])
        if ok:
            cv["sections"].append(s)
    if not cv["sections"]:
        raise PipelineError(f"{ai()} returned a CV without usable sections. Please try again.")
    return cv


def clean_letter(raw: dict, cv: dict, lang: str) -> dict:
    paras = [polish(p, lang) for p in (raw.get("paragraphs") or []) if _s(p)]
    if not paras:
        raise PipelineError(f"{ai()} returned an empty motivation letter. Please try again.")
    default_greet = {"fr": "Madame, Monsieur,", "ar": "تحية طيبة وبعد،"}.get(lang, "Dear Hiring Manager,")
    default_close = {"fr": "Je vous prie d'agréer, Madame, Monsieur, l'expression de mes salutations distinguées.",
                     "ar": "وتفضلوا بقبول فائق عبارات التقدير والاحترام."}.get(lang, "Kind regards,")
    return {
        "subject": polish(raw.get("subject"), lang),
        "recipient": [polish(x, lang) for x in (raw.get("recipient") or []) if _s(x)][:4],
        "greeting": polish(raw.get("greeting"), lang) or default_greet,
        "paragraphs": paras,
        "closing": polish(raw.get("closing"), lang) or default_close,
        "signature": cv.get("name", ""),
    }


def slugify(text: str, n: int = 40) -> str:
    t = unicodedata.normalize("NFKD", _s(text)).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return t[:n].strip("-") or "offer"


async def unique_slug(uid: str, base: str) -> str:
    slug, i = slugify(base), 2
    while (store.output_dir(uid) / slug).exists() or \
            await DB.applications.find_one({"user_id": uid, "slug": slug}, {"_id": 1}):
        slug = f"{slugify(base, 36)}-{i}"
        i += 1
    return slug


def pdf_url(slug: str, kind: str) -> str:
    return f"/api/applications/{slug}/{kind}.pdf?v={int(time.time())}"


# ========================================================== verification ====
def _cv_strings(node, skip=("meta", "url", "contact")):
    if isinstance(node, str):
        yield node
    elif isinstance(node, list):
        for x in node:
            yield from _cv_strings(x, skip)
    elif isinstance(node, dict):
        for k, v in node.items():
            if k not in skip:
                yield from _cv_strings(v, skip)


def _numbers(text: str) -> set[str]:
    t = re.sub(r"(?<=\d)[ ,.  ](?=\d{3}\b)", "", text)  # 10,000 / 10 000 -> 10000
    out = set()
    for n in re.findall(r"\d+(?:[.,]\d+)?", t):
        n = n.replace(",", ".")
        out.add(str(int(n)) if n.isdigit() else n)
    return out


def unverified_numbers(cv: dict, source_text: str) -> list[str]:
    """Numbers in the extracted CV that do not appear in the source (possible invention)."""
    src = _numbers(source_text)
    found = _numbers(" ".join(_cv_strings(cv)))
    return sorted(n for n in found - src if not (n.isdigit() and int(n) <= 31))


def evaluate_cv(content: dict, pdf: Path, must: list[str], nice: list[str], base: dict | None,
                role: str | None) -> dict:
    try:
        pages, scale, layout = cv_builder.build_report(content, pdf)
    except SystemExit as exc:  # missing font, unknown section type
        raise PipelineError(f"Could not build the CV PDF: {exc}") from exc
    ats = ats_check.check(pdf, content, must, nice, base)
    rec = recruiter_review.check(content, role or None)
    tc = text_check.check_content(content)
    errors = [i for i in tc.issues if i["severity"] == "error"]
    fails = [c for c in ats["checks"] + rec["checks"] if c["status"] == "FAIL"]
    passed = (pages == 1 and not layout and ats["score"] >= 85 and rec["score"] >= 85
              and not fails and not errors)
    return {"pages": pages, "scale": scale, "layout_warnings": layout, "ats": ats, "recruiter": rec,
            "text": {"errors": len(errors), "warnings": len(tc.issues) - len(errors), "issues": tc.issues},
            "fails": len(fails), "passed": passed}


def _rank(rep: dict) -> tuple:
    return (rep["pages"] == 1, -rep["text"]["errors"], -rep["fails"],
            rep["ats"]["score"] + rep["recruiter"]["score"], rep["scale"])


def cv_issues(rep: dict, have_text: str) -> list[str]:
    out = []
    if rep["pages"] > 1:
        out.append(f"The CV is {rep['pages']} pages even at 90% scale. Cut content until it fits ONE page: least "
                   "relevant project first, then old or unrelated entries, extra certifications, long bullets.")
    elif rep["scale"] < 0.97:
        out.append(f"The CV only fits one page when shrunk to {rep['scale']:.0%}. Shorten it slightly.")
    out += rep["layout_warnings"]
    for i in rep["text"]["issues"]:
        if i["severity"] == "error":
            out.append(f"Language: [{i['where']}] {i['message']} -> {i['excerpt']}")
    for c in rep["recruiter"]["checks"]:
        if c["status"] in ("WARN", "FAIL"):
            out.append(f"Recruiter check '{c['check']}' ({c['status']}): {c['detail']}")
    for c in rep["ats"]["checks"]:
        if c["status"] in ("WARN", "FAIL") and "keyword" not in c["check"].lower():
            out.append(f"ATS check '{c['check']}' ({c['status']}): {c['detail']}")
    weak = (rep["ats"].get("bullets") or {}).get("weak_starts") or []
    if weak:
        out.append("Bullets that do not start with a strong action verb: " + " | ".join(weak))
    missing = rep["ats"]["keywords"]["must_missing"]
    true_missing = [k for k in missing if keyword_in(k, have_text)]
    if true_missing:
        out.append("Must-have keywords the candidate HAS (they are in the facts) but the CV does not show: "
                   + ", ".join(true_missing) + ". Add them in context, with this exact spelling.")
    gaps = [k for k in missing if k not in true_missing]
    if gaps:
        out.append("Do NOT add these keywords (the candidate does not have them): " + ", ".join(gaps))
    return out[:30]


def trim_once(cv: dict) -> str | None:
    """Remove the least valuable thing left (last resort when Grok could not reach one page)."""
    secs = cv["sections"]
    for s in secs:
        if s["type"] == "projects" and len(s["entries"]) > 1:
            return "project: " + s["entries"].pop()["name"]
    for s in secs:
        if s["type"] == "list" and len(s["items"]) > 2:
            return "list item: " + s["items"].pop()
    entries = [e for s in secs if s["type"] == "experience" for e in s["entries"] if len(e.get("bullets", [])) > 1]
    if entries:
        e = max(entries, key=lambda x: len(x["bullets"]))
        return f"bullet of {e['org']}: " + e["bullets"].pop()[:60]
    for i, s in enumerate(secs):
        if s["type"] == "text":
            secs.pop(i)
            return "section: " + s["title"]
    return None


def text_errors(text: str, lang: str, name: str) -> tuple[list[dict], dict]:
    c = text_check.check_text(text, lang, name)
    errs = [i for i in c.issues if i["severity"] == "error"]
    return errs, {"errors": len(errs), "warnings": len(c.issues) - len(errs), "issues": c.issues}


def letter_errors(letter: dict, lang: str, name: str) -> tuple[list[dict], dict]:
    """Same check as `text_check.py --file letter_<slug>.txt` (the subject line counts as a title)."""
    return text_errors("\n".join(letter_lines(letter, lang)), lang, name)


def _issue_lines(errs: list[dict]) -> list[str]:
    return [f"[{i['where']}] {i['message']} -> {i['excerpt']}" for i in errs]


# ============================================================== extraction ====
EXTRACT_STEPS = [("read", "Read the uploaded CVs"),
                 ("extract", "Extract your information (script, no AI)"),
                 ("translate", "Create a missing language version"),
                 ("save", "Save your profile and test your current CV")]


async def extract_profile(job: Job, uid: str, uploads: dict[str, tuple[str, bytes, str]]) -> dict:
    job.start("read")
    docs: dict[str, dict] = {}
    for lang, (fn, data, _type) in uploads.items():
        try:
            docs[lang] = read_document(fn, data)
        except DocumentError as exc:
            raise PipelineError(str(exc)) from exc
    if not docs:
        raise PipelineError("Upload at least one CV (French or English).")
    job.done("read", " · ".join(f"{l.upper()}: {d['pages']} page(s), {len(d['text']):,} characters"
                                for l, d in docs.items()))

    # The CVs are read by rules (tools/cv_extract.py): layout, section titles, entries, dates.
    # Nothing is sent to the AI and the CV's wording is copied as it is.
    usage: dict = {}
    job.start("extract", "Reading the sections of your CV" + ("s" if len(docs) > 1 else "") + "…")
    results: dict[str, dict] = {}
    warnings: list[str] = []
    for lang, (fn, data, _type) in uploads.items():
        try:
            res = await asyncio.to_thread(cv_extract.extract, fn, data, lang, docs[lang]["links"])
        except cv_extract.ExtractError as exc:
            raise PipelineError(str(exc)) from exc
        res["cv"] = clean_cv(res["cv"], lang)
        results[lang] = res
        warnings += [f"{LANG_NAME[lang]} CV: {w}" for w in res["warnings"]]
        odd = unverified_numbers(res["cv"], docs[lang]["text"])
        if odd:
            warnings.append(f"{LANG_NAME[lang]} CV: these numbers are not in your file, check them: {', '.join(odd)}")
    cvs = {lang: r["cv"] for lang, r in results.items()}
    # the fact sheet is built from the French and English CVs (the Arabic one is only used for Arabic CVs)
    facts = cv_extract.build_facts({l: r for l, r in results.items() if l in ("fr", "en")}, dt.date.today())
    first = cvs.get("en") or cvs.get("fr")
    n_exp = sum(len(s["entries"]) for s in first["sections"] if s["type"] == "experience")
    n_proj = sum(len(s["entries"]) for s in first["sections"] if s["type"] == "projects")
    job.done("extract", f"{first['name']}: {n_exp} experience entries, {n_proj} projects, "
                        f"{len(first['sections'])} sections")

    missing = [lang for lang in ("fr", "en") if lang not in cvs]
    translated_by = None
    sources = {LANG_NAME[l]: docs[l]["filename"] for l in docs}
    if missing:
        src = "en" if "en" in cvs else "fr"
        job.start("translate", f"Creating the {', '.join(LANG_NAME[l] for l in missing)} version…")
        for lang in missing:
            cv = None
            if grok.configured() and not grok.is_script():  # a translation needs a model (key or local)
                try:
                    raw = await grok.chat_json(prompts.translate_system(lang), prompts.dump(cvs[src]),
                                               task=f"translate_{lang}", usage=usage, temperature=0)
                    cv = clean_cv(raw, lang, target=f"Base CV ({LANG_NAME[lang]}, translated)")
                    translated_by = grok.model()
                    odd = unverified_numbers(cv, " ".join(_cv_strings(cvs[src])))
                    if odd:
                        warnings.append(f"Translated {LANG_NAME[lang]} CV: numbers not in the original: {', '.join(odd)}")
                    warnings.append(f"No {LANG_NAME[lang]} CV was uploaded: {ai()} translated it from your "
                                    f"{LANG_NAME[src]} CV. Check the wording.")
                    sources[LANG_NAME[lang]] = "translated"
                except (grok.GrokError, PipelineError) as exc:
                    warnings.append(f"The {LANG_NAME[lang]} translation failed ({exc}).")
            if cv is None:
                cv = cv_extract.relabel(cvs[src], lang)
                warnings.append(f"No {LANG_NAME[lang]} CV was uploaded: the {LANG_NAME[lang]} version is a copy of "
                                f"your {LANG_NAME[src]} CV with {LANG_NAME[lang]} section titles. Upload your "
                                f"{LANG_NAME[lang]} CV" + ("" if grok.configured() else ", or add an API key to have it translated")
                                + ".")
                sources[LANG_NAME[lang]] = f"copy of the {LANG_NAME[src]} CV"
            cvs[lang] = cv
        job.done("translate", ", ".join(f"{LANG_NAME[l]}: {sources[LANG_NAME[l]]}" for l in missing))
    else:
        job.skip("translate", "both versions uploaded")

    job.start("save")
    for lang in ("fr", "en", "ar"):
        if lang in uploads:
            await store.save_upload(uid, lang, *uploads[lang])
        else:
            await store.remove_upload(uid, lang)
    prefs = dict(facts.get("preferences") or {})
    contact = facts.get("contact") or {}
    prefs.setdefault("home_city", contact.get("city"))
    prefs.setdefault("home_country", contact.get("country"))
    if not prefs.get("languages") and facts.get("languages"):
        prefs["languages"] = facts["languages"]
    sources = {l: sources[l] for l in (LANG_NAME["fr"], LANG_NAME["en"])}
    facts.setdefault("name", first["name"])
    to_confirm = [_s(x) for x in facts.get("to_confirm") or [] if _s(x)]
    extraction = {"at": store.now(), "method": "script", "model": translated_by, "usage": usage,
                  "warnings": warnings, "to_confirm": to_confirm, "sources": sources}
    await store.save(uid, cvs["fr"], cvs["en"], store.render_master_profile(facts, sources), prefs, extraction,
                     cv_ar=cvs.get("ar"))  # a new upload replaces the whole profile, the Arabic CV included
    await refresh_checks(uid)
    job.done("save", "profile saved in MongoDB · current CV tested")
    return {"profile": await profile_payload(uid), "warnings": warnings, "to_confirm": to_confirm,
            "usage": usage, "model": translated_by}


async def refresh_checks(uid: str) -> dict:
    """Run the baseline checks and keep them in the user's profile document."""
    p = await store.load(uid)
    for lang, info in (p.get("uploads") or {}).items():  # the ATS check reads the upload from disk
        if not store.upload_path(uid, lang):
            found = await DB.get_file(info.get("file_id"))
            if found:
                folder = store.uploads_dir(uid)
                folder.mkdir(parents=True, exist_ok=True)
                (folder / f"cv_{lang}{Path(info['filename']).suffix.lower()}").write_bytes(found[0])
    checks = await asyncio.to_thread(baseline_checks, p, uid)
    await DB.profile.update_one({"_id": uid}, {"$set": {"checks": checks}})
    return checks


def baseline_checks(p: dict, uid: str) -> dict:
    """Test the current CV: the uploaded PDF as an ATS reads it, and the extracted content."""
    out = {}
    for lang in ("fr", "en", "ar"):
        cv = p.get(f"cv_{lang}")
        if not cv:
            continue
        pdf = store.previews_dir(uid) / f"base_cv_{lang}.pdf"
        try:
            pages, scale, layout = cv_builder.build_report(cv, pdf)
        except SystemExit as exc:
            out[lang] = {"error": str(exc)}
            continue
        rec = recruiter_review.check(cv, None)
        tc = text_check.check_content(cv)
        up = store.upload_path(uid, lang)
        ats = ats_check.check(up, cv, [], [], None) if up and up.suffix == ".pdf" else None
        out[lang] = {
            "rebuilt": {"pages": pages, "scale": scale, "warnings": layout},
            "uploaded_ats": ats and {"score": ats["score"], "checks": ats["checks"], "fixes": ats["fixes"]},
            "recruiter": {"score": rec["score"], "checks": rec["checks"], "fixes": rec["fixes"]},
            "text": {"errors": sum(i["severity"] == "error" for i in tc.issues),
                     "warnings": sum(i["severity"] == "warning" for i in tc.issues)},
        }
    return out


async def profile_payload(uid: str) -> dict:
    p = await store.load(uid)
    doc = await DB.profile.find_one({"_id": uid}, {"checks": 1}) or {}
    stamp = int(time.time())
    return {**p, "status": store.status_of(p), "checks": doc.get("checks") or {},
            "previews": {lang: f"/api/profile/preview/{lang}?v={stamp}" for lang in ("fr", "en", "ar") if p.get(f"cv_{lang}")},
            "upload_urls": {lang: f"/api/profile/uploads/{lang}" for lang in (p.get("uploads") or {})}}


async def update_profile(uid: str, cv_fr: dict, cv_en: dict, master_md: str | None, prefs: dict,
                         cv_ar: dict | None = None) -> dict:
    cvs = {"fr": clean_cv(cv_fr, "fr"), "en": clean_cv(cv_en, "en")}
    master = master_md if master_md is not None else (await store.load(uid))["master_profile"]
    await store.save(uid, cvs["fr"], cvs["en"], master, prefs, cv_ar=clean_cv(cv_ar, "ar") if cv_ar else None)
    await refresh_checks(uid)
    return {"profile": await profile_payload(uid)}


# ================================================================== offers ====
APPLY_STEPS = [("offer", "Read the offer"),
               ("metrics", "Measure the offer (dates, contract, location, skills)"),
               ("assess", "Assess your fit"),
               ("write", "Write the tailored CV and the motivation letter"),
               ("test", "Test and fix: ATS, recruiter checks, language"),
               ("feedback", "Senior recruiter feedback"),
               ("save", "Save the documents")]


def offer_from_text(text: str, url: str = "") -> str:
    text = text.strip()
    title = next((ln.strip(" #*") for ln in text.splitlines() if ln.strip()), "Job offer")[:120]
    return (f"# {title}\n\n- **Source:** {url or 'pasted by the user'}\n- **Fetched:** {today()}\n\n"
            f"## Offer text\n\n{text}\n")


def offer_from_url(url: str) -> str:
    if urlparse(url).scheme not in ("http", "https"):
        raise PipelineError("The link must start with http:// or https://")
    blocked = ("This site blocks automatic reading (login wall, captcha or JavaScript-only page). "
               "Open the offer, select all its text, copy it and paste it in the box.")
    try:
        _final, page = fetch_job.fetch(fetch_job.rewrite(url))
    except urllib.error.HTTPError as exc:
        raise PipelineError(blocked if exc.code in (401, 403, 429, 999) else f"The page answered HTTP {exc.code}. "
                            "Paste the offer text instead.") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise PipelineError(f"Could not open the link ({exc}). Paste the offer text instead.") from exc
    postings = list(fetch_job.job_postings(page))
    if postings and len(str(postings[0].get("description", ""))) > 200:
        md = fetch_job.from_jsonld(postings[0], url)
        if len(str(postings[0].get("description", ""))) < 1500:
            md += "\n## Full page content\n\n" + fetch_job.page_text(page) + "\n"
    else:
        md = fetch_job.from_page(page, url)
    body = md.split("\n## ", 1)[-1].lower()
    if len(body) < 400 or any(h in body[:3000] for h in fetch_job.BLOCKED_HINTS):
        raise PipelineError(blocked)
    return md


def metrics_brief(m: dict | None) -> dict | None:
    if not m:
        return None
    loc, dates = m["location"], m["dates"]
    return {
        "title": m["title"], "company": m["company"], "offer_language": m["offer_language"],
        "contract": m["contract"]["type"], "duration": m["duration"]["text"],
        "start": m["start"]["text"] + (f" ({m['start']['month']})" if m["start"]["month"] else ""),
        "experience_years_required": m["experience"]["years_required"], "education": m["education"],
        "location": f"{loc['location']} ({loc['zone']}, {loc['mode']})",
        "residency_required": loc["residency_required"], "work_permit_required": loc["work_permit_required"],
        "languages": [f"{l['language']} {l['required']} (candidate: {l['candidate']}, {l['status']})"
                      for l in m["languages"]],
        "deadline": dates["deadline"], "days_left": dates["days_left"], "posted": dates["posted"],
        "days_since_posted": dates["days_since_posted"], "closed": dates["closed"],
        "stipend": m["money"]["stipend"], "perks": m["money"]["perks"], "red_flags": m["money"]["red_flags"],
        "skills_must": list(m["skills"]["must"]), "skills_nice": list(m["skills"]["nice"]),
        "provisional_score": m["score"]["total"], "provisional_verdict": m["score"]["verdict"],
    }


DIMENSIONS = [("Must-have skills", 35), ("Nice-to-have skills", 10), ("Role / domain alignment", 15),
              ("Level / seniority", 10), ("Timing", 10), ("Location & work mode", 10), ("Languages", 5),
              ("Opportunity quality", 5)]


def _num(v, default=0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _strs(v, n: int = 20) -> list[str]:
    return [_s(x) for x in (v if isinstance(v, list) else []) if _s(x)][:n]


def normalize_assessment(a: dict, metrics: dict | None) -> dict:
    """Recompute the score and the verdict from the parts so they always agree with the rubric."""
    given = [d for d in a.get("dimensions") or [] if isinstance(d, dict)]
    dims = []
    for i, (name, mx) in enumerate(DIMENSIONS):
        d = next((g for g in given if normalize(_s(g.get("name")))[:8] == normalize(name)[:8]),
                 given[i] if i < len(given) else {})
        dims.append({"name": name, "max": mx, "points": round(max(0.0, min(mx, _num(d.get("points")))), 1),
                     "why": _s(d.get("why"))})
    score = round(sum(d["points"] for d in dims))
    hard = [{"criterion": _s(h.get("criterion")), "offer_says": _s(h.get("offer_says")),
             "status": _s(h.get("status")).lower() if _s(h.get("status")).lower() in ("ok", "risk", "dealbreaker")
             else "risk", "comment": _s(h.get("comment"))}
            for h in a.get("hard_criteria") or [] if isinstance(h, dict)]
    if metrics and metrics["dates"]["closed"] and not any(h["criterion"] == "Status" and h["status"] == "dealbreaker"
                                                          or "closed" in h["comment"].lower() for h in hard):
        hard.append({"criterion": "Status", "offer_says": f"deadline {metrics['dates']['deadline']}",
                     "status": "dealbreaker", "comment": "the offer looks closed or its deadline has passed"})
    dealbreaker = any(h["status"] == "dealbreaker" for h in hard)
    verdict = ("NOT SUITABLE" if dealbreaker or score < 45 else "STRONG FIT" if score >= 75
               else "GOOD FIT" if score >= 60 else "STRETCH")
    kw = a.get("keywords") if isinstance(a.get("keywords"), dict) else {}
    lang = _s(a.get("offer_language")).lower()[:2]
    if lang not in ("fr", "en", "ar"):
        lang = (metrics or {}).get("offer_language", "EN").lower()
    return {
        "company": _s(a.get("company")) or (metrics or {}).get("company", "").replace("not stated", "") or "Company",
        "role": _s(a.get("role")) or (metrics or {}).get("title", "") or "Role",
        "slug": _s(a.get("slug")),
        "offer_language": lang,
        "summary": _s(a.get("summary")),
        "metrics": {k: (_strs(v) if isinstance(v, list) else _s(v))
                    for k, v in (a.get("metrics") or {}).items()} if isinstance(a.get("metrics"), dict) else {},
        "dimensions": dims, "score": score, "verdict": verdict, "emoji": VERDICT_EMOJI[verdict],
        "hard_criteria": hard,
        "requirements": [{"requirement": _s(r.get("requirement")), "type": _s(r.get("type")) or "must",
                          "evidence": _s(r.get("evidence")), "match": _s(r.get("match")).lower() or "none",
                          "evidence_text": _s(r.get("evidence_text")) or _s(r.get("evidence"))}
                         for r in a.get("requirements") or [] if isinstance(r, dict)][:25],
        "strengths": _strs(a.get("strengths"), 8),
        "gaps": [{"gap": _s(g.get("gap")), "how_to_handle": _s(g.get("how_to_handle"))} if isinstance(g, dict)
                 else {"gap": _s(g), "how_to_handle": ""} for g in a.get("gaps") or []][:10],
        "questions_for_recruiter": _strs(a.get("questions_for_recruiter"), 8),
        "keywords": {"must": list(dict.fromkeys(_strs(kw.get("must"), 20))),
                     "nice": list(dict.fromkeys(_strs(kw.get("nice"), 15)))},
        "automatic_score": (metrics or {}).get("score", {}).get("total"),
    }


SCORECARD = [("Six-second impression", 20), ("Relevance & positioning", 20), ("Evidence & impact", 20),
             ("Knockouts visibly answered", 15), ("Credibility & defensibility", 15), ("Polish", 10)]


def normalize_feedback(fb: dict, rep: dict) -> dict:
    given = [d for d in fb.get("scorecard") or [] if isinstance(d, dict)]
    card = []
    for i, (name, mx) in enumerate(SCORECARD):
        d = next((g for g in given if normalize(_s(g.get("dimension")))[:8] == normalize(name)[:8]),
                 given[i] if i < len(given) else {})
        pts = _num(d.get("points"))
        why = _s(d.get("why"))
        if name == "Polish":  # measured, not guessed
            pts, why = round(rep["recruiter"]["score"] / 10), f"recruiter_review.py score {rep['recruiter']['score']}/100"
        card.append({"dimension": name, "max": mx, "points": round(max(0.0, min(mx, pts)), 1), "why": why})
    score = round(sum(d["points"] for d in card))
    odds = _s(fb.get("shortlist_odds")).capitalize()
    return {
        "pitch": _s(fb.get("pitch")), "scorecard": card, "document_score": score,
        "document_verdict": "ready to send" if score >= 85 else "fix first" if score >= 70 else "rewrite",
        "shortlist_odds": odds if odds in ("High", "Medium", "Low") else "Medium",
        "odds_reason": _s(fb.get("odds_reason")),
        "what_works": _strs(fb.get("what_works"), 8), "improvements": _strs(fb.get("improvements"), 8),
        "risks": _strs(fb.get("risks"), 8), "interview_questions": _strs(fb.get("interview_questions"), 7),
        "application_route": _s(fb.get("application_route")), "linkedin_note": _s(fb.get("linkedin_note")),
        "next_steps": _strs(fb.get("next_steps"), 8), "questions_for_you": _strs(fb.get("questions_for_you"), 8),
    }


def save_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def app_id(uid: str, slug: str) -> str:
    return f"{uid}:{slug}"


async def load_state(uid: str, slug: str) -> dict:
    doc = await DB.applications.find_one({"user_id": uid, "slug": slugify(slug, 60)})
    if not doc:
        raise PipelineError(f"No application named '{slug}'.")
    return clean(doc)


async def save_state(state: dict) -> None:
    """MongoDB is the source of truth; data/users/<id>/output/<slug>/result.json is the file mirror."""
    uid, slug = state["user_id"], state["slug"]
    await DB.applications.replace_one({"_id": app_id(uid, slug)}, {**state, "_id": app_id(uid, slug)}, upsert=True)
    folder = store.output_dir(uid) / slug
    folder.mkdir(parents=True, exist_ok=True)
    save_json(folder / "result.json", state)


async def delete_application(uid: str, slug: str) -> None:
    state = await load_state(uid, slug)
    slug = state["slug"]
    await DB.delete_files(slug=slug, user_id=uid)
    await DB.applications.delete_one({"_id": app_id(uid, slug)})
    out = store.output_dir(uid)
    folder = (out / slug).resolve()
    if folder.parent == out.resolve() and folder.is_dir():
        shutil.rmtree(folder)
    path = out / "applications.md"
    if path.is_file():
        lines = [ln for ln in path.read_text(encoding="utf-8").split("\n") if f"<!-- {slug} -->" not in ln]
        path.write_text("\n".join(lines), encoding="utf-8")


async def application_pdf(uid: str, slug: str, kind: str) -> tuple[bytes, str]:
    """The CV or letter PDF from GridFS; rebuilt from the saved data if the file is missing."""
    state = await load_state(uid, slug)
    part = state.get(kind)
    if not part:
        raise PipelineError("This application has no documents yet.")
    found = await DB.get_file(part.get("file_id"))
    if found:
        return found[0], part["file"]
    prof = await store.load(uid)
    path = store.output_dir(uid) / state["slug"] / part["file"]
    path.parent.mkdir(parents=True, exist_ok=True)
    lang = state["language"]
    if kind == "cv":
        await asyncio.to_thread(cv_builder.build_report, part["content"], path)
    else:
        base = prof.get(f"cv_{lang}") or state["cv"]["content"]
        await asyncio.to_thread(build_letter, part["data"], base, lang, path,
                                (prof.get("preferences") or {}).get("home_city", ""))
    data = path.read_bytes()
    part["file_id"] = await DB.put_file(part["file"], data, kind=kind, slug=state["slug"], user_id=uid)
    await DB.applications.update_one({"_id": app_id(uid, state["slug"])}, {"$set": {f"{kind}.file_id": part["file_id"]}})
    return data, part["file"]


def append_tracker(state: dict) -> None:
    path = store.output_dir(state["user_id"]) / "applications.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    head = ("# Applications tracker\n\n| Date | Company | Role | Verdict | Score | Deadline | Link | CV |\n"
            "|------|---------|------|---------|-------|----------|------|----|\n")
    text = path.read_text(encoding="utf-8") if path.is_file() else head
    if "| Date |" not in text:
        text = head
    a, slug = state["assessment"], state["slug"]
    cell = lambda v: _s(v).replace("|", "/").replace("\n", " ")  # noqa: E731
    link = f"[offer]({state['offer_url']})" if state.get("offer_url") else "pasted text"
    if state.get("cv"):
        tests = state["tests"]
        cv = (f"[CV]({slug}/{state['cv']['file']}) (ATS {tests['ats']['score']}, recruiter "
              f"{tests['recruiter']['score']}/100, text {tests['text']['errors']} errors) + "
              f"[letter]({slug}/{state['letter']['file']})")
    else:
        cv = "no CV (stopped: not suitable)"
    deadline = (state.get("metrics") or {}).get("deadline") or a["metrics"].get("deadline") or "not stated"
    row = (f"| {state['created'][:10]} | {cell(a['company'])} | {cell(a['role'])} | {a['emoji']} {a['verdict']} | "
           f"{a['score']} | {cell(deadline)} | {link} | {cv} |")
    lines = [ln for ln in text.rstrip("\n").split("\n") if f"<!-- {slug} -->" not in ln]
    lines.append(f"{row} <!-- {slug} -->")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


async def apply_offer(job: Job, uid: str, offer_url: str, offer_text: str, language: str,
                      stop_if_unsuitable: bool, ui: str = "en") -> dict:
    prof = await store.load(uid)
    if not store.is_ready(prof):
        raise PipelineError("No profile yet. Upload your CVs in step 1 first.")
    usage: dict = {}

    job.start("offer")
    if offer_text and len(offer_text.strip()) >= 200:
        md = offer_from_text(offer_text, offer_url)
    elif offer_url:
        md = await asyncio.to_thread(offer_from_url, offer_url.strip())
    else:
        raise PipelineError("Paste the full offer text (at least a few lines) or give a link.")
    job.done("offer", f"{len(md):,} characters")

    job.start("metrics")
    try:
        metrics = await asyncio.to_thread(offer_metrics.analyse_text, md, "offer", prof["preferences"],
                                          prof["master_profile"])
        mb = metrics_brief(metrics)
        job.done("metrics", f"{mb['contract']} · {mb['location']} · deadline {mb['deadline']}")
    except Exception as exc:  # noqa: BLE001 - regex measurements are optional
        metrics, mb = None, None
        job.skip("metrics", f"skipped ({type(exc).__name__})")

    facts = store.facts_for_prompts(prof["master_profile"])
    if grok.is_script():
        job.start("assess", "The script is comparing the offer with your profile…")
        if not metrics:
            raise PipelineError("The script could not measure this offer. Paste the full offer text.")
        raw = await asyncio.to_thread(script_ai.assess, md, metrics, prof, ui)
    else:
        job.start("assess", f"{ai()} is reading the offer…")
        raw = await grok.chat_json(prompts.ASSESS_SYSTEM + prompts.ui_note(ui),
                                   prompts.assess_user(md, mb, facts, prof["preferences"], today()),
                                   task="assess", usage=usage)
    a = normalize_assessment(raw, metrics)
    if language == "ar" and not prof.get("cv_ar"):
        raise PipelineError("Upload your Arabic CV first.")
    lang = language if language in ("fr", "en", "ar") else \
        ("fr" if a["offer_language"] == "fr" else "ar" if a["offer_language"] == "ar" and prof.get("cv_ar") else "en")
    slug = await unique_slug(uid, a["slug"] or f"{a['company']}-{a['role']}")
    folder = store.output_dir(uid) / slug
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"job_{slug}.md").write_text(md, encoding="utf-8")
    if metrics:
        save_json(folder / f"metrics_{slug}.json", metrics)
    save_json(folder / f"assessment_{slug}.json", a)
    state = {"user_id": uid, "slug": slug, "created": dt.datetime.now().isoformat(timespec="seconds"),
             "status": "assessed",
             "offer_url": offer_url.strip(), "offer_markdown": md, "language": lang, "company": a["company"],
             "role": a["role"], "assessment": a, "metrics": mb, "model": grok.model(), "usage": usage,
             "stopped": False, "ui_language": ui}
    await save_state(state)
    job.meta.update(slug=slug, company=a["company"], role=a["role"])
    job.done("assess", f"{a['emoji']} {a['verdict']} · {a['score']}/100")

    if stop_if_unsuitable and a["verdict"] == "NOT SUITABLE":
        for k in ("write", "test", "feedback", "save"):
            job.skip(k, "stopped: the offer is not suitable")
        state["stopped"] = True
        await save_state(state)
        append_tracker(state)
        return state
    return await write_documents(job, state, md, prof, usage)


async def continue_application(job: Job, uid: str, slug: str, ui: str = "") -> dict:
    state = await load_state(uid, slug)
    if ui:
        state["ui_language"] = ui
    prof = await store.load(uid)
    if not store.is_ready(prof):
        raise PipelineError("No profile yet. Upload your CVs in step 1 first.")
    md = state.get("offer_markdown") or \
        (store.output_dir(uid) / state["slug"] / f"job_{state['slug']}.md").read_text(encoding="utf-8")
    job.meta.update(slug=state["slug"], company=state["company"], role=state["role"])
    for k in ("offer", "metrics", "assess"):
        job.done(k, "already done")
    return await write_documents(job, state, md, prof, state.get("usage") or {})


async def fix_cv(job: Job, content: dict, pdf: Path, a: dict, base: dict, facts: str, lang: str,
                 usage: dict) -> tuple[dict, dict]:
    must, nice = a["keywords"]["must"], a["keywords"]["nice"]
    have = normalize(facts + " " + " ".join(_cv_strings(base)))
    history: list[tuple[dict, dict]] = []
    cur = content
    for rnd in range(MAX_FIX_ROUNDS + 1):
        rep = await asyncio.to_thread(evaluate_cv, cur, pdf, must, nice, base, a["role"])
        history.append((json.loads(json.dumps(cur)), rep))
        job.note("test", f"Round {rnd + 1}: ATS {rep['ats']['score']} · recruiter {rep['recruiter']['score']} · "
                         f"{rep['text']['errors']} language error(s) · {rep['pages']} page(s)")
        if rep["passed"] or rnd == MAX_FIX_ROUNDS:
            break
        issues = cv_issues(rep, have)
        if not issues:
            break
        if grok.is_script():  # mechanical fixes only: stop when they change nothing
            fixed = await asyncio.to_thread(script_ai.fix_cv, cur, lang)
            if fixed == cur:
                break
            raw = {"cv": fixed}
        else:
            raw = await grok.chat_json(prompts.revise_cv_system(lang), prompts.revise_cv_user(cur, issues, facts),
                                       task="revise_cv", usage=usage)
        try:
            cur = clean_cv(raw.get("cv") if isinstance(raw.get("cv"), dict) else raw, lang, base_cv=base,
                           target=cur["meta"]["target"], tailored=True)
        except PipelineError:
            break  # keep the best version so far
    best_cv, best = max(history, key=lambda h: _rank(h[1]))
    trimmed = []
    while best["pages"] > 1:
        cut = trim_once(best_cv)
        if not cut:
            break
        trimmed.append(cut)
        best = await asyncio.to_thread(evaluate_cv, best_cv, pdf, must, nice, base, a["role"])
    if not trimmed and best is not history[-1][1]:
        best = await asyncio.to_thread(evaluate_cv, best_cv, pdf, must, nice, base, a["role"])  # rewrite its PDF
    best["rounds"] = len(history) - 1
    best["trimmed"] = trimmed
    return best_cv, best


async def fix_letter(letter: dict, cv: dict, lang: str, usage: dict) -> tuple[dict, dict]:
    rounds = 0
    while True:
        errs, rep = letter_errors(letter, lang, cv["name"])
        words = sum(len(p.split()) for p in letter["paragraphs"])
        if not errs or rounds == MAX_FIX_ROUNDS:
            break
        rounds += 1
        if grok.is_script():
            raw = script_ai.fix_letter(letter, lang, cv["name"])
            if raw == letter:
                break
        else:
            raw = await grok.chat_json(prompts.revise_text_system(lang), prompts.revise_text_user(letter, _issue_lines(errs)),
                                       task="revise_letter", usage=usage)
        try:
            letter = clean_letter(raw, cv, lang)
        except PipelineError:
            break
    rep.update(rounds=rounds, words=words)
    return letter, rep


async def fix_note(note: str, lang: str, name: str, usage: dict) -> tuple[str, dict]:
    note = polish(note, lang)
    for rnd in range(2):
        errs, rep = text_errors(note, lang, name)
        too_long = len(note) > 300
        if (not errs and not too_long) or rnd == 1 or not note:
            break
        issues = _issue_lines(errs) + ([f"The note is {len(note)} characters: keep it under 300."] if too_long else [])
        if grok.is_script():
            fixed = script_ai.fix_text(note, lang, name)
            raw = {"text": fixed if len(fixed) <= 300 else fixed[:297].rsplit(" ", 1)[0] + "…"}
        else:
            raw = await grok.chat_json(prompts.revise_text_system(lang), prompts.revise_text_user({"text": note}, issues),
                                       task="revise_note", usage=usage)
        note = polish(raw.get("text") or note, lang)
    errs, rep = text_errors(note, lang, name)
    rep["characters"] = len(note)
    return note, rep


async def write_documents(job: Job, state: dict, md: str, prof: dict, usage: dict) -> dict:
    a, lang, slug, uid = state["assessment"], state["language"], state["slug"], state["user_id"]
    ui = state.get("ui_language") or "en"
    folder = store.output_dir(uid) / slug
    folder.mkdir(parents=True, exist_ok=True)
    base = prof[f"cv_{lang}"]
    facts = store.facts_for_prompts(prof["master_profile"])
    target = f"{a['company']} – {a['role']}"

    if grok.is_script():
        job.start("write", "The script is tailoring your CV and filling your letter with your own facts…")
        t, l = await asyncio.to_thread(script_ai.write, md, a, prof, lang, state.get("metrics"), ui)
    else:
        job.start("write", f"{ai()} is writing your CV and your letter…")
        t, l = await asyncio.gather(
            grok.chat_json(prompts.tailor_system(lang), prompts.tailor_user(md, a, facts, base, lang, today()),
                           task="tailor", usage=usage),
            grok.chat_json(prompts.letter_system(lang), prompts.letter_user(md, a, facts, base, prof["preferences"], today()),
                           task="letter", usage=usage))
    content = clean_cv(t.get("cv") if isinstance(t.get("cv"), dict) else t, lang, base_cv=base, target=target,
                       tailored=True)
    letter = clean_letter(l, base, lang)
    job.done("write", f"{LANG_NAME[lang]} CV + letter drafted")

    job.start("test")
    stem = cv_builder.file_stem(base["name"])
    if stem == "CV":  # a name in Arabic letters: the file name uses the Latin spelling of the other CVs
        stem = cv_builder.file_stem((prof.get("cv_en") or prof.get("cv_fr") or {}).get("name", ""))
    pdf = folder / f"{stem}_{slug}.pdf"
    (content, rep), (letter, letter_rep) = await asyncio.gather(
        fix_cv(job, content, pdf, a, base, facts, lang, usage), fix_letter(letter, base, lang, usage))
    job.done("test", f"ATS {rep['ats']['score']}/100 · recruiter {rep['recruiter']['score']}/100 · "
                     f"{rep['text']['errors']} language error(s) · {rep['rounds']} fix round(s)")

    job.start("feedback", "The script is reviewing your CV like a recruiter…" if grok.is_script()
              else f"A senior recruiter ({ai()}) is reading your CV…")
    brief = {"pages": rep["pages"], "scale": rep["scale"], "ats_score": rep["ats"]["score"],
             "keywords": rep["ats"]["keywords"], "recruiter_score": rep["recruiter"]["score"],
             "recruiter_warnings": [f"{c['check']}: {c['detail']}" for c in rep["recruiter"]["checks"]
                                    if c["status"] in ("WARN", "FAIL")],
             "language_errors": rep["text"]["errors"], "letter_language_errors": letter_rep["errors"]}
    if grok.is_script():
        raw_fb = await asyncio.to_thread(script_ai.feedback, md, a, content, rep, letter_rep, lang, prof,
                                         state.get("metrics"), state.get("offer_url", ""), ui)
    else:
        raw_fb = await grok.chat_json(prompts.FEEDBACK_SYSTEM + prompts.ui_note(ui),
                                      prompts.feedback_user(md, a, content, brief, lang),
                                      task="feedback", usage=usage)
    fb = normalize_feedback(raw_fb, rep)
    fb["linkedin_note"], fb["linkedin_note_check"] = await fix_note(fb["linkedin_note"], lang, base["name"], usage)
    job.done("feedback", f"document {fb['document_score']}/100 ({fb['document_verdict']}) · "
                         f"shortlist odds {fb['shortlist_odds']}")

    job.start("save")
    letter_pdf = folder / f"{stem}_cover_letter_{slug}.pdf"
    letter_pages = await asyncio.to_thread(build_letter, letter, base, lang, letter_pdf,
                                           prof["preferences"].get("home_city", ""))
    letter_text = "\n".join(letter_lines(letter, lang)).strip()
    save_json(folder / f"content_{slug}.json", content)
    save_json(folder / f"letter_{slug}.json", letter)
    (folder / f"letter_{slug}.txt").write_text(letter_text + "\n", encoding="utf-8")
    save_json(folder / f"ats_{slug}.json", rep["ats"])
    save_json(folder / f"recruiter_{slug}.json", rep["recruiter"])
    save_json(folder / f"text_{slug}.json", {"cv": rep["text"], "letter": letter_rep,
                                             "linkedin_note": fb["linkedin_note_check"]})
    save_json(folder / f"feedback_{slug}.json", fb)
    await DB.delete_files(slug=slug, user_id=uid)  # a re-run replaces the previous PDFs
    cv_id = await DB.put_file(pdf.name, pdf.read_bytes(), kind="cv", slug=slug, user_id=uid)
    letter_id = await DB.put_file(letter_pdf.name, letter_pdf.read_bytes(), kind="letter", slug=slug, user_id=uid)
    state.update({
        "status": "complete", "stopped": False, "usage": usage, "model": grok.model(),
        "completed": dt.datetime.now().isoformat(timespec="seconds"),
        "cv": {"file": pdf.name, "file_id": cv_id, "pdf": pdf_url(slug, "cv"), "content": content,
               "pages": rep["pages"], "scale": rep["scale"], "layout_warnings": rep["layout_warnings"],
               "rounds": rep["rounds"], "trimmed": rep["trimmed"], "changes": _strs(t.get("changes"), 8),
               "gaps_not_added": _strs(t.get("gaps_not_added"), 10)},
        "letter": {"file": letter_pdf.name, "file_id": letter_id, "pdf": pdf_url(slug, "letter"),
                   "text": letter_text, "data": letter, "pages": letter_pages},
        "tests": {"passed": rep["passed"], "ats": rep["ats"], "recruiter": rep["recruiter"], "text": rep["text"],
                  "letter": letter_rep},
        "feedback": fb,
    })
    await save_state(state)
    append_tracker(state)
    from . import billing
    await billing.count_cv(uid)  # one more CV generated (3 are free, then a plan is needed)
    job.done("save", "saved in MongoDB")
    return state


SUMMARY_FIELDS = {"slug": 1, "created": 1, "status": 1, "stopped": 1, "language": 1, "offer_url": 1,
                  "assessment.company": 1, "assessment.role": 1, "assessment.verdict": 1, "assessment.emoji": 1,
                  "assessment.score": 1, "assessment.metrics.deadline": 1, "assessment.metrics.location": 1,
                  "metrics.deadline": 1, "metrics.days_left": 1, "cv.pdf": 1, "letter.pdf": 1,
                  "tests.ats.score": 1, "tests.recruiter.score": 1, "tests.passed": 1,
                  "feedback.document_score": 1, "feedback.shortlist_odds": 1}


async def list_applications(uid: str) -> list[dict]:
    out = []
    async for s in DB.applications.find({"user_id": uid}, SUMMARY_FIELDS).sort("created", -1):
        a, t = s.get("assessment") or {}, s.get("tests") or {}
        m = s.get("metrics") or {}
        out.append({"slug": s.get("slug"), "created": s.get("created"), "company": a.get("company"),
                    "role": a.get("role"), "verdict": a.get("verdict"), "emoji": a.get("emoji"),
                    "score": a.get("score"), "status": s.get("status"), "stopped": s.get("stopped"),
                    "language": s.get("language"), "offer_url": s.get("offer_url"),
                    "location": (a.get("metrics") or {}).get("location"),
                    "deadline": m.get("deadline") or (a.get("metrics") or {}).get("deadline"),
                    "days_left": m.get("days_left"),
                    "cv": (s.get("cv") or {}).get("pdf"), "letter": (s.get("letter") or {}).get("pdf"),
                    "ats": (t.get("ats") or {}).get("score"), "recruiter": (t.get("recruiter") or {}).get("score"),
                    "passed": t.get("passed"), "document_score": (s.get("feedback") or {}).get("document_score"),
                    "shortlist_odds": (s.get("feedback") or {}).get("shortlist_odds")})
    return out



async def application_docx(uid: str, slug: str, kind: str) -> tuple[bytes, str]:
    """Editable Word version of the CV or the letter (built on demand from the saved content)."""
    from . import export_docx
    state = await load_state(uid, slug)
    part = state.get(kind)
    if not state.get("cv") or not part:
        raise PipelineError("This application has no documents yet.")
    name = Path(part["file"]).with_suffix(".docx").name
    if kind == "cv":
        return await asyncio.to_thread(export_docx.cv_docx, part["content"]), name
    prof = await store.load(uid)
    lang = state["language"]
    base = prof.get(f"cv_{lang}") or state["cv"]["content"]
    city = (prof.get("preferences") or {}).get("home_city", "")
    return await asyncio.to_thread(export_docx.letter_docx, part["data"], base, lang, city), name


async def export_files(uid: str, slug: str) -> dict[str, bytes | str]:
    """Every document of one application: CV and letter as PDF and Word, the letter as plain text,
    the LinkedIn note."""
    state = await load_state(uid, slug)
    if not state.get("cv") or not state.get("letter"):
        raise PipelineError("This application has no documents yet.")
    files: dict[str, bytes | str] = {}
    for kind in ("cv", "letter"):
        data, name = await application_pdf(uid, slug, kind)
        files[name] = data
        data, name = await application_docx(uid, slug, kind)
        files[name] = data
    files[f"cover_letter_{state['slug']}.txt"] = (state["letter"].get("text") or "").strip() + "\n"
    note = (state.get("feedback") or {}).get("linkedin_note")
    if note:
        files[f"linkedin_note_{state['slug']}.txt"] = note.strip() + "\n"
    return files
