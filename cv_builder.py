"""
cv_builder.py - render a CV content JSON into a one-page, ATS-friendly PDF.

The layout reproduces a classic one-column LaTeX CV (Palatino serif,
small-caps section titles with a rule, en-dash bullets, blue links). All
vertical spacing is measured from a LaTeX original, baseline to baseline.

Usage:
    python cv_builder.py output/<slug>/content_<slug>.json
    python cv_builder.py profile/base_cv_en.json --out base_en.pdf --preview

Options:
    --out PATH     PDF path (default: <Name>_<slug>.pdf next to the JSON)
    --preview      also write a PNG of page 1 next to the PDF (needs PyMuPDF)
    --no-fit       do not shrink the layout to keep the CV on one page

Exit codes: 0 = OK (1 page), 2 = CV still longer than one page (trim content),
            1 = error (bad JSON, missing font, ...).

JSON schema: see profile/base_cv_en.json. Every free-text field accepts **bold**.
Section types: summary, experience, education, projects, skills, list, text.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import unicodedata
from pathlib import Path

logging.getLogger("fontTools").setLevel(logging.ERROR)
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

try:
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos
except ImportError:  # pragma: no cover
    sys.exit("fpdf2 is missing: run  pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parent

# ---------------------------------------------------------------- fonts ----
# Palatino Linotype (Windows) / Book Antiqua (Office) / TeX Gyre Pagella are all
# Palatino designs - the closest match to the URW Palladio of the original CV.
FONT_SETS = {
    "palatino": {
        "": ["pala.ttf", "BKANT.TTF", "texgyrepagella-regular.otf"],
        "B": ["palab.ttf", "ANTQUAB.TTF", "texgyrepagella-bold.otf"],
        "I": ["palai.ttf", "ANTQUAI.TTF", "texgyrepagella-italic.otf"],
        "BI": ["palabi.ttf", "ANTQUABI.TTF", "texgyrepagella-bolditalic.otf"],
    },
    "georgia": {
        "": ["georgia.ttf"], "B": ["georgiab.ttf"], "I": ["georgiai.ttf"], "BI": ["georgiaz.ttf"],
    },
    "times": {
        "": ["times.ttf"], "B": ["timesbd.ttf"], "I": ["timesi.ttf"], "BI": ["timesbi.ttf"],
    },
    "calibri": {
        "": ["calibri.ttf"], "B": ["calibrib.ttf"], "I": ["calibrii.ttf"], "BI": ["calibriz.ttf"],
    },
    # Arabic CVs (meta.language "ar"): a font with Arabic letters, no italic (Arabic has none)
    "arabic": {
        "": ["arial.ttf", "tahoma.ttf", "NotoNaskhArabic-Regular.ttf", "NotoSansArabic-Regular.ttf", "DejaVuSans.ttf"],
        "B": ["arialbd.ttf", "tahomabd.ttf", "NotoNaskhArabic-Bold.ttf", "NotoSansArabic-Bold.ttf", "DejaVuSans-Bold.ttf"],
        "I": ["arial.ttf", "tahoma.ttf", "NotoNaskhArabic-Regular.ttf", "NotoSansArabic-Regular.ttf", "DejaVuSans.ttf"],
        "BI": ["arialbd.ttf", "tahomabd.ttf", "NotoNaskhArabic-Bold.ttf", "NotoSansArabic-Bold.ttf", "DejaVuSans-Bold.ttf"],
    },
}
RTL_LANGS = ("ar",)
FALLBACK_FONTS = ["seguisym.ttf", "segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"]
# a word in Arabic letters inside a French or English document (a company name): drawn with this font
ARABIC_FALLBACK = ["arial.ttf", "tahoma.ttf", "NotoNaskhArabic-Regular.ttf", "DejaVuSans.ttf"]
ARABIC_CHAR = re.compile(r"[\u0600-\u06FF]")


def font_dirs() -> list[Path]:
    dirs = [ROOT / "fonts"]
    if os.name == "nt":
        windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
        dirs += [windir / "Fonts",
                 Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"]
    else:
        dirs += [Path("/Library/Fonts"), Path.home() / "Library/Fonts",
                 Path("/usr/share/fonts"), Path.home() / ".fonts"]
    return [d for d in dirs if d.is_dir()]


def find_font(candidates: list[str]) -> Path | None:
    for d in font_dirs():
        for name in candidates:
            if (d / name).is_file():
                return d / name
    return None


# ---------------------------------------------------------------- text -----
def md(text: str) -> str:
    """Keep **bold**, neutralise every other fpdf2 markdown marker (-- __ ~~)."""
    text = nbsp(str(text))
    for marker in ("__", "--", "~~"):
        text = text.replace(marker, "\\" + marker)  # one backslash escapes the whole marker
    return text


NBSP_RULES = [
    (re.compile(r"(\d) (?=\d{3}\b)"), "\\1\u00a0"),                 # 1 485
    (re.compile(r"(\d) (?=[%€$])"), "\\1\u00a0"),                   # 45 %
    (re.compile(r" (?=[:;!?»](\s|$))"), "\u00a0"),                  # French punctuation
    (re.compile(r"\b(ISO(?:/IEC)?|IEC|IPC|EX|ISO/IEC) (?=\d)"), "\\1\u00a0"),  # ISO/IEC 42001
]


def nbsp(text: str) -> str:
    """Non-breaking spaces where a line break would look wrong."""
    for rx, repl in NBSP_RULES:
        text = rx.sub(repl, text)
    return text


def plain(text: str) -> str:
    return str(text).replace("**", "")


# ---------------------------------------------------------------- layout ---
LINK_RGB = (0, 70, 160)
DEFAULT_TITLES = {
    "en": {"summary": "Profile", "experience": "Experience", "education": "Education",
           "projects": "Personal Projects", "skills": "Technical Skills and Languages",
           "list": "Certifications"},
    "fr": {"summary": "Profil", "experience": "Expérience", "education": "Formation",
           "projects": "Projets personnels", "skills": "Compétences techniques et langues",
           "list": "Certifications"},
    "ar": {"summary": "الملف الشخصي", "experience": "الخبرة المهنية", "education": "التعليم",
           "projects": "المشاريع الشخصية", "skills": "المهارات التقنية واللغات", "list": "الشهادات"},
}

# baseline-to-baseline distances (pt), measured on the original LaTeX PDF
GAP = {
    "name": 30.2,            # page top -> name baseline
    "headline": 13.0,
    "contact": 14.9,
    "contact_line": 12.0,
    "first_heading": 23.9,   # last contact line -> first section title
    "heading": 19.0,         # last text line -> section title
    "rule": 6.3,             # section title baseline -> rule
    "after_rule": 15.1,      # rule -> first line of the section
    "line": 9.95,            # body text
    "skills_line": 11.1,
    "header_to_bullets": 14.1,
    "entry": 14.8,           # last line of an entry -> next entry header
    "edu_entry": 14.0,
    "project": 14.9,
}


class CV(FPDF):
    def __init__(self, data: dict, scale: float = 1.0):
        super().__init__(unit="pt", format="A4")
        self.data = data
        self.s = scale
        self.lang = data.get("meta", {}).get("language", "en")
        m = 36.85  # 1.3 cm, as in the original
        self.set_margins(m, 20, m)
        self.set_auto_page_break(True, margin=22)
        self.c_margin = 0
        self.content_w = self.w - 2 * m
        self.bl = 0.0  # baseline of the last thing drawn
        self.warnings: list[str] = []
        # right-to-left (Arabic): mirrored layout, every text placed through cells (they apply the
        # bidirectional algorithm and the letter shaping; text() would not)
        self.rtl = self.lang in RTL_LANGS
        self._load_fonts("arabic" if self.rtl else data.get("meta", {}).get("font", "palatino"))
        if self.rtl:
            self.set_text_shaping(use_shaping_engine=True)
        name = plain(data.get("name", "CV"))
        self.set_title(f"{name} - CV")
        self.set_author(name)
        self.set_subject(plain(data.get("headline", "")))
        self.set_creator("cv_builder.py")

    def _load_fonts(self, key: str):
        for style, cands in FONT_SETS.get(key, FONT_SETS["palatino"]).items():
            p = find_font(cands)
            if p is None:
                raise SystemExit(
                    f"Font for '{key}' style '{style or 'regular'}' not found "
                    f"(looked for {cands}). Put the TTF files in {ROOT / 'fonts'} "
                    f"or set meta.font to one of {list(FONT_SETS)}.")
            self.add_font("body", style, str(p))
        fb = find_font(FALLBACK_FONTS)
        names = []
        if fb:
            self.add_font("fallback", "", str(fb))
            names.append("fallback")
        if not self.rtl and ARABIC_CHAR.search(json.dumps(self.data, ensure_ascii=False)):
            ar = find_font(ARABIC_FALLBACK)
            if ar:  # shaped and ordered right to left inside the line
                self.add_font("fallback_ar", "", str(ar))
                names.append("fallback_ar")
                self.set_text_shaping(use_shaping_engine=True)
        if names:
            self.set_fallback_fonts(names, exact_match=False)

    # -- helpers --------------------------------------------------------
    def g(self, key: str) -> float:
        return GAP[key] * self.s

    def font(self, style: str = "", size: float = 9.0):
        self.set_font("body", style, size * self.s)

    @property
    def bottom(self) -> float:
        return self.h - self.b_margin

    def advance(self, gap: float, need: float = 0.0) -> float:
        """Move the baseline down by `gap`; start a new page if it would not fit."""
        if self.bl + gap + need > self.bottom:
            self.add_page()
            self.bl = self.t_margin + 8 * self.s
            return self.bl
        self.bl += gap
        return self.bl

    def _cell_offset(self, lead: float) -> float:
        # fpdf2 draws a line's baseline at  top + lead/2 + 0.3 * font size
        return lead / 2 + 0.3 * self.font_size

    def flow(self, text: str, gap: float, lead: float | None = None, indent: float = 0.0,
             align: str = "J"):
        """Justified, wrapping paragraph whose first baseline sits `gap` below the last one."""
        lead = lead or self.g("line")
        self.font("", 9)
        base = self.advance(gap, 0)
        if self.rtl:  # Arabic: right-aligned (justified RTL text would push its last line to the left)
            self.set_xy(self.l_margin, base - self._cell_offset(lead))
            self.multi_cell(self.content_w - indent, lead, md(text), align="R", markdown=True,
                            new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.font("", 9)
            self.bl = self.get_y() - lead + self._cell_offset(lead)
            return
        self.set_xy(self.l_margin + indent, base - self._cell_offset(lead))
        self.multi_cell(self.content_w - indent, lead, md(text), align=align, markdown=True,
                        new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.font("", 9)
        self.bl = self.get_y() - lead + self._cell_offset(lead)

    def bullets(self, items: list[str], first_gap: float):
        indent = 9.9 * self.s
        for i, it in enumerate(items):
            gap = first_gap if i == 0 else self.g("line")
            base = self.advance(gap, 0)
            self.font("", 9)
            if self.rtl:
                self.text(self.w - self.r_margin - 0.4 - self.get_string_width("\u2013"), base, "\u2013")
            else:
                self.text(self.l_margin + 0.4, base, "\u2013")
            self.bl = base - gap  # let flow() re-apply the same gap
            self.flow(it, gap, indent=indent)

    def centered(self, text: str, base: float, style: str, size: float, url: str = ""):
        self.font(style, size)
        w = self.get_string_width(text)
        x = (self.w - w) / 2
        if self.rtl:
            self.at(self.l_margin, base, self.content_w, text, "C")
        else:
            self.text(x, base, text)
        if url:
            self.link(x, base - self.font_size * 0.8, w, self.font_size, url)

    def at(self, x: float, base: float, w: float, text: str, align: str, markdown: bool = False):
        """One line of text in a cell whose baseline is `base` (cells shape Arabic and order mixed text)."""
        h = self.font_size * 1.2
        self.set_xy(x, base - (h / 2 + 0.3 * self.font_size))
        self.cell(w, h, text, align=align, markdown=markdown)

    # -- blocks ---------------------------------------------------------
    def top(self):
        d = self.data
        self.bl = self.g("name")
        self.centered(plain(d.get("name", "")), self.bl, "B", 14.4)
        if d.get("headline"):
            self.bl += self.g("headline")
            self.centered(plain(d["headline"]), self.bl, "I", 9)
        lines = d.get("contact", [])
        if lines and isinstance(lines[0], dict):
            lines = [lines]
        gap = 11 * self.s
        self.set_text_color(*LINK_RGB)
        for i, line in enumerate(lines):
            self.bl += self.g("contact" if i == 0 else "contact_line")
            self.font("", 9)
            widths = [self.get_string_width(it["text"]) for it in line]
            x = (self.w - sum(widths) - gap * (len(line) - 1)) / 2
            if self.rtl:  # first item on the right
                line, widths = line[::-1], widths[::-1]
            for it, w in zip(line, widths):
                if self.rtl:
                    self.at(x, self.bl, w + 0.5, it["text"], "C")
                else:
                    self.text(x, self.bl, it["text"])
                if it.get("url"):
                    self.link(x, self.bl - 7 * self.s, w, 9 * self.s, it["url"])
                x += w + gap
        self.set_text_color(0, 0, 0)

    def heading(self, title: str, first: bool):
        big, small = 12 * self.s, 9.6 * self.s
        base = self.advance(self.g("first_heading" if first else "heading"),
                            need=self.g("rule") + self.g("after_rule") + 2 * self.g("line"))
        x = self.l_margin
        if self.rtl:  # Arabic has no capitals: a bold title on the right
            self.set_font("body", "B", big)
            self.at(self.l_margin, base, self.content_w, plain(title), "R")
            rule_y = base + self.g("rule")
            self.set_line_width(0.8)
            self.line(self.l_margin, rule_y, self.w - self.r_margin, rule_y)
            self.bl = rule_y
            self.pending = self.g("after_rule")
            return
        # fake small caps, exactly like LaTeX \scshape with Palatino
        runs: list[list] = []
        for ch in plain(title):
            size = big if (ch.isupper() or not ch.isalpha()) else small
            if runs and runs[-1][1] == size:
                runs[-1][0] += ch.upper()
            else:
                runs.append([ch.upper(), size])
        for txt, size in runs:
            self.set_font("body", "B", size)
            self.text(x, base, txt)
            x += self.get_string_width(txt)
        rule_y = base + self.g("rule")
        self.set_line_width(0.8)
        self.line(self.l_margin, rule_y, self.w - self.r_margin, rule_y)
        self.bl = rule_y
        self.pending = self.g("after_rule")

    def take(self, default: float) -> float:
        gap, self.pending = (self.pending if self.pending is not None else default), None
        return gap

    def entry_header(self, gap: float, bold: str, italic: str, right: str):
        """Bold org + italic role on the left, dates | location on the right (mirrored in Arabic)."""
        base = self.advance(gap, need=self.g("header_to_bullets"))
        if self.rtl:
            self.font("B", 9)
            left = self.get_string_width(plain(bold))
            head = f"**{plain(bold)}**"
            if italic:
                self.font("", 9)
                left += self.get_string_width("، " + plain(italic))
                head += "، " + plain(italic)
            self.font("", 9)
            self.at(self.l_margin, base, self.content_w, head, "R", markdown=True)
            if right:
                rw = self.get_string_width(right)
                if rw + left + 6 > self.content_w:
                    msg = (f"header line too long (text overlaps): {plain(bold)} - shorten the "
                           f"role/degree or the location")
                    if msg not in self.warnings:
                        self.warnings.append(msg)
                    print(f"  ! {msg}", file=sys.stderr)
                self.at(self.l_margin, base, rw + 1, right, "L")
            return
        x = self.l_margin
        self.font("B", 9)
        self.text(x, base, plain(bold))
        x += self.get_string_width(plain(bold))
        if italic:
            self.font("", 9)
            self.text(x, base, ", ")
            x += self.get_string_width(", ")
            self.font("I", 9)
            self.text(x, base, plain(italic))
            x += self.get_string_width(plain(italic))
        if right:
            self.font("", 9)
            rx = self.w - self.r_margin - self.get_string_width(right)
            if rx < x + 6:
                msg = (f"header line too long (text overlaps): {plain(bold)} - shorten the "
                       f"role/degree or the location")
                if msg not in self.warnings:
                    self.warnings.append(msg)
                print(f"  ! {msg}", file=sys.stderr)
            self.text(rx, base, right)

    # -- sections -------------------------------------------------------
    def render(self):
        self.add_page()
        self.top()
        titles = DEFAULT_TITLES.get(self.lang, DEFAULT_TITLES["en"])
        for i, sec in enumerate(self.data.get("sections", [])):
            kind = sec.get("type")
            handler = getattr(self, f"sec_{kind}", None)
            if handler is None:
                raise SystemExit(f"Unknown section type: {kind!r} "
                                 "(use summary, experience, education, projects, skills, list, text)")
            self.heading(sec.get("title") or titles.get(kind, kind.title()), first=(i == 0))
            handler(sec)

    def sec_summary(self, sec):
        self.flow(sec.get("text", ""), self.take(0))

    sec_text = sec_summary

    def _entries(self, entries, between: str):
        for e in entries:
            right = "  |  ".join(p for p in (e.get("dates", ""), e.get("location", "")) if p)
            self.entry_header(self.take(self.g(between)), e.get("org", ""), e.get("role", ""), right)
            if e.get("bullets"):
                self.bullets(e["bullets"], self.g("header_to_bullets"))

    def sec_experience(self, sec):
        self._entries(sec.get("entries", []), "entry")

    def sec_education(self, sec):
        self._entries(sec.get("entries", []), "edu_entry")

    @property
    def colon(self) -> str:
        # French typography puts a (non-breaking) space before the colon
        return "\u00a0:" if self.lang == "fr" else ":"  # Arabic: "المهارات:" like English

    def sec_projects(self, sec):
        for p in sec.get("entries", []):
            self.entry_header(self.take(self.g("project")), p.get("name", ""),
                              p.get("role", ""), p.get("dates", ""))
            if p.get("text"):
                self.flow(p["text"], self.g("line"))
            if p.get("bullets"):
                self.bullets(p["bullets"], self.g("line"))
            if p.get("tech"):
                label = {"fr": "Technologies", "ar": "التقنيات"}.get(self.lang, "Stack")
                self.flow(f"**{label}{self.colon}** {p['tech']}", self.g("line"))

    def sec_skills(self, sec):
        lead = self.g("skills_line")
        for g in sec.get("groups", []):
            items = g.get("items", "")
            if isinstance(items, list):
                items = ", ".join(items)
            self.flow(f"**{g.get('label', '')}{self.colon}** {items}", self.take(lead), lead=lead)

    def sec_list(self, sec):
        self.bullets(sec.get("items", []), self.take(self.g("line")))

    pending: float | None = None


# ---------------------------------------------------------------- main -----
def build_report(data: dict, out: Path, fit: bool = True) -> tuple[int, float, list[str]]:
    """Render the CV, shrinking it (down to 90 %) until it fits one page.
    Returns (pages, scale, layout warnings)."""
    scales = [round(1 - 0.01 * i, 2) for i in range(11)] if fit else [1.0]
    for s in scales:
        cv = CV(data, s)
        cv.render()
        pages = cv.page_no()
        if pages == 1 or s == scales[-1]:
            out.parent.mkdir(parents=True, exist_ok=True)
            cv.output(str(out))
            return pages, s, cv.warnings
    raise AssertionError("unreachable")


def build(data: dict, out: Path, fit: bool = True) -> tuple[int, float]:
    pages, scale, _ = build_report(data, out, fit)
    return pages, scale


def file_stem(name: str) -> str:
    """'Hélène DUPONT' -> 'Helene_DUPONT' (ASCII only, safe for ATS uploads)."""
    ascii_name = unicodedata.normalize("NFKD", plain(name)).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "_", ascii_name).strip("_") or "CV"


def default_out(json_path: Path, data: dict) -> Path:
    slug = json_path.stem
    slug = slug[len("content_"):] if slug.startswith("content_") else slug
    return json_path.with_name(f"{file_stem(data.get('name', 'CV'))}_{slug}.pdf")


def _strings(node, skip=("meta", "url")):
    if isinstance(node, str):
        yield node
    elif isinstance(node, list):
        for x in node:
            yield from _strings(x, skip)
    elif isinstance(node, dict):
        for k, v in node.items():
            if k not in skip:
                yield from _strings(v, skip)


def keyword_report(data: dict, keywords: str) -> tuple[list[str], list[str]]:
    """Which job keywords literally appear in the CV text (what an ATS matches)."""
    blob = " ".join(plain(s) for s in _strings(data)).lower()
    found, missing = [], []
    for kw in (k.strip() for k in re.split(r"[,;\n]", keywords) if k.strip()):
        hit = re.search(r"(?<!\w)" + re.escape(kw.lower()) + r"(?!\w)", blob)
        (found if hit else missing).append(kw)
    return found, missing


def preview(pdf_path: Path) -> Path | None:
    try:
        import fitz  # PyMuPDF
    except ImportError:
        print("  (preview skipped: pip install pymupdf)")
        return None
    png = pdf_path.with_suffix(".png")
    fitz.open(str(pdf_path))[0].get_pixmap(dpi=110).save(str(png))
    return png


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("json", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--no-fit", action="store_true")
    ap.add_argument("--keywords", help='comma-separated job keywords to check, e.g. "RAG, LLM, Docker"')
    a = ap.parse_args(argv)

    try:
        data = json.loads(a.json.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR reading {a.json}: {exc}", file=sys.stderr)
        return 1

    out = a.out or default_out(a.json, data)
    pages, scale = build(data, out, fit=not a.no_fit)
    print(f"{'OK' if pages == 1 else 'TOO LONG'}: {out}  "
          f"({pages} page{'s' * (pages > 1)}, scale {scale:.3f})")
    if scale < 1.0 and pages == 1:
        print("  note: layout was shrunk to fit one page; consider trimming content.")
    if a.preview:
        png = preview(out)
        if png:
            print(f"  preview: {png}")
    if a.keywords:
        found, missing = keyword_report(data, a.keywords)
        total = len(found) + len(missing)
        print(f"  ATS keywords: {len(found)}/{total} found"
              + (f" | missing: {', '.join(missing)}" if missing else ""))
    if pages > 1:
        print("  -> remove or shorten bullets/projects until it fits on one page.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
