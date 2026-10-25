"""Motivation letter JSON -> one-page PDF, in the same typeface as the CV."""

from __future__ import annotations

import datetime as dt
import logging
import re
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from . import paths  # noqa: F401  (makes cv_builder importable)
from cv_builder import ARABIC_CHAR, ARABIC_FALLBACK, FALLBACK_FONTS, FONT_SETS, LINK_RGB, find_font, plain

logging.getLogger("fontTools").setLevel(logging.ERROR)

MONTHS = {
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
           "octobre", "novembre", "décembre"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September",
           "October", "November", "December"],
    "ar": ["جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان", "جويلية", "أوت", "سبتمبر", "أكتوبر", "نوفمبر",
           "ديسمبر"],
}
RTL = ("ar",)
AR_CITIES = {"tunis": "تونس", "sfax": "صفاقس", "sousse": "سوسة", "ariana": "أريانة", "ben arous": "بن عروس",
             "nabeul": "نابل", "bizerte": "بنزرت", "monastir": "المنستير", "gabes": "قابس", "gabès": "قابس",
             "kairouan": "القيروان", "manouba": "منوبة", "la marsa": "المرسى", "mahdia": "المهدية",
             "gafsa": "قفصة", "medenine": "مدنين", "béja": "باجة", "beja": "باجة", "jendouba": "جندوبة",
             "kasserine": "القصرين", "sidi bouzid": "سيدي بوزيد", "tozeur": "توزر", "kef": "الكاف",
             "le kef": "الكاف", "tataouine": "تطاوين", "zaghouan": "زغوان", "siliana": "سليانة", "kebili": "قبلي",
             "hammamet": "الحمامات", "djerba": "جربة", "carthage": "قرطاج", "la goulette": "حلق الوادي"}


def date_line(lang: str, city: str, day: dt.date | None = None) -> str:
    d = day or dt.date.today()
    if lang == "fr":
        text = f"le {'1er' if d.day == 1 else d.day} {MONTHS['fr'][d.month - 1]} {d.year}"
        return f"{city}, {text}" if city else text.capitalize()
    if lang == "ar":  # "تونس في 25 أكتوبر 2026"
        text = f"{d.day} {MONTHS['ar'][d.month - 1]} {d.year}"
        city = AR_CITIES.get(city.strip().lower(), city.strip()) if city else ""
        if not city:
            return text
        # a line that starts with a Latin word is laid out left to right: put the date first then
        return f"{city} في {text}" if re.match(r"[؀-ۿ]", city) else f"{text}، {city}"
    text = f"{d.day} {MONTHS['en'][d.month - 1]} {d.year}"
    return f"{city}, {text}" if city else text


def subject_line(lang: str, subject: str) -> str:
    s = plain(subject).strip()
    low = s.lower()
    if low.startswith(("objet", "subject", "re:", "الموضوع")):
        return s
    return f"Objet : {s}" if lang == "fr" else f"الموضوع: {s}" if lang == "ar" else f"Subject: {s}"


def letter_lines(letter: dict, lang: str) -> list[str]:
    """The letter as plain lines (used by the language check and the copy button)."""
    out = [subject_line(lang, letter.get("subject", "")), "", letter.get("greeting", ""), ""]
    for p in letter.get("paragraphs", []):
        out += [p, ""]
    out += [letter.get("closing", ""), "", letter.get("signature", "")]
    return out


class _Letter(FPDF):
    def __init__(self, font_key: str, size: float, rtl: bool = False, arabic_words: bool = False):
        super().__init__(unit="pt", format="A4")
        self.size = size
        self.rtl = rtl
        if rtl:  # Arabic: a font with Arabic letters, shaped and ordered by the cells
            font_key = "arabic"
            self.set_text_shaping(use_shaping_engine=True)
        self.set_margins(64, 56, 64)
        self.set_auto_page_break(True, margin=50)
        self.c_margin = 0
        self.family = "helvetica"
        for key in [font_key] + [k for k in FONT_SETS if k != font_key]:
            found = {st: find_font(c) for st, c in FONT_SETS[key].items()}
            if all(found.values()):
                for st, p in found.items():
                    self.add_font("body", st, str(p))
                self.family = "body"
                break
        fb = find_font(FALLBACK_FONTS)
        names = []
        if fb and self.family == "body":
            self.add_font("fallback", "", str(fb))
            names.append("fallback")
        if arabic_words and not rtl and self.family == "body":  # an Arabic company name in a French letter
            ar = find_font(ARABIC_FALLBACK)
            if ar:
                self.add_font("fallback_ar", "", str(ar))
                names.append("fallback_ar")
                self.set_text_shaping(use_shaping_engine=True)
        if names:
            self.set_fallback_fonts(names, exact_match=False)

    def font(self, style: str = "", size: float | None = None):
        self.set_font(self.family, style, size or self.size)

    def para(self, text: str, style: str = "", align: str = "J", after: float = 0.0, size: float | None = None):
        self.font(style, size)
        lead = (size or self.size) * 1.38
        if self.rtl:  # mirrored: the start of a line is on the right, a justified RTL paragraph is right-aligned
            align = {"L": "R", "R": "L", "J": "R"}.get(align, align)
        self.multi_cell(0, lead, plain(text), align=align, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        if after:
            self.ln(after)


def _render(letter: dict, cv: dict, lang: str, city: str, font_key: str, size: float) -> _Letter:
    pdf = _Letter(font_key, size, rtl=lang in RTL,
                  arabic_words=bool(ARABIC_CHAR.search(" ".join(map(str, letter.values())) + str(cv.get("contact")))))
    name = plain(cv.get("name", ""))
    pdf.set_title(f"{name} - {({'fr': 'Lettre de motivation', 'ar': 'رسالة تحفيز'}).get(lang, 'Cover letter')}")
    pdf.set_author(name)
    pdf.set_creator("Resumo")
    pdf.add_page()

    pdf.para(name, "B", align="L", size=size + 3.5)
    contact = cv.get("contact") or []
    if contact and isinstance(contact[0], dict):
        contact = [contact]
    items = [it.get("text", "") for line in contact for it in line if it.get("text")]
    if items:
        pdf.set_text_color(*LINK_RGB)
        pdf.para("  ·  ".join(items), align="L", size=size - 1.5)
        pdf.set_text_color(0, 0, 0)
    pdf.ln(size * 1.6)

    pdf.para(date_line(lang, city), align="R", after=size * 0.8)
    for line in letter.get("recipient") or []:
        if str(line).strip():
            pdf.para(str(line), align="L")
    pdf.ln(size * 1.4)
    pdf.para(subject_line(lang, letter.get("subject", "")), "B", align="L", after=size * 1.2)
    pdf.para(letter.get("greeting", ""), align="L", after=size * 0.7)
    for p in letter.get("paragraphs") or []:
        pdf.para(p, after=size * 0.7)
    pdf.ln(size * 0.2)
    pdf.para(letter.get("closing", ""), align="L", after=size * 1.6)
    pdf.para(letter.get("signature", "") or name, "B", align="L")
    return pdf


def build_letter(letter: dict, cv: dict, lang: str, out: Path, city: str = "") -> int:
    """Write the letter PDF; shrinks the font a little if needed to keep one page. Returns pages."""
    font_key = (cv.get("meta") or {}).get("font", "palatino")
    sizes = (10.5, 10.0, 9.5, 9.0)
    for size in sizes:
        pdf = _render(letter, cv, lang, city, font_key, size)
        if pdf.page_no() == 1 or size == sizes[-1]:
            out.parent.mkdir(parents=True, exist_ok=True)
            pdf.output(str(out))
            return pdf.page_no()
    raise AssertionError("unreachable")
