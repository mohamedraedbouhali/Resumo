"""Editable Word versions (.docx) of the tailored CV and the motivation letter, plus a ZIP of everything.

Same content and order as the PDFs (cv_builder.py / letter_pdf.py), in a clean one-column layout
that Word, Google Docs and LibreOffice open without surprises.
"""

from __future__ import annotations

import datetime as dt
import io
import re
import zipfile

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from .letter_pdf import date_line, subject_line

FONT = "Palatino Linotype"
LINK = RGBColor(0x00, 0x46, 0xA0)
TITLES = {
    "en": {"summary": "Profile", "experience": "Experience", "education": "Education", "projects": "Projects",
           "skills": "Skills", "list": "Certifications"},
    "fr": {"summary": "Profil", "experience": "Expérience", "education": "Formation", "projects": "Projets",
           "skills": "Compétences", "list": "Certifications"},
    "ar": {"summary": "الملف الشخصي", "experience": "الخبرة المهنية", "education": "التعليم", "projects": "المشاريع",
           "skills": "المهارات", "list": "الشهادات"},
}
RTL_FONT = "Arial"
ARABIC = re.compile(r"[؀-ۿ]")


# element order required by the OOXML schema inside w:rPr and w:pPr (Word refuses other orders)
RPR_ORDER = ["rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps", "strike", "dstrike", "outline",
             "shadow", "emboss", "imprint", "noProof", "snapToGrid", "vanish", "webHidden", "color", "spacing", "w",
             "kern", "position", "sz", "szCs", "highlight", "u", "effect", "bdr", "shd", "fitText", "vertAlign",
             "rtl", "cs", "em", "lang", "eastAsianLayout", "specVanish", "oMath"]
PPR_ORDER = ["pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl", "numPr",
             "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap",
             "overflowPunct", "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd", "snapToGrid",
             "spacing", "ind", "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc", "textDirection",
             "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr", "pPrChange"]


def _put(parent, tag: str, order: list[str], val: str | None = None):
    """Set the child w:<tag> of a w:rPr / w:pPr at its schema position (replaces an existing one)."""
    old = parent.find(qn(f"w:{tag}"))
    if old is not None:
        parent.remove(old)
    el = OxmlElement(f"w:{tag}")
    if val is not None:
        el.set(qn("w:val"), val)
    rank = order.index(tag)
    for i, child in enumerate(parent):
        name = child.tag.split("}")[-1]
        if name in order and order.index(name) > rank:
            parent.insert(i, el)
            return el
    parent.append(el)
    return el


def _make_rtl(doc) -> None:
    """Arabic document: every paragraph right-to-left (start = right, Word mirrors the layout), and every
    run carries the complex-script properties Word uses for Arabic (font, size, bold, rtl)."""
    for style_name in ("Normal", "List Bullet"):
        st = doc.styles[style_name]
        st.font.name = RTL_FONT
        st.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:cs"), RTL_FONT)
    normal_size = doc.styles["Normal"].font.size
    for par in doc.paragraphs:
        _put(par._p.get_or_add_pPr(), "bidi", PPR_ORDER)
        for run in par.runs:
            r_pr = run._r.get_or_add_rPr()
            fonts = r_pr.get_or_add_rFonts()
            for k in ("w:ascii", "w:hAnsi", "w:cs"):
                fonts.set(qn(k), RTL_FONT)
            if run.bold:
                _put(r_pr, "bCs", RPR_ORDER)
            size = run.font.size or normal_size
            if size is not None:
                _put(r_pr, "szCs", RPR_ORDER, str(int(round(size.pt * 2))))
            if ARABIC.search(run.text or ""):
                _put(r_pr, "rtl", RPR_ORDER)


def _base(margin_cm: float, size: float) -> Document:
    doc = Document()
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
    sec.left_margin = sec.right_margin = Cm(margin_cm)
    sec.top_margin = sec.bottom_margin = Cm(margin_cm * 0.9)
    style = doc.styles["Normal"]
    style.font.name = FONT
    style.font.size = Pt(size)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    style.paragraph_format.space_after = Pt(0)
    style.paragraph_format.space_before = Pt(0)
    return doc


def _runs(par, text: str, size: float | None = None, italic: bool = False, color: RGBColor | None = None):
    """Add text to a paragraph, turning **bold** markers into bold runs."""
    for i, part in enumerate(re.split(r"\*\*", str(text))):
        if not part:
            continue
        run = par.add_run(part)
        run.bold = i % 2 == 1
        run.italic = italic
        if size:
            run.font.size = Pt(size)
        if color is not None:
            run.font.color.rgb = color
    return par


def _rule(par):
    """A thin line under a paragraph (section titles)."""
    border = _put(par._p.get_or_add_pPr(), "pBdr", PPR_ORDER)  # at its schema place (before w:spacing)
    bottom = OxmlElement("w:bottom")
    for k, v in (("w:val", "single"), ("w:sz", "8"), ("w:space", "1"), ("w:color", "000000")):
        bottom.set(qn(k), v)
    border.append(bottom)


def _heading(doc, title: str):
    par = doc.add_paragraph()
    par.paragraph_format.space_before = Pt(9)
    par.paragraph_format.space_after = Pt(4)
    run = par.add_run(title)
    run.bold = True
    run.font.size = Pt(11.5)
    run.font.small_caps = True
    _rule(par)


def _bullet(doc, text: str):
    par = doc.add_paragraph(style="List Bullet")
    par.paragraph_format.space_after = Pt(1)
    _runs(par, text)
    return par


def _entry_header(doc, bold: str, italic: str, right: str, width_cm: float, rtl: bool = False):
    if rtl:  # right-to-left: the dates go on their own line (tab stops do not mirror reliably)
        par = doc.add_paragraph()
        par.paragraph_format.space_before = Pt(4)
        par.add_run(bold.replace("**", "")).bold = True
        if italic:
            par.add_run("، " + italic.replace("**", ""))
        if right:
            sub = doc.add_paragraph()
            r = sub.add_run(right)
            r.font.size = Pt(8.5)
            r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
        return par
    par = doc.add_paragraph()
    par.paragraph_format.space_before = Pt(4)
    par.paragraph_format.tab_stops.add_tab_stop(Cm(width_cm), WD_TAB_ALIGNMENT.RIGHT)
    run = par.add_run(bold.replace("**", ""))
    run.bold = True
    if italic:
        par.add_run(", ")
        run = par.add_run(italic.replace("**", ""))
        run.italic = True
    if right:
        par.add_run("\t" + right)
    return par


def cv_docx(cv: dict) -> bytes:
    lang = (cv.get("meta") or {}).get("language", "en")
    rtl = lang == "ar"
    titles = TITLES.get(lang, TITLES["en"])
    doc = _base(1.3, 9.5)
    width = 21.0 - 2 * 1.3
    name = doc.add_paragraph()
    name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = name.add_run(cv.get("name", "").replace("**", ""))
    run.bold = True
    run.font.size = Pt(16)
    if cv.get("headline"):
        par = doc.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _runs(par, cv["headline"], italic=True)
    contact = cv.get("contact") or []
    if contact and isinstance(contact[0], dict):
        contact = [contact]
    for line in contact:
        par = doc.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.add_run("   ·   ".join(it.get("text", "") for it in line)).font.color.rgb = LINK
    colon = " :" if lang == "fr" else ":"
    for sec in cv.get("sections", []):
        kind = sec.get("type")
        _heading(doc, sec.get("title") or titles.get(kind, kind.title()))
        if kind in ("summary", "text"):
            par = doc.add_paragraph()
            par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            _runs(par, sec.get("text", ""))
        elif kind in ("experience", "education"):
            for e in sec.get("entries", []):
                right = "  |  ".join(p for p in (e.get("dates", ""), e.get("location", "")) if p)
                _entry_header(doc, e.get("org", ""), e.get("role", ""), right, width, rtl)
                for b in e.get("bullets", []):
                    _bullet(doc, b)
        elif kind == "projects":
            for p in sec.get("entries", []):
                _entry_header(doc, p.get("name", ""), p.get("role", ""), p.get("dates", ""), width, rtl)
                if p.get("text"):
                    par = doc.add_paragraph()
                    par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                    _runs(par, p["text"])
                for b in p.get("bullets", []):
                    _bullet(doc, b)
                if p.get("tech"):
                    par = doc.add_paragraph()
                    label = {"fr": "Technologies", "ar": "التقنيات"}.get(lang, "Stack")
                    _runs(par, f"**{label}{colon}** {p['tech']}")
        elif kind == "skills":
            for g in sec.get("groups", []):
                items = g.get("items", "")
                items = ", ".join(items) if isinstance(items, list) else items
                par = doc.add_paragraph()
                par.paragraph_format.space_after = Pt(1)
                _runs(par, f"**{g.get('label', '')}{colon}** {items}")
        elif kind == "list":
            for it in sec.get("items", []):
                _bullet(doc, it)
    if rtl:
        _make_rtl(doc)
    doc.core_properties.author = cv.get("name", "").replace("**", "")
    doc.core_properties.title = f"{doc.core_properties.author} - CV"
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def letter_docx(letter: dict, cv: dict, lang: str, city: str = "") -> bytes:
    doc = _base(2.2, 11)
    name = cv.get("name", "").replace("**", "")
    run = doc.add_paragraph().add_run(name)
    run.bold = True
    run.font.size = Pt(14)
    contact = cv.get("contact") or []
    if contact and isinstance(contact[0], dict):
        contact = [contact]
    items = [it.get("text", "") for line in contact for it in line if it.get("text")]
    if items:
        par = doc.add_paragraph()
        r = par.add_run("  ·  ".join(items))
        r.font.size = Pt(9.5)
        r.font.color.rgb = LINK
    def gap(points: float) -> None:
        doc.add_paragraph().paragraph_format.space_after = Pt(points)

    gap(14)
    par = doc.add_paragraph(date_line(lang, city, dt.date.today()))
    par.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    par.paragraph_format.space_after = Pt(10)
    for line in letter.get("recipient") or []:
        doc.add_paragraph(str(line))
    gap(8)
    par = doc.add_paragraph()
    par.add_run(subject_line(lang, letter.get("subject", ""))).bold = True
    par.paragraph_format.space_after = Pt(12)
    par = doc.add_paragraph(letter.get("greeting", ""))
    par.paragraph_format.space_after = Pt(8)
    for text in letter.get("paragraphs") or []:
        par = doc.add_paragraph(text)
        par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        par.paragraph_format.space_after = Pt(8)
        par.paragraph_format.line_spacing = 1.15
    par = doc.add_paragraph(letter.get("closing", ""))
    par.paragraph_format.space_before = Pt(4)
    par.paragraph_format.space_after = Pt(18)
    doc.add_paragraph().add_run(letter.get("signature") or name).bold = True
    if lang == "ar":
        _make_rtl(doc)  # the date line keeps "right" alignment: in a right-to-left paragraph that is its end (left)
    doc.core_properties.author = name
    doc.core_properties.title = f"{name} - {({'fr': 'Lettre de motivation', 'ar': 'رسالة تحفيز'}).get(lang, 'Cover letter')}"
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def bundle(files: dict[str, bytes | str]) -> bytes:
    """A ZIP of the given files (name -> content)."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data.encode("utf-8") if isinstance(data, str) else data)
    return out.getvalue()
