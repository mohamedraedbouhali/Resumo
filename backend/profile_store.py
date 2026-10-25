"""Each user's profile: stored in MongoDB (collection "profile", one document per user, _id = user
id), mirrored to the user's working folder data/users/<user id>/profile/ for the PDF tools.

    base_cv_fr.json     French CV as data (cv_builder.py schema)
    base_cv_en.json     English CV as data
    master_profile.md   every fact, merged from both CVs (single source of truth)
    preferences.md      what the candidate wants + a JSON block (also read by offer_metrics.py)
    uploads/            the original uploaded files (the database copy is in GridFS)
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

from .db import DB
from .paths import USERS
from skills_taxonomy import normalize  # tools/ is on sys.path (see paths.py)

CEFR = ["A1", "A2", "B1", "B2", "C1", "C2"]
LANG_ALIASES = {
    "french": ["french", "francais", "français"], "english": ["english", "anglais"],
    "german": ["german", "allemand", "deutsch"], "arabic": ["arabic", "arabe"],
    "spanish": ["spanish", "espagnol", "español"], "italian": ["italian", "italien"],
    "portuguese": ["portuguese", "portugais"], "dutch": ["dutch", "neerlandais", "néerlandais"],
    "chinese": ["chinese", "chinois", "mandarin"], "turkish": ["turkish", "turc"],
}


def now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------- folders ----
def work_dir(uid: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{24}", uid):  # user ids are ObjectId hex: never a path trick
        raise ValueError("bad user id")
    return USERS / uid


def profile_dir(uid: str) -> Path:
    return work_dir(uid) / "profile"


def output_dir(uid: str) -> Path:
    return work_dir(uid) / "output"


def uploads_dir(uid: str) -> Path:
    return profile_dir(uid) / "uploads"


def previews_dir(uid: str) -> Path:
    return work_dir(uid) / "previews"


# ------------------------------------------------------------------ load ----
async def load(uid: str) -> dict:
    doc = await DB.profile.find_one({"_id": uid}) or {}
    return {
        "cv_fr": doc.get("cv_fr"),
        "cv_en": doc.get("cv_en"),
        "cv_ar": doc.get("cv_ar"),  # optional: only needed for CVs in Arabic
        "master_profile": doc.get("master_profile", ""),
        "preferences": doc.get("preferences") or {},
        "uploads": doc.get("uploads") or {},
        "extraction": doc.get("extraction") or {},
        "updated_at": doc.get("updated_at"),
    }


def is_ready(p: dict) -> bool:
    return all(isinstance(p.get(k), dict) and p[k].get("name") and p[k].get("sections") for k in ("cv_fr", "cv_en"))


def status_of(p: dict) -> dict:
    cv = p.get("cv_en") or p.get("cv_fr") or {}
    return {"ready": is_ready(p), "name": cv.get("name", ""), "headline": cv.get("headline", ""),
            "has_fr": bool(p.get("cv_fr")), "has_en": bool(p.get("cv_en")), "has_ar": bool(p.get("cv_ar")),
            "updated": p.get("updated_at")}


EMPTY_STATUS = {"ready": False, "name": "", "headline": "", "has_fr": False, "has_en": False, "has_ar": False,
                "updated": None}


async def status(uid: str | None) -> dict:
    if not uid or not DB.connected:
        return dict(EMPTY_STATUS)
    return status_of(await load(uid))


def parse_prefs(md: str) -> dict:
    m = re.search(r"```json\s*(\{.*?\})\s*```", md or "", re.S)
    try:
        return json.loads(m.group(1)) if m else {}
    except json.JSONDecodeError:
        return {}


def facts_for_prompts(master_md: str) -> str:
    """The master profile without its 'To confirm' part: unconfirmed items are not facts."""
    return re.split(r"^## (To confirm|Facts to add)", master_md or "", flags=re.M)[0].strip()


# ------------------------------------------------------------------ save ----
KEEP = object()  # save(): leave the Arabic CV as it is


async def save(uid: str, cv_fr: dict, cv_en: dict, master_md: str, prefs: dict, extraction: dict | None = None,
               cv_ar=KEEP) -> None:
    """cv_ar: a CV to store, None to remove the Arabic CV, KEEP (default) to leave it unchanged."""
    prefs = normalize_prefs(prefs)
    fields = {"cv_fr": cv_fr, "cv_en": cv_en, "master_profile": master_md.rstrip() + "\n",
              "preferences": prefs, "updated_at": now()}
    if extraction is not None:
        fields["extraction"] = extraction
    update = {"$set": fields, "$setOnInsert": {"created_at": now()}}
    if isinstance(cv_ar, dict):
        fields["cv_ar"] = cv_ar
    elif cv_ar is None:
        update["$unset"] = {"cv_ar": ""}
    await DB.profile.update_one({"_id": uid}, update, upsert=True)
    if cv_ar is KEEP:
        cv_ar = (await DB.profile.find_one({"_id": uid}, {"cv_ar": 1}) or {}).get("cv_ar")
    write_mirror(uid, cv_fr, cv_en, fields["master_profile"], prefs, cv_ar)


def write_mirror(uid: str, cv_fr: dict, cv_en: dict, master_md: str, prefs: dict, cv_ar: dict | None = None) -> None:
    """The user's profile as files (data/users/<id>/profile/), same layout as the CLI pipeline's profile/."""
    folder = profile_dir(uid)
    folder.mkdir(parents=True, exist_ok=True)
    for lang, cv in (("fr", cv_fr), ("en", cv_en), ("ar", cv_ar)):
        path = folder / f"base_cv_{lang}.json"
        if cv is None:
            path.unlink(missing_ok=True)
            continue
        path.write_text(json.dumps(cv, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (folder / "master_profile.md").write_text(master_md, encoding="utf-8")
    (folder / "preferences.md").write_text(render_preferences(prefs), encoding="utf-8")


async def save_upload(uid: str, lang: str, filename: str, data: bytes, content_type: str = "") -> dict:
    """Original CV: GridFS (the database copy) + the user's uploads/ folder (read by the ATS check)."""
    await remove_upload(uid, lang)
    file_id = await DB.put_file(filename, data, kind="upload", lang=lang, user_id=uid)
    info = {"file_id": file_id, "filename": filename, "size": len(data),
            "content_type": content_type or "application/octet-stream", "uploaded_at": now()}
    await DB.profile.update_one({"_id": uid}, {"$set": {f"uploads.{lang}": info},
                                               "$setOnInsert": {"created_at": now()}}, upsert=True)
    folder = uploads_dir(uid)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"cv_{lang}{Path(filename).suffix.lower()}").write_bytes(data)
    return info


async def remove_upload(uid: str, lang: str) -> None:
    doc = await DB.profile.find_one({"_id": uid}, {"uploads": 1}) or {}
    old = (doc.get("uploads") or {}).get(lang)
    if old:
        await DB.delete_file(old.get("file_id"))
        await DB.profile.update_one({"_id": uid}, {"$unset": {f"uploads.{lang}": ""}})
    folder = uploads_dir(uid)
    if folder.is_dir():
        for path in folder.glob(f"cv_{lang}.*"):
            path.unlink()


def upload_path(uid: str, lang: str) -> Path | None:
    folder = uploads_dir(uid)
    return next(iter(sorted(folder.glob(f"cv_{lang}.*"))), None) if folder.is_dir() else None


# ----------------------------------------------------------- preferences ----
def _list(v) -> list[str]:
    if isinstance(v, str):
        v = re.split(r"[,;\n]", v)
    return [str(x).strip() for x in (v or []) if str(x).strip()]


def _months(v) -> list[str]:
    out = []
    for x in _list(v):
        m = re.fullmatch(r"(\d{4})-(\d{1,2})", x)
        if m and 1 <= int(m.group(2)) <= 12:
            out.append(f"{m.group(1)}-{int(m.group(2)):02d}")
    return out


def _int(v) -> int | None:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def cefr(level) -> str | None:
    s = normalize(str(level or ""))
    m = re.search(r"\b([abc][12])\b", s)
    if m:
        return m.group(1).upper()
    if re.search(r"nati|matern|mother|bilingu|first language", s):
        return "C2"
    if re.search(r"fluent|courant|advanced|avance|professional|excellent|expert", s):
        return "C1"
    if re.search(r"good|bon|upper|working|operational|independent", s):
        return "B2"
    if re.search(r"intermediate|intermediaire|notions|basic|scolaire|elementary|beginner|debutant", s):
        return "B1" if "intermed" in s else "A2"
    return None


def lang_key(name: str) -> str:
    n = normalize(str(name)).strip()
    for key, aliases in LANG_ALIASES.items():
        if any(normalize(a) == n for a in aliases):
            return key
    return n


def normalize_prefs(p: dict | None) -> dict:
    p = dict(p or {})
    dur = p.get("duration_months") if isinstance(p.get("duration_months"), dict) else {}
    ideal, lo, hi = _int(dur.get("ideal")), _int(dur.get("min")), _int(dur.get("max"))
    langs = {}
    raw_langs = p.get("languages") or {}
    if isinstance(raw_langs, list):
        raw_langs = {d.get("language", ""): d.get("level", "") for d in raw_langs if isinstance(d, dict)}
    for name, level in raw_langs.items():
        lv = cefr(level)
        if name and lv:
            langs[lang_key(name)] = lv
    city = str(p.get("home_city") or "").strip()
    cities = [normalize(c).strip() for c in [city] + _list(p.get("home_cities"))]
    return {
        "contract": str(p.get("contract") or "").strip(),
        "start_window": _months(p.get("start_window")),
        "start_negotiable": _months(p.get("start_negotiable")),
        "duration_months": {"ideal": ideal, "min": lo or ideal or 1, "max": hi or ideal or 36},
        "target_roles": _list(p.get("target_roles")),
        "acceptable_roles": _list(p.get("acceptable_roles")),
        "not_interested": _list(p.get("not_interested")),
        "home_city": city,
        "home_country": str(p.get("home_country") or "").strip(),
        "home_cities": list(dict.fromkeys(c for c in cities if c)),
        "open_to_remote": bool(p.get("open_to_remote", True)),
        "open_to_abroad": bool(p.get("open_to_abroad", False)),
        "languages": langs,
        "dealbreakers": _list(p.get("dealbreakers")),
        "notes": str(p.get("notes") or "").strip(),
    }


def render_preferences(p: dict) -> str:
    d = p["duration_months"]
    yes = lambda b: "yes" if b else "no"  # noqa: E731
    lines = [
        "# Job-search preferences (used for the \"is it suitable for me?\" verdict)",
        "",
        "Filled from the uploaded CVs and the review screen of the app. Edit freely.",
        "",
        "## Target",
        f"- Contract: {p['contract'] or 'not stated'}",
        f"- Start: {', '.join(p['start_window']) or 'not stated'}"
        + (f" (negotiable: {', '.join(p['start_negotiable'])})" if p["start_negotiable"] else ""),
        f"- Duration (months): ideal {d['ideal'] or 'not stated'}, min {d['min']}, max {d['max']}",
        "",
        "## Roles",
        f"- Ideal: {', '.join(p['target_roles']) or 'not stated'}",
        f"- Acceptable: {', '.join(p['acceptable_roles']) or 'not stated'}",
        f"- Not interested: {', '.join(p['not_interested']) or 'not stated'}",
        "",
        "## Location",
        f"- Home: {', '.join(x for x in (p['home_city'], p['home_country']) if x) or 'not stated'}",
        f"- Other acceptable cities: {', '.join(c for c in p['home_cities'] if c != normalize(p['home_city']).strip()) or 'none listed'}",
        f"- Full remote OK: {yes(p['open_to_remote'])} · Abroad OK: {yes(p['open_to_abroad'])}",
        "",
        "## Languages",
        f"- {', '.join(f'{k} {v}' for k, v in p['languages'].items()) or 'not stated'}",
        "",
        "## Deal-breakers (→ NOT SUITABLE)",
        *(f"- {x}" for x in p["dealbreakers"] or ["Requires much more experience than the candidate has.",
                                                  "Offer closed or deadline passed.",
                                                  "Signs of a scam (payment asked from the candidate)."]),
    ]
    if p["notes"]:
        lines += ["", "## Notes", p["notes"]]
    lines += ["", "## Machine-readable settings (read by the app and tools/offer_metrics.py: keep in sync with the text above)",
              "```json", json.dumps(p, ensure_ascii=False, indent=2), "```", ""]
    return "\n".join(lines)


# --------------------------------------------------------- master profile ----
def render_master_profile(f: dict, sources: dict[str, str]) -> str:
    """Markdown fact sheet from the 'facts' JSON produced by the extraction prompt."""
    def s(v) -> str:
        return str(v or "").strip()

    name = s(f.get("name")) or "Candidate"
    c = f.get("contact") or {}
    out = [f"# Master profile: {name}", "",
           "**Single source of truth** for every tailored CV and letter. They may only contain facts from",
           "this file (outside the \"To confirm\" section) or from `base_cv_en.json` / `base_cv_fr.json`.", "",
           "Extracted from the uploaded CVs on " + dt.date.today().isoformat() + " ("
           + ", ".join(f"{k}: {v}" for k, v in sources.items()) + "). Edit it if something is wrong.", "",
           "## Identity & contact", f"- Name: {name}"]
    for label, key in (("Email", "email"), ("Phone", "phone"), ("LinkedIn", "linkedin"),
                       ("GitHub", "github"), ("Portfolio", "portfolio")):
        if s(c.get(key)):
            out.append(f"- {label}: {s(c.get(key))}")
    loc = ", ".join(x for x in (s(c.get("city")), s(c.get("country"))) if x)
    if loc:
        out.append(f"- Based in: {loc}")
    out += [f"- Other: {s(x)}" for x in c.get("other") or [] if s(x)]
    if s(f.get("headline")):
        out.append(f"- Headline on the CV: {s(f.get('headline'))}")
    if s(f.get("looking_for")):
        out += ["", "## What I am looking for", f"- {s(f.get('looking_for'))}"]

    if f.get("education"):
        out += ["", "## Education"]
        for e in f["education"]:
            head = f"- **{s(e.get('school'))}**" + (f", {s(e.get('location'))}" if s(e.get("location")) else "")
            head += f": {s(e.get('degree'))}" if s(e.get("degree")) else ""
            head += f" ({s(e.get('dates'))})" if s(e.get("dates")) else ""
            out.append(head)
            out += [f"  - {s(x)}" for x in e.get("details") or [] if s(x)]
    if f.get("experience"):
        out += ["", "## Experience"]
        for e in f["experience"]:
            bits = [s(e.get("role")), s(e.get("location")), s(e.get("dates"))]
            out += ["", f"### {s(e.get('org'))}: " + ", ".join(b for b in bits if b)]
            out += [f"- {s(x)}" for x in e.get("facts") or [] if s(x)]
            if s(e.get("tech")):
                out.append(f"- Tech: {s(e.get('tech'))}")
    if f.get("projects"):
        out += ["", "## Projects"]
        for p in f["projects"]:
            extra = ", ".join(x for x in (s(p.get("context")), s(p.get("dates"))) if x)
            out += ["", f"### {s(p.get('name'))}" + (f" ({extra})" if extra else "")]
            out += [f"- {s(x)}" for x in p.get("facts") or [] if s(x)]
            if s(p.get("tech")):
                out.append(f"- Stack: {s(p.get('tech'))}")
    if f.get("certifications"):
        out += ["", "## Certifications"] + [f"- {s(x)}" for x in f["certifications"] if s(x)]
    skills = f.get("skills") or {}
    if isinstance(skills, list):
        skills = {s(g.get("label")): g.get("items") for g in skills if isinstance(g, dict)}
    if skills:
        out += ["", "## Skills"]
        for label, items in skills.items():
            items = ", ".join(items) if isinstance(items, list) else s(items)
            out.append(f"- **{s(label)}:** {items}")
    if f.get("languages"):
        out += ["", "## Languages"]
        for lg in f["languages"]:
            if isinstance(lg, dict):
                out.append(f"- {s(lg.get('language'))}" + (f" ({s(lg.get('level'))})" if s(lg.get("level")) else ""))
            elif s(lg):
                out.append(f"- {s(lg)}")
    if f.get("other"):
        out += ["", "## Other (volunteering, awards, interests)"] + [f"- {s(x)}" for x in f["other"] if s(x)]
    confirm = [s(x) for x in f.get("to_confirm") or [] if s(x)]
    out += ["", "## To confirm (NOT used on CVs until the user confirms)"]
    out += [f"{i}. {x}" for i, x in enumerate(confirm, 1)] or ["- nothing yet"]
    return "\n".join(out) + "\n"
