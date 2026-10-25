"""
cv_extract.py - read a CV (PDF, DOCX, TXT / MD) into the CV content JSON of cv_builder.py and a
fact sheet, with rules only: no AI, nothing leaves the computer.

How it reads a CV
  1. Lines with their layout: font size, bold / italic, position, bullets, hyperlinks. A PDF page in
     two columns (a sidebar) is read column by column. Word files: paragraphs, styles, tables.
  2. Section titles: known titles in English and French ("Experience", "Expériences
     professionnelles", "Formation", "Compétences"...) confirmed by their look (bold, capitals,
     bigger font), then any other line with that same look.
  3. The header: name (biggest font at the top), headline, contact (email, phone, city, LinkedIn,
     GitHub, other links, taken from the PDF's hyperlinks when the text is only an icon or a word).
  4. Each section by type: entries (organisation, role, dates, location, bullets) for experience
     and education, projects (name, context, dates, text, tech), skill groups ("Label: a, b, c"),
     languages, lists and paragraphs. Lines wrapped by the PDF are joined back.
  5. The fact sheet merges the French and English versions and lists in "to_confirm" what the
     script could not tell for sure or what the two versions disagree on (never guessed).

The wording of the CV is copied as it is: nothing is rephrased, translated or invented.

Usage:
    python tools/cv_extract.py my_cv.pdf                                   # what was read
    python tools/cv_extract.py my_cv.pdf --lang en --json profile/base_cv_en.json
    python tools/cv_extract.py cv_fr.pdf cv_en.docx --facts facts.json      # both CVs of one person

Exit codes: 0 = OK, 1 = a file could not be read, or no name / no section was found.
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import html
import json
import re
import statistics
import sys
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from offer_metrics import ABROAD_BY_COUNTRY, COUNTRY_KEYS, TN_CITIES  # noqa: E402
from skills_taxonomy import find_skills, normalize  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    fitz = None

LANG_NAME = {"fr": "French", "en": "English", "ar": "Arabic"}
SUPPORTED = (".pdf", ".docx", ".txt", ".md")


class ExtractError(ValueError):
    """The CV could not be read: the message says why and what to do."""


# =================================================================== lines ====
@dataclass
class Line:
    """One visual line of the CV (or one Word paragraph line), with its layout."""
    segs: list[str]                                   # parts split by a wide gap or a tab
    runs: list[list[tuple[str, bool, bool]]] = field(default_factory=list)  # per seg: (text, bold, italic)
    size: float = 0.0                                 # font size in pt (0 = unknown)
    bold: bool = False                                # most of the text is bold
    italic: bool = False
    x0: float = 0.0                                   # where the text starts (after the bullet)
    x1: float = 0.0
    bx: float = 0.0                                   # where the bullet glyph starts
    y: float = 0.0
    dy: float | None = None                           # baseline distance from the line above
    page: int = 0
    col: int = 0
    bullet: bool = False
    hint: str = ""                                    # "title" (name) or "heading" (Word style, Markdown #)
    links: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(s for s in self.segs if s).strip()

    @property
    def lead_bold(self) -> bool:
        """The line starts with a bold run of a few letters ("**Vermeg**, Data intern")."""
        first = next((r for seg in self.runs for r in seg if r[0].strip()), None)
        return bool(first and first[1] and len(re.sub(r"\W", "", first[0])) >= 2)


LIGATURES = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "ft", "ﬆ": "st"}
BULLET_CHARS = "•●▪■□◦○◆◇►▸▹‣⁃∙·✓✔✗➢➤➔→⇒❖★☆♦◉◘⦿⚬※"
BULLET_RX = re.compile(rf"^\s*(?:[{BULLET_CHARS}]"
                       r"|[-–—*+>](?=\s)|o(?=\s+[A-ZÀ-Ý]))\s*")
PAGE_NO_RX = re.compile(r"^(?:page\s*)?\d{1,2}\s*(?:/|of|sur|de)\s*\d{1,2}$|^\d{1,2}$", re.I)


ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def tidy(text: str) -> str:
    text = text.translate(ARABIC_DIGITS)
    for a, b in LIGATURES.items():
        text = text.replace(a, b)
    text = re.sub(r"[­​‌‍⁠﻿]", "", text)
    text = re.sub(r"[    \t]", " ", text)
    text = re.sub(r"[-\U000f0000-\U000fffff]", " ", text)  # icon fonts (private-use glyphs)
    text = text.replace("’", "'") if False else text  # keep the CV's apostrophes as they are
    return re.sub(r"\s+", " ", text).strip()


def _make_line(seg_runs: list[list[tuple[str, bool, bool]]], **kw) -> Line | None:
    """Build a Line from raw runs: strip the bullet, tidy the text, compute the dominant style."""
    seg_runs = [[r for r in seg if r[0]] for seg in seg_runs]
    seg_runs = [seg for seg in seg_runs if "".join(r[0] for r in seg).strip()]
    if not seg_runs:
        return None
    bullet = False
    first = "".join(r[0] for r in seg_runs[0])
    m = BULLET_RX.match(first)
    if m and len(first) > m.end():
        bullet, cut = True, m.end()
        out = []
        for txt, b, i in seg_runs[0]:  # remove the bullet from the first run(s)
            if cut <= 0:
                out.append((txt, b, i))
            elif len(txt) <= cut:
                cut -= len(txt)
            else:
                out.append((txt[cut:], b, i))
                cut = 0
        seg_runs[0] = out
    segs, runs = [], []
    for seg in seg_runs:
        merged: list[tuple[str, bool, bool]] = []
        for txt, b, i in seg:
            if merged and merged[-1][1:] == (b, i):
                merged[-1] = (merged[-1][0] + txt, b, i)
            else:
                merged.append((txt, b, i))
        merged = [(tidy(t), b, i) for t, b, i in merged]
        merged = [r for r in merged if r[0]]
        text = tidy(" ".join(r[0] for r in merged))
        if text:
            segs.append(text)
            runs.append(merged)
    if not segs:
        return None
    letters = [(len(re.sub(r"\W", "", t)), b, i) for seg in runs for t, b, i in seg]
    total = sum(n for n, _, _ in letters) or 1
    bold = sum(n for n, b, _ in letters if b) / total >= 0.6
    italic = sum(n for n, _, i in letters if i) / total >= 0.6
    return Line(segs=segs, runs=runs, bold=kw.pop("bold", None) or bold, italic=italic, bullet=bullet or
                kw.pop("bullet", False), **kw)


# ------------------------------------------------------------------- PDF ----
@dataclass
class _Span:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    base: float
    size: float
    bold: bool
    italic: bool


def _span_style(s: dict) -> tuple[bool, bool]:
    font, flags = s.get("font", ""), s.get("flags", 0)
    bold = bool(flags & 16) or bool(re.search(r"bold|black|heavy|semibold|demibold|cmbx|cmb\d|[-,]bd?$", font, re.I))
    italic = bool(flags & 2) or bool(re.search(r"italic|oblique|cmti|cmsl|[-,]it?$", font, re.I))
    return bold, italic


def _span_text(span: dict) -> str:
    """The text of a PDF span from its characters. An Arabic lam-alef ligature ("لا") comes out of
    PyMuPDF reversed, its alef drawn with no width: put the lam back first."""
    chars = span.get("chars")
    if chars is None:
        return span.get("text", "")
    out = [c["c"] for c in chars]
    for i in range(len(chars) - 1):
        c, nxt = chars[i], chars[i + 1]
        if c["c"] in "اأإآ" and nxt["c"] == "ل" and c["bbox"][2] - c["bbox"][0] < 0.05:
            out[i], out[i + 1] = out[i + 1], out[i]
    return "".join(out)


def _pdf_lines(data: bytes) -> tuple[list[Line], list[str], list[str], int]:
    if fitz is None:
        raise ExtractError("PyMuPDF is missing: run  pip install -r requirements.txt")
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001 - PyMuPDF raises several types
        raise ExtractError(f"not a readable PDF ({exc}).") from exc
    if doc.needs_pass:
        raise ExtractError("the PDF is password-protected.")
    lines: list[Line] = []
    all_links: list[str] = []
    notes: list[str] = []
    for pno, page in enumerate(doc):
        width, height = page.rect.width, page.rect.height
        spans = []
        for b in page.get_text("rawdict")["blocks"]:
            if b.get("type") != 0:
                continue
            for ln in b["lines"]:
                if abs(ln.get("dir", (1, 0))[1]) > 0.1:
                    continue  # vertical text (side banners)
                for s in ln["spans"]:
                    s["text"] = _span_text(s)
                    if not s["text"].strip():
                        continue
                    bold, italic = _span_style(s)
                    x0, y0, x1, y1 = s["bbox"]
                    spans.append(_Span(s["text"], x0, y0, x1, y1, s["origin"][1], s["size"], bold, italic))
        links = [(fitz.Rect(k["from"]), k["uri"]) for k in page.get_links() if k.get("uri")]
        all_links += [u for _, u in links]
        text = "".join(sp.text for sp in spans)
        letters = re.findall(r"[^\W\d_]", text)
        if letters and len(AR_LETTER.findall(text)) / len(letters) > 0.3:  # an Arabic CV
            spans = _mirror(spans, width)
            links = [(fitz.Rect(width - r.x1, r.y0, width - r.x0, r.y1), u) for r, u in links]
        cols = _columns(spans, width)
        if len(cols) > 1:
            notes.append(f"Page {pno + 1} is in two columns: each column was read on its own, check the order.")
        for ci, col in enumerate(cols):
            lines += _visual_lines(col, pno, ci, links, height)
    # text repeated on several pages at the top or bottom (footer with the name, page numbers)
    by_text = Counter(ln.text for ln in lines)
    if len(doc) > 1:
        pages_h = {p: doc[p].rect.height for p in range(len(doc))}
        lines = [ln for ln in lines if not (by_text[ln.text] > 1 and (ln.y < 0.07 * pages_h[ln.page]
                                                                      or ln.y > 0.93 * pages_h[ln.page]))]
    return lines, list(dict.fromkeys(all_links)), notes, len(doc)


def _columns(spans: list[_Span], width: float) -> list[list[_Span]]:
    """Split a page in two when a vertical gutter runs down the page (sidebar layouts)."""
    if len(spans) < 15:
        return [spans]
    chars = [len(s.text.strip()) for s in spans]
    total = sum(chars) or 1
    top, bottom = min(s.y0 for s in spans), max(s.y1 for s in spans)
    head = top + 0.22 * (bottom - top)  # the name / contact block may run across the gutter
    good = []
    for x in range(int(width * 0.2), int(width * 0.8) + 1, 2):
        cross = [i for i, s in enumerate(spans) if s.x0 < x < s.x1]
        if len(cross) > 4 or any(spans[i].y0 > head for i in cross):
            continue
        left = sum(c for s, c in zip(spans, chars) if s.x1 <= x)
        right = sum(c for s, c in zip(spans, chars) if s.x0 >= x)
        if min(left, right) >= 0.18 * total:
            good.append(x)
    if not good:
        return [spans]
    runs, cur = [], [good[0]]
    for x in good[1:]:
        if x - cur[-1] <= 2:
            cur.append(x)
        else:
            runs.append(cur)
            cur = [x]
    runs.append(cur)
    run = max(runs, key=len)
    x = run[len(run) // 2]
    cross = [s for s in spans if s.x0 < x < s.x1]
    left = [s for s in spans if s.x1 <= x]
    right = [s for s in spans if s.x0 >= x]
    if min(len({round(s.base) for s in left}), len({round(s.base) for s in right})) < 6:
        return [spans]  # one side is only a column of dates, not a real column
    lw = x - min(s.x0 for s in left)
    rw = max(s.x1 for s in right) - x
    main, side = (left, right) if lw >= rw else (right, left)
    return [c for c in (cross, main, side) if c]  # main column first: profile, experience... then the sidebar


AR_LETTER = re.compile(r"[؀-ۿ]")
_RANGE_RX = re.compile(r"^\s*(\S+(?:\s\S+)?)\s*([–—-])\s*(\S+(?:\s\S+)?)\s*$")
_LTR_RUN = re.compile(r"%?[A-Za-z0-9À-ÿ](?:[A-Za-z0-9À-ÿ.,:/+#&'’_%@()\-]|\s(?=[A-Za-z0-9À-ÿ(]))*[A-Za-z0-9À-ÿ)%]"
                      r"|[A-Za-z0-9À-ÿ]")


def _visual_to_logical(text: str) -> str:
    """A piece of a right-to-left PDF line as PyMuPDF gives it (its Arabic and Latin runs from left to
    right, each run in reading order) -> as it is written: the runs in reverse order."""
    parts, pos = [], 0
    for m in _LTR_RUN.finditer(text):
        if m.start() > pos:
            parts.append(text[pos:m.start()])
        run = m.group(0)
        if run.startswith("%"):  # "%35" is how "35%" is drawn in a right-to-left line
            run = run[1:] + "%"
        r = _RANGE_RX.match(run)  # "2027 - 2023" drawn reversed -> "2023 - 2027"
        if r:
            a, b = date_key(r.group(1)), date_key(r.group(3))
            if a and b and "now" not in (a[0], b[0]) and a[0] > b[0]:
                run = f"{r.group(3)} {r.group(2)} {r.group(1)}"
        parts.append(run)
        pos = m.end()
    if pos < len(text):
        parts.append(text[pos:])
    fixed = []
    for part in reversed(parts):
        part = part.strip()
        if AR_LETTER.search(part):  # the end punctuation of an Arabic run comes first: ". المخزون" -> "المخزون."
            part = re.sub(r"^([.!?؟،,:;]+)\s*(.+)$", r"\2\1", part)
        if part:
            fixed.append(part)
    out = " ".join(fixed)
    out = re.sub(r"\s+([.,،:;!?؟)])", r"\1", out)
    return re.sub(r"\(\s+", "(", out)


def _mirror(spans: list[_Span], width: float) -> list[_Span]:
    """Right-to-left page: mirror it, so the start of every line is on the left like in a French CV."""
    return [_Span(_visual_to_logical(s.text), width - s.x1, s.y0, width - s.x0, s.y1, s.base, s.size, s.bold, s.italic)
            for s in spans]


def _visual_lines(spans: list[_Span], pno: int, col: int, links: list, height: float) -> list[Line]:
    spans = sorted(spans, key=lambda s: (s.base, s.x0))
    rows: list[list[_Span]] = []
    for s in spans:
        if rows and abs(s.base - rows[-1][0].base) <= 0.3 * max(s.size, rows[-1][0].size):
            rows[-1].append(s)
        else:
            rows.append([s])
    out: list[Line] = []
    prev_base = None
    for row in rows:
        row.sort(key=lambda s: s.x0)
        seg_runs: list[list[tuple[str, bool, bool]]] = [[]]
        last = None
        for s in row:
            if last is not None:
                gap = s.x0 - last.x1
                if gap > max(0.9 * max(s.size, last.size), 6):
                    seg_runs.append([])
                elif gap > 0.15 * s.size and not last.text.endswith(" ") and not s.text.startswith(" "):
                    seg_runs[-1].append((" ", last.bold, last.italic))
            seg_runs[-1].append((s.text, s.bold, s.italic))
            last = s
        words = [s for s in row if re.search(r"\w", s.text)]
        size = max((s.size for s in words), default=row[0].size)
        base = row[0].base
        x0, y0 = row[0].x0, min(s.y0 for s in row)
        x1, y1 = max(s.x1 for s in row), max(s.y1 for s in row)
        line = _make_line(seg_runs, size=round(size, 1), x0=x0, x1=x1, bx=x0, y=base, page=pno, col=col,
                          dy=None if prev_base is None else base - prev_base)
        if line is None:
            continue
        if PAGE_NO_RX.match(line.text) and (base > 0.92 * height or base < 0.06 * height):
            continue
        if line.bullet:  # the text starts after the bullet glyph
            lead = next((s for s in row if re.search(r"\w", s.text)), row[0])
            line.x0 = lead.x0 + (len(lead.text) - len(lead.text.lstrip(BULLET_CHARS + " -–—*+>"))) * 0.45 * lead.size \
                if lead is row[0] else lead.x0
        line.links = [u for r, u in links if r.y0 < y1 and r.y1 > y0 and r.x0 < x1 and r.x1 > x0]
        prev_base = base
        out.append(line)
    return out


# ------------------------------------------------------------------ DOCX ----
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def _w(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def _on(el) -> bool:
    """A Word on/off property (<w:b/>, <w:b w:val="0"/>)."""
    return el is not None and el.get(_w("val"), "true").lower() not in ("0", "false", "off", "none")


def _docx_styles(z: zipfile.ZipFile) -> dict[str, dict]:
    if "word/styles.xml" not in z.namelist():
        return {}
    root = ET.fromstring(z.read("word/styles.xml"))
    raw = {}
    default_sz = None
    dd = root.find(f"{_w('docDefaults')}/{_w('rPrDefault')}/{_w('rPr')}/{_w('sz')}")
    if dd is not None and dd.get(_w("val"), "").isdigit():
        default_sz = int(dd.get(_w("val"))) / 2
    for st in root.findall(_w("style")):
        sid = st.get(_w("styleId"))
        name = st.find(_w("name"))
        rpr = st.find(_w("rPr"))
        ppr = st.find(_w("pPr"))
        based = st.find(_w("basedOn"))
        d = {"name": (name.get(_w("val")) if name is not None else sid or "").lower(),
             "based": based.get(_w("val")) if based is not None else None}
        if rpr is not None:
            if rpr.find(_w("b")) is not None:
                d["b"] = _on(rpr.find(_w("b")))
            if rpr.find(_w("i")) is not None:
                d["i"] = _on(rpr.find(_w("i")))
            if rpr.find(_w("caps")) is not None:
                d["caps"] = _on(rpr.find(_w("caps")))
            sz = rpr.find(_w("sz"))
            if sz is not None and sz.get(_w("val"), "").isdigit():
                d["sz"] = int(sz.get(_w("val"))) / 2
        if ppr is not None and ppr.find(_w("numPr")) is not None:
            d["num"] = True
        raw[sid] = d

    def resolved(sid, depth=0):
        d = dict(raw.get(sid) or {})
        if d.get("based") and depth < 8:
            parent = resolved(d["based"], depth + 1)
            parent.update({k: v for k, v in d.items() if k != "name"})
            parent["name"] = d.get("name", "")
            d = parent
        return d

    out = {sid: resolved(sid) for sid in raw}
    out["__default_sz"] = {"sz": default_sz or 11.0}
    return out


def _docx_lines(data: bytes) -> tuple[list[Line], list[str], list[str], int]:
    try:
        z = zipfile.ZipFile(BytesIO(data))
        root = ET.fromstring(z.read("word/document.xml"))
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as exc:
        raise ExtractError("not a readable Word (DOCX) file.") from exc
    rels = {}
    if "word/_rels/document.xml.rels" in z.namelist():
        for r in ET.fromstring(z.read("word/_rels/document.xml.rels")):
            rels[r.get("Id")] = r.get("Target", "")
    styles = _docx_styles(z)
    default_sz = styles.get("__default_sz", {}).get("sz", 11.0)
    out: list[Line] = []
    all_links: list[str] = []

    def run_props(r, pstyle: dict) -> tuple[bool, bool, float, bool]:
        rpr = r.find(_w("rPr"))
        rs = {}
        if rpr is not None and rpr.find(_w("rStyle")) is not None:
            rs = styles.get(rpr.find(_w("rStyle")).get(_w("val")), {})
        b = pstyle.get("b", False) or rs.get("b", False)
        i = pstyle.get("i", False) or rs.get("i", False)
        caps = pstyle.get("caps", False) or rs.get("caps", False)
        sz = rs.get("sz") or pstyle.get("sz") or default_sz
        if rpr is not None:
            if rpr.find(_w("b")) is not None:
                b = _on(rpr.find(_w("b")))
            if rpr.find(_w("i")) is not None:
                i = _on(rpr.find(_w("i")))
            if rpr.find(_w("caps")) is not None:
                caps = _on(rpr.find(_w("caps")))
            s = rpr.find(_w("sz"))
            if s is not None and s.get(_w("val"), "").isdigit():
                sz = int(s.get(_w("val"))) / 2
        return b, i, sz, caps

    def para_lines(p) -> list[Line]:
        ppr = p.find(_w("pPr"))
        pstyle = {}
        if ppr is not None and ppr.find(_w("pStyle")) is not None:
            pstyle = styles.get(ppr.find(_w("pStyle")).get(_w("val")), {})
        numbered = (ppr is not None and ppr.find(_w("numPr")) is not None) or pstyle.get("num", False)
        name = pstyle.get("name", "")
        hint = "title" if re.search(r"^title$|^titre$", name) else \
            "heading" if re.search(r"heading|titre|title", name) else ""
        lines: list[list[list[tuple[str, bool, bool]]]] = [[[]]]
        sizes: list[float] = []
        links: list[str] = []

        def walk(el, link=None):
            for ch in el:
                tag = ch.tag
                if tag == _w("r"):
                    b, i, sz, caps = run_props(ch, pstyle)
                    for t in ch:
                        if t.tag == _w("t") and t.text:
                            txt = t.text.upper() if caps else t.text
                            lines[-1][-1].append((txt, b, i))
                            sizes.append(sz)
                        elif t.tag in (_w("tab"), _w("ptab")):
                            lines[-1].append([])
                        elif t.tag in (_w("br"), _w("cr")):
                            lines.append([[]])
                        elif t.tag == _w("instrText") and t.text:
                            m = re.search(r'HYPERLINK\s+"([^"]+)"', t.text)
                            if m:
                                links.append(m.group(1))
                    if link:
                        links.append(link)
                elif tag == _w("hyperlink"):
                    target = rels.get(ch.get(f"{{{R_NS}}}id"), "")
                    walk(ch, target or None)
                elif tag in (_w("smartTag"), _w("ins"), _w("customXml"), _w("fldSimple"), _w("sdt"),
                             _w("sdtContent")):
                    walk(ch, link)

        walk(p)
        size = max(sizes) if sizes else default_sz
        out_lines = []
        for seg_runs in lines:
            ln = _make_line(seg_runs, size=size, hint=hint, bullet=numbered, links=list(dict.fromkeys(links)))
            if ln:
                out_lines.append(ln)
        all_links.extend(links)
        return out_lines

    def walk_block(el):
        for ch in el:
            if ch.tag == _w("p"):
                out.extend(para_lines(ch))
                for box in ch.iter(_w("txbxContent")):  # text boxes inside the paragraph
                    walk_block(box)
            elif ch.tag == _w("tbl"):
                for tr in ch.findall(_w("tr")):
                    cells = tr.findall(_w("tc"))
                    simple = all(len([p for p in tc.findall(_w("p")) if "".join(tc.itertext()).strip()]) <= 1
                                 and tc.find(_w("tbl")) is None for tc in cells)
                    if simple and len(cells) > 1:  # one row = one line ("2021 – 2026 | Master, ESPRIT")
                        segs, runs, size, bullet, links = [], [], 0.0, False, []
                        for tc in cells:
                            for p in tc.findall(_w("p")):
                                for ln in para_lines(p):
                                    segs += ln.segs
                                    runs += ln.runs
                                    size = max(size, ln.size)
                                    bullet = bullet or ln.bullet
                                    links += ln.links
                        if segs:
                            line = _make_line(runs, size=size, links=links)
                            if line:
                                line.bullet = line.bullet or bullet
                                out.append(line)
                    else:
                        for tc in cells:
                            walk_block(tc)
            elif ch.tag in (_w("sdt"), _w("sdtContent"), _w("customXml")):
                walk_block(ch)

    body = root.find(_w("body"))
    walk_block(body if body is not None else root)
    return out, list(dict.fromkeys(all_links)), [], 1


# ------------------------------------------------------------------- TXT ----
def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _text_lines(text: str) -> tuple[list[Line], list[str], list[str], int]:
    out: list[Line] = []
    links: list[str] = []
    blank = True
    for raw in text.replace("\r", "").split("\n"):
        if not raw.strip():
            blank = True
            continue
        if re.fullmatch(r"\s*[=\-_*~#]{3,}\s*", raw):  # underline of a title ("Experience\n==========")
            if out:
                out[-1].hint = out[-1].hint or "heading"
            continue
        hint = ""
        t = raw.rstrip()
        indent = len(t) - len(t.lstrip(" "))
        m = re.match(r"^\s*(#{1,6})\s+(.*)", t)
        if m:
            hint = "title" if len(m.group(1)) == 1 and not out else "heading"
            t = m.group(2)
        bold = bool(re.fullmatch(r"\s*(\*\*|__)[^*_]+(\*\*|__):?\s*", t))
        found = re.findall(r"\]\(((?:https?|mailto|tel):[^)\s]+)\)", t)
        links += found
        t = re.sub(r"\[([^\]]+)\]\((?:[^)\s]+)\)", r"\1", t)
        t = re.sub(r"(\*\*|__)(.+?)\1", r"\2", t)
        parts = [p for p in re.split(r"\t+| {3,}", t.strip()) if p.strip()]
        line = _make_line([[(p, bold, False)] for p in parts], hint=hint, x0=float(indent), links=found)
        if line:
            line.dy = 2.0 if blank else 1.0
            out.append(line)
        blank = False
    return out, list(dict.fromkeys(links)), [], 1


def read_lines(filename: str, data: bytes) -> tuple[list[Line], list[str], list[str], int, str]:
    """(lines, hyperlinks, notes, pages, source kind) of an uploaded CV file."""
    ext = Path(filename or "").suffix.lower()
    if ext == ".pdf":
        return (*_pdf_lines(data), "pdf")
    if ext == ".docx":
        return (*_docx_lines(data), "docx")
    if ext in (".txt", ".md"):
        return (*_text_lines(_decode(data)), "txt")
    raise ExtractError("unsupported file type. Use PDF, DOCX or TXT.")


# =================================================================== dates ====
MONTH_WORDS = (r"janv(?:ier)?|f[ée]vr?(?:ier)?|mars|avr(?:il)?|mai|juin|juil(?:let)?|ao[uû]t|sept(?:embre)?|"
               r"oct(?:obre)?|nov(?:embre)?|d[ée]c(?:embre)?|jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|"
               r"june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|october|november|december|"
               r"summer|spring|fall|autumn|winter|[ée]t[ée]|printemps|automne|hiver|"
               # Arabic: Maghreb (جانفي) and Mashriq (يناير) names, with or without hamza
               r"جانفي|فيفري|مارس|[أا]فريل|ماي|جوان|جويلية|[أا]وت|سبتمبر|[أا]كتوبر|نوفمبر|ديسمبر|"
               r"يناير|فبراير|[أإا]بريل|مايو|يونيو|يوليو|[أا]غسطس")
MONTH_NUM = {"jan": 1, "janv": 1, "fev": 2, "feb": 2, "mar": 3, "avr": 4, "apr": 4, "mai": 5, "may": 5,
             "juin": 6, "jun": 6, "juil": 7, "jul": 7, "aou": 8, "aug": 8, "sep": 9, "oct": 10, "nov": 11,
             "dec": 12,
             "جانفي": 1, "يناير": 1, "فيفري": 2, "فبراير": 2, "مارس": 3, "افريل": 4, "ابريل": 4, "مايو": 5,
             "ماي": 5, "جوان": 6, "يونيو": 6, "جويلية": 7, "يوليو": 7, "اوت": 8, "اغسطس": 8, "سبتمبر": 9,
             "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12}
YEAR = r"(?:19|20)\d{2}"
_MONTH_DATE = rf"(?:(?:\d{{1,2}}(?:er|st|nd|rd|th)?\s+)?(?:{MONTH_WORDS})\.?,?\s+(?:\d{{1,2}},?\s+)?{YEAR}(?!\d))"
_NUM_DATE = rf"(?:(?:\d{{1,2}}[/.-])?(?:0?[1-9]|1[0-2])[/.-]{YEAR}(?!\d)|{YEAR}[/.-](?:0?[1-9]|1[0-2])(?![\d/]))"
_DATE = rf"(?:{_MONTH_DATE}|{_NUM_DATE}|{YEAR}(?!\d))"
_PRESENT = (r"(?:present|current(?:ly)?|now|today|ongoing|to date|aujourd['’]hui|pr[ée]sent|actuel(?:lement)?|"
            r"en cours|(?:[àa] )?ce jour|maintenant|"
            r"حاليًا|حاليا|(?:[إا]لى |حتى )?[اآ]لآن|(?:[إا]لى |حتى )?الان|(?:[إا]لى |حتى )?اليوم)")
_SEP = (r"\s*(?:–|—|-|−|‐|‒|~|\bto\b|\bà\b|\ba\b|\bau\b|\buntil\b|\btill\b|jusqu['’]?(?:à|a|au)|->|→|/|"
        r"\b[إا]لى\b|\bحتى\b)\s*")
_PRE = (r"(?:(?P<pre>since|depuis|from|de|du|d['’]|starting|expected|pr[ée]vue?|class of|promotion|"
        r"graduat(?:ion|ing)|obtenu en|obtention|منذ|من|ابتداء(?:ً)? من)\s+)?")
DATE_RX = re.compile(
    rf"(?<![\w/.]){_PRE}(?P<a>{_DATE}|(?:{MONTH_WORDS})\.?(?={_SEP}(?:{MONTH_WORDS})))"
    rf"(?:{_SEP}(?P<b>{_DATE}|{_PRESENT}\b))?"
    rf"(?:\s*\(\s*(?P<dur>\d{{1,2}}\s*(?:months?|mois|weeks?|semaines?|years?|ans?))\s*\))?", re.I)
DURATION_RX = re.compile(r"\(?\b\d{1,2}\s*(?:months?|mois|weeks?|semaines?|أشهر|اشهر|شهرًا|شهرا|شهر|أسابيع)\b\)?", re.I)


def find_dates(text: str) -> re.Match | None:
    """The best date (range) in a header line: a range first, else the first single date."""
    found = list(DATE_RX.finditer(text))
    return next((m for m in found if m.group("b")), found[0] if found else None)


def fmt_dates(m: re.Match) -> str:
    a, b, pre = tidy(m.group("a")), m.group("b"), m.group("pre")
    if b:
        out = f"{a} – {tidy(b)}"
    elif pre and normalize(pre).strip() not in ("from", "de", "du", "d'", "starting"):
        out = f"{tidy(pre)} {a}"
    else:
        out = a
    return out + (f" ({tidy(m.group('dur'))})" if m.group("dur") else "")


def date_key(dates: str) -> list[str]:
    """Comparable form of a date text: ["2025-07", "2025-09"], months only when written."""
    out = []
    n = normalize(dates)
    for m in re.finditer(rf"(?:(?P<mw>{MONTH_WORDS})\.?\s+|(?P<mn>\d{{1,2}})[/.-])?(?P<y>{YEAR})", n):
        month = None
        if m.group("mw"):
            month = next((v for k, v in MONTH_NUM.items() if normalize(m.group("mw")).startswith(k)), None)
        elif m.group("mn") and 1 <= int(m.group("mn")) <= 12:
            month = int(m.group("mn"))
        out.append(f"{m.group('y')}-{month:02d}" if month else m.group("y"))
    if re.search(_PRESENT, n):
        out.append("now")
    return out


# ============================================================ vocabularies ====
PLACES = set(TN_CITIES) | {c for v in ABROAD_BY_COUNTRY.values() for c in v} | set(COUNTRY_KEYS) | {
    "tunisia", "tunisie", "egypt", "egypte", "lebanon", "liban", "senegal", "cote d'ivoire", "ivory coast",
    "cameroon", "cameroun", "mauritania", "mauritanie", "libya", "libye", "jordan", "jordanie", "kuwait",
    "oman", "bahrain", "portugal", "austria", "autriche", "sweden", "suede", "poland", "pologne", "india",
    "inde", "china", "chine", "japan", "japon", "turkey", "turquie", "lac 1", "lac 2", "les berges du lac",
    "la marsa", "carthage", "el ghazala", "charguia", "megrine", "rades", "ezzahra", "hammam lif", "nice",
    "alger", "algiers", "oran", "constantine", "fes", "marrakech", "tanger", "agadir", "le caire", "cairo",
    "beyrouth", "beirut", "quebec", "ottawa", "new york", "san francisco", "boston", "seattle", "chicago",
    "montpellier", "rennes", "lille", "nancy", "metz", "rouen", "caen", "tours", "dijon", "brest",
    "clermont-ferrand", "saint-etienne", "orleans", "angers", "le mans", "reims", "amiens", "versailles",
    "la defense", "saclay", "massy", "nanterre", "boulogne-billancourt", "issy-les-moulineaux", "lisbon",
    "lisbonne", "porto", "vienna", "vienne", "stockholm", "copenhagen", "warsaw", "varsovie", "prague",
    "budapest", "athens", "athenes", "istanbul", "riyad", "jeddah", "abu dhabi", "sharjah", "manama",
}
COUNTRIES = set(COUNTRY_KEYS) | {"tunisia", "tunisie", "egypt", "egypte", "lebanon", "liban", "senegal",
                                 "cote d'ivoire", "ivory coast", "cameroon", "cameroun", "mauritania",
                                 "mauritanie", "libya", "libye", "jordan", "jordanie", "kuwait", "oman",
                                 "bahrain", "portugal", "austria", "autriche", "sweden", "suede", "poland",
                                 "pologne", "india", "inde", "china", "chine", "japan", "japon", "turkey",
                                 "turquie", "luxembourg"}
WORK_MODES = r"remote|full[- ]remote|hybrid|hybride|on[- ]site|onsite|a distance|teletravail|en ligne|online|distanciel|presentiel"

ROLE_RX = re.compile(
    r"\b(intern|interns|internship|stagiaire|stage|trainee|apprenti|apprentie|alternante?|apprentice|engineer|"
    r"ingenieure?|developer|developpeuse|developpeur|dev|programmer|analyst|analyste|scientist|consultante?|"
    r"manager|assistante?|associate|specialist|specialiste|technician|technicienne?|designer|architect|architecte|"
    r"administrator|administrateur|administratrice|coordinator|coordinateur|coordinatrice|officer|lead|head|"
    r"director|directeur|directrice|chef|cheffe|responsable|charge|chargee|member|membre|president|presidente|"
    r"vice|treasurer|tresorier|tresoriere|secretary|secretaire|volunteer|benevole|tutor|tuteur|tutrice|teacher|"
    r"enseignante?|professeure?|instructor|formateur|formatrice|researcher|chercheur|chercheuse|freelance|"
    r"freelancer|founder|fondateur|fondatrice|co-?founder|co-?fondateur|co-?fondatrice|ceo|cto|coo|cfo|owner|agent|"
    r"operator|operateur|operatrice|commercial|commerciale|sales|vendeur|vendeuse|support|auditor|auditeur|"
    r"auditrice|accountant|comptable|ambassador|ambassadeur|ambassadrice|mentor|captain|organizer|organisateur|"
    r"organisatrice|representative|delegate|delegue|deleguee|summer job|job etudiant|pfe|pfa|end[- ]of[- ]stud(?:y|ies)|"
    r"fin d'etudes|graduation project|projet de fin|data|software|full[- ]?stack|back[- ]?end|front[- ]?end|devops|"
    r"mlops|qa|tester|testeur|product owner|scrum master)\b")
ORG_RX = re.compile(
    r"\b(inc|ltd|llc|gmbh|sa|sas|sarl|spa|plc|corp|corporation|company|compagnie|group|groupe|holding|bank|banque|"
    r"consulting|technologies|technology|labs?|laboratoire|laboratory|solutions|systems|systemes|services|"
    r"telecom|telecoms|agency|agence|studio|association|club|ministry|ministere|hospital|hopital|university|"
    r"universite|school|ecole|institute|institut|faculty|faculte|college|centre|center|foundation|fondation|"
    r"startup|ngo|ong|organisation|organization|department|departement|lycee|academy|academie|polytechnique|"
    r"enactus|ieee|aiesec|jci|rotaract|red crescent|croissant rouge|scouts?|google|microsoft|amazon|meta|ibm|"
    r"oracle|sap|orange|ooredoo|vermeg|sofrecom|capgemini|accenture|deloitte|kpmg|ey|pwc|sopra|atos|talan|"
    r"actia|focus|telnet|instadeep|expensya)\b")
SCHOOL_RX = re.compile(
    r"\b(university|universite|univ|school|ecole|institute|institut|faculty|faculte|college|lycee|academy|"
    r"academie|polytechnique|polytech|iset|ihec|isg|fst|ensi|insat|esprit|enit|sup'?com|enis|isi|isims|essec|hec|"
    r"insa|centrale|mines|telecom|campus|iut|cnam|esb|tbs|msb|smu|medtech|ihet|iscae|issat|isamm|ensit|"
    r"enicarthage|fsegt|fseg|fsb|fss|fsm|esc|high school|cegep|graduate school|business school|conservatoire|"
    r"isae|epita|epitech|efrei|esiea|isep|ece|essca|neoma|kedge|skema|edhec|emlyon|audencia|iae|sorbonne|"
    r"saclay|ensae|ensimag|enseeiht|imt|utc|utt|eseo|esiee|ipsa|estaca|isitcom|isigk|enib|enicar|isetcom|"
    r"pilote|prep|preparatory|preparatoire|ipeit|ipest|ipein|ipeis|ipeim|ipeiel|ipein)\b")
DEGREE_RX = re.compile(
    r"\b(master|masters|mastere|msc|m\.sc|mba|bachelor|bachelors|licence|license|bsc|b\.sc|ba|bs|ms|meng|beng|"
    r"diplome|diploma|degree|engineering|ingenieur|ingenieurs|ingenierie|cycle|baccalaureat|baccalaureate|bac|"
    r"prepa|preparatory|preparatoire|preparatoires|bts|dut|but|deug|phd|ph\.d|doctorat|doctorate|doctoral|"
    r"certificate|certificat|student|etudiant|etudiante|eleve|exchange|erasmus|semester|semestre|major|minor|"
    r"specialite|specialisation|specialization|option|filiere|track|program|programme|cursus|associate degree|"
    r"a-levels|gcse|lmd|l1|l2|l3|m1|m2|first year|final year|derniere annee|mention|honou?rs|summa|magna|"
    r"sciences?|mathematiques|mathematics|informatique|computer science|economics|economie|gestion|management|"
    r"finance|marketing|physics|physique|biology|biologie|chemistry|chimie|business|engineering)\b")
CONTEXT_RX = re.compile(
    r"\b(academic|academique|personal|personnel|personnelle|team|equipe|group|groupe|binome|pfa|pfe|hackathon|"
    r"school project|course project|projet (?:academique|universitaire|personnel|de fin)|university project|"
    r"open[- ]source|freelance|internship project|projet de stage|side project|competition|concours|solo|"
    r"individual|individuel)\b")
VERB_START_RX = re.compile(
    r"^(?:\w+ed|\w+ing|built|led|ran|made|won|wrote|taught|drove|grew|set up|conçu|concu|developpe|realise|mis en|"
    r"mise en|participe|participation|gestion|creation|conception|developpement|realisation|analyse|elabore|"
    r"elaboration|redaction|redige|assure|encadre|implemente|automatise|optimise|ameliore|construit|cree|"
    r"organise|anime|entraine|deploye|integre|teste|etude|suivi|support|maintenance|mise|amelioration|"
    r"traitement|collecte|preparation|formation de|accompagnement)\b", re.I)
TECH_LABEL_RX = re.compile(
    r"^(?:tech(?:nologies|nos?|nologie)?|stack|tech stack|tools?|outils|environnement(?: technique)?|"
    r"environment|built with|langages?|languages?|frameworks?|technical environment|environnement de travail|"
    r"technologies utilisees|technologies used|skills used|competences)\s*:\s*(?P<v>.+)$", re.I)
LABEL_LINE_RX = re.compile(r"^(?P<label>[^:]{1,40}?)\s*:\s*(?P<value>\S.*)$")

LANGUAGES = {  # key: names in English and French (accents removed, as normalize() writes them)
    "english": ["english", "anglais"], "french": ["french", "francais"], "arabic": ["arabic", "arabe"],
    "german": ["german", "allemand", "deutsch"], "spanish": ["spanish", "espagnol"],
    "italian": ["italian", "italien"], "portuguese": ["portuguese", "portugais"],
    "chinese": ["chinese", "chinois", "mandarin"], "japanese": ["japanese", "japonais"],
    "russian": ["russian", "russe"], "turkish": ["turkish", "turc"], "dutch": ["dutch", "neerlandais"],
    "korean": ["korean", "coreen"], "hindi": ["hindi"], "polish": ["polish", "polonais"],
    "swedish": ["swedish", "suedois"], "greek": ["greek", "grec"], "hebrew": ["hebrew", "hebreu"],
    "persian": ["persian", "persan", "farsi"], "romanian": ["romanian", "roumain"],
    "amazigh": ["amazigh", "berbere", "tamazight", "berber"], "urdu": ["urdu", "ourdou"],
    "vietnamese": ["vietnamese", "vietnamien"], "swahili": ["swahili"], "bengali": ["bengali"],
}
LANG_WORD_RX = re.compile(r"\b(" + "|".join(sorted({a for v in LANGUAGES.values() for a in v}, key=len,
                                                   reverse=True)) + r")\b")


def _extend(rx: re.Pattern, words: list[str]) -> re.Pattern:
    """Add Arabic words (natural spelling, normalized here) to a \\b(a|b|c)\\b vocabulary regex."""
    inner = rx.pattern[len(r"\b("):-len(r")\b")]
    alts = "|".join(sorted({re.escape(normalize(w)) for w in words}, key=len, reverse=True))
    return re.compile(r"\b(" + inner + "|" + alts + r")\b", rx.flags)


ROLE_RX = _extend(ROLE_RX, ["متربص", "متربصة", "مهندس", "مهندسة", "مطور", "مطورة", "محلل", "محللة", "مدير", "مديرة",
                            "مسؤول", "مسؤولة", "مستشار", "مستشارة", "باحث", "باحثة", "أستاذ", "أستاذة", "تقني", "تقنية",
                            "مصمم", "مصممة", "عضو", "رئيس", "رئيسة", "متطوع", "متطوعة", "مؤسس", "منسق", "منسقة",
                            "مكون", "مكونة", "مساعد", "مساعدة", "تربص", "تربص ختم الدروس", "مشروع ختم الدروس"])
ORG_RX = _extend(ORG_RX, ["شركة", "الشركة", "مؤسسة", "مجمع", "بنك", "وكالة", "مركز", "وزارة", "جمعية", "نادي",
                          "مخبر", "مستشفى", "ديوان", "جامعة", "المدرسة", "المعهد", "كلية"])
SCHOOL_RX = _extend(SCHOOL_RX, ["جامعة", "الجامعة", "المدرسة", "مدرسة", "المعهد", "معهد", "كلية", "الكلية",
                                "أكاديمية", "الأكاديمية", "معاهد"])
DEGREE_RX = _extend(DEGREE_RX, ["شهادة", "الإجازة", "إجازة", "ماجستير", "الماجستير", "ماستر", "الماستر", "الهندسة",
                                "هندسة", "دكتوراه", "الدكتوراه", "باكالوريا", "الباكالوريا", "البكالوريا", "بكالوريوس",
                                "طالب", "طالبة", "السنة", "تخصص", "علوم", "الإعلامية", "إعلامية", "الرياضيات",
                                "التحضيري", "تحضيري", "مرحلة"])
CONTEXT_RX = _extend(CONTEXT_RX, ["مشروع جامعي", "مشروع شخصي", "مشروع ختم الدروس", "فريق", "هاكاثون", "مسابقة",
                                  "مشروع أكاديمي"])
VERB_START_RX = re.compile(VERB_START_RX.pattern[:-len(r")\b")] + "|" + "|".join(sorted({re.escape(normalize(w)) for w in [
    "تطوير", "تصميم", "إنجاز", "بناء", "إعداد", "تحليل", "إدارة", "تنظيم", "تدريب", "تحسين", "أتمتة", "نشر",
    "كتابة", "المشاركة", "مشاركة", "دراسة", "تنفيذ", "إنشاء", "طورت", "صممت", "أنجزت", "بنيت", "أعددت", "حللت",
    "نظمت", "حسنت", "نشرت", "كتبت", "شاركت", "ساهمت", "قمت", "أنشأت", "نفذت", "درست", "عملت"]}, key=len, reverse=True))
    + r")\b", VERB_START_RX.flags)
assert TECH_LABEL_RX.pattern.startswith("^(?:")
TECH_LABEL_RX = re.compile("^(?:التقنيات المستعملة|التقنيات|التكنولوجيات|الأدوات|الادوات|بيئة العمل|"
                           + TECH_LABEL_RX.pattern[len("^(?:"):], TECH_LABEL_RX.flags)
for _k, _names in {"english": ["الإنجليزية", "الانجليزية", "إنجليزية", "انجليزية", "الانكليزية"],
                   "french": ["الفرنسية", "فرنسية"], "arabic": ["العربية", "عربية"],
                   "german": ["الألمانية", "الالمانية"], "spanish": ["الإسبانية", "الاسبانية"],
                   "italian": ["الإيطالية", "الايطالية"], "turkish": ["التركية"], "chinese": ["الصينية"]}.items():
    LANGUAGES[_k] = list(dict.fromkeys(LANGUAGES[_k] + [normalize(n) for n in _names]))
LANG_WORD_RX = re.compile(r"\b(" + "|".join(sorted({a for v in LANGUAGES.values() for a in v}, key=len,
                                                   reverse=True)) + r")\b")

# Section titles, checked in this order on the normalized title (lowercase, no accents).
TITLE_KINDS: list[tuple[str, str]] = [
    ("contact", r"^(contacts?|coordonnees|informations? personnelles|personal (info|information|details|data)|"
                r"details|me contacter|contact me|get in touch|infos?|etat civil)$"),
    ("languages", r"^(langues?( etrangeres| parlees| vivantes)?|(spoken |foreign )?languages?( spoken| skills)?|"
                  r"competences linguistiques|linguistic skills|language proficiency|niveau de langues?)$"),
    ("volunteering", r"volunt|benevol|associati|engagements?|extra[- ]?(curricular|scolaires?|professionnel|"
                     r"universitaires?)|parascolaires?|leadership|^clubs?\b|community|vie etudiante|student life"),
    ("certifications", r"certif|licen[cs]es|^courses|online courses|cours en ligne|moocs?|^trainings?|attestations?|"
                       r"formations? (complementaires?|en ligne|certifiantes?|continues?)"),
    ("skills", r"skill|competence|savoir|outils|^tools|technolog|tech stack|^stack|logiciel|software|informatique|"
               r"expertise|aptitude|qualites|connaissances|programm|^langages|proficienc|abilities|capacites|"
               r"hard skills|soft skills|atouts"),
    ("experience", r"experience|employment|work history|career|parcours pro|^stages?$|^stages? |internship|"
                   r"^emplois?$|^jobs?$|^missions?$|professional background|postes? occupes"),
    ("projects", r"projects?|projets?|realisations|portfolio|^works$"),
    ("education", r"education|formation|academic|parcours (academique|universitaire|scolaire)|cursus|etudes|"
                  r"diplomes?|qualification|scolarite|schooling|studies|degrees?"),
    ("awards", r"awards?|honou?rs?|^prix|distinctions?|achievements?|accomplishments?|recompenses?|concours|"
               r"competitions?|hackathons?"),
    ("publications", r"publications?|papers|^articles|conferences?|^research$"),
    ("interests", r"interest|interet|hobbies|hobby|loisirs|passions?|activites|leisure|divers|miscellaneous|"
                  r"^autres?|^other|additional|complementaires?|supplementaires?"),
    ("references", r"references?|referees"),
    ("summary", r"profil|profile|summary|objecti|about|a propos|presentation|^resume$|qui suis|introduction|"
                r"en bref|synthese"),
]
# Arabic titles (as normalize() writes them: no hamza, no short vowels), added to each kind
AR_TITLES = {
    "contact": r"معلومات الاتصال|معلومات شخصية|المعلومات الشخصية|بيانات شخصية|^الاتصال$|^للتواصل$",
    "languages": r"^اللغات$|^لغات$|^المهارات اللغوية$|^الكفاءات اللغوية$",
    "volunteering": r"تطوع|العمل الجمعياتي|الحياة الجمعياتية|النوادي|الانشطة الجمعياتية",
    "certifications": r"^الشهادات$|^شهادات$|الشهادات المهنية|الدورات|التكوينات|^شهائد$",
    "skills": r"المهارات|مهارات|الكفاءات|كفاءات|المعارف|الادوات|التقنيات",
    "experience": r"الخبرة|الخبرات|التجارب|التجربة المهنية|المسار المهني|التربصات|^تربصات$",
    "projects": r"المشاريع|مشاريع|الانجازات",
    "education": r"التعليم|^التكوين$|التكوين الجامعي|التكوين الاكاديمي|المسار الدراسي|المسار الاكاديمي|^الدراسة$|"
                 r"المؤهلات|الشهادات العلمية|الشهائد العلمية|الدراسات",
    "awards": r"الجوائز|جوائز|التتويجات|المسابقات",
    "publications": r"المنشورات|منشورات|المقالات",
    "interests": r"الاهتمامات|اهتمامات|الهوايات|هوايات|^الانشطة$|متفرقات",
    "references": r"^المراجع$|المرجعيات",
    "summary": r"الملف الشخصي|^نبذة|الملخص|^ملخص|^الهدف|^تقديم$|^من انا",
}
TITLE_KINDS = [(k, rx + "|" + AR_TITLES[k]) if k in AR_TITLES else (k, rx) for k, rx in TITLE_KINDS]
SECTION_TYPE = {"summary": "summary", "experience": "experience", "education": "education",
                "projects": "projects", "skills": "skills", "languages": "skills", "certifications": "list",
                "awards": "list", "publications": "list", "references": "text", "interests": "text",
                "volunteering": "auto", "other": "auto"}
STANDARD = {
    "en": {"summary": "Profile", "experience": "Experience", "education": "Education", "projects": "Projects",
           "skills": "Skills", "languages": "Languages", "certifications": "Certifications", "awards": "Awards",
           "publications": "Publications", "interests": "Interests", "volunteering": "Volunteering",
           "references": "References", "other": "Other"},
    "fr": {"summary": "Profil", "experience": "Expérience", "education": "Formation", "projects": "Projets",
           "skills": "Compétences", "languages": "Langues", "certifications": "Certifications", "awards": "Prix",
           "publications": "Publications", "interests": "Centres d'intérêt", "volunteering": "Vie associative",
           "references": "Références", "other": "Autres"},
    "ar": {"summary": "الملف الشخصي", "experience": "الخبرة المهنية", "education": "التعليم", "projects": "المشاريع",
           "skills": "المهارات", "languages": "اللغات", "certifications": "الشهادات", "awards": "الجوائز",
           "publications": "المنشورات", "interests": "الاهتمامات", "volunteering": "العمل التطوعي",
           "references": "المراجع", "other": "أخرى"},
}


def title_kind(text: str) -> str | None:
    """Section kind of a title line ("Expériences professionnelles" -> "experience"), or None."""
    t = text.strip()
    if re.fullmatch(r"(?:\S ){2,}\S(?:\s+(?:\S ){1,}\S)*", t):  # letter-spaced "E X P E R I E N C E"
        t = re.sub(r"(?<=\S) (?=\S)", "", t)
    n = normalize(t).replace("’", "'")
    n = re.sub(r"^[\W\d_]+|[\W_]+$", "", n).strip()
    if not n or len(n) > 50:
        return None
    first = re.split(r"\s+(?:and|&|et|/|\+)\s+|\s*[,/&|]\s*", n)[0].strip()
    for cand in (n, first):
        for kind, rx in TITLE_KINDS:
            if re.search(rx, cand):
                if kind == "languages" and first != n and cand == n:
                    continue
                return kind
    return None


# ================================================================ helpers ====
def words(text: str) -> int:
    return len(text.split())


def _strip_seps(text: str) -> str:
    text = re.sub(r"\(\s*\)", "", text)
    return re.sub(r"^[\s|,;:،؛–—\-•·/)]+|[\s|,;:،؛–—\-•·/(]+$", "", text).strip()


PLACES |= {normalize(x) for x in (
    "تونس", "صفاقس", "سوسة", "أريانة", "بن عروس", "نابل", "بنزرت", "المنستير", "قابس", "القيروان", "منوبة", "المرسى",
    "المهدية", "قفصة", "مدنين", "باجة", "جندوبة", "القصرين", "سيدي بوزيد", "توزر", "الكاف", "تطاوين", "زغوان", "سليانة",
    "قبلي", "الحمامات", "جربة", "قرطاج", "حلق الوادي", "البحيرة", "رادس", "الغزالة", "فرنسا", "ألمانيا", "كندا",
    "المغرب", "الجزائر", "مصر", "السعودية", "الإمارات", "قطر", "الكويت", "ليبيا", "بلجيكا", "سويسرا", "إيطاليا",
    "إسبانيا", "باريس", "ليون", "مرسيليا", "تولوز", "غرونوبل", "نيس", "ليل", "بوردو", "نانت", "ستراسبورغ", "برلين",
    "ميونيخ", "لندن", "دبي", "أبوظبي", "الدوحة", "الرياض", "جدة", "مونتريال", "بروكسل", "جنيف", "الجزائر العاصمة",
    "الدار البيضاء", "الرباط", "القاهرة", "بيروت", "عن بعد", "هجين", "حضوري")}

def is_location(piece: str) -> bool:
    n = normalize(piece).strip(" ,.()")
    n = re.sub(r"\b\d{4,5}\b", "", n).strip()  # postal codes
    if not n or words(n) > 6 or not re.search(r"[^\W\d_]", n):
        return False
    if re.fullmatch(rf"(?:{WORK_MODES})(?:\s*[,/]\s*(?:{WORK_MODES}|[a-z' -]+))?", n):
        return True
    if ROLE_RX.search(n) or (ORG_RX.search(n) and not re.fullmatch(r"(?:lac \d|[a-z' -]+)", n)) or SCHOOL_RX.search(n):
        return False
    parts = [p.strip() for p in re.split(r"\s*[,،/(]\s*|\)\s*|\s+-\s+", n) if p.strip()]
    if not parts:
        return False
    if all(p in PLACES for p in parts):
        return True
    return len(parts) >= 2 and parts[-1] in PLACES and words(n) <= 5


def _role_score(text: str, kind: str) -> int:
    n = normalize(text)
    rx = DEGREE_RX if kind == "education" else ROLE_RX
    return len(rx.findall(n))


def _org_score(text: str, kind: str) -> int:
    n = normalize(text)
    rx = SCHOOL_RX if kind == "education" else ORG_RX
    score = len(rx.findall(n))
    toks = text.split()
    if len(toks) <= 2 and any(re.fullmatch(r"[A-Z][A-Z0-9&'.-]{1,9}", t) for t in toks):
        score += 1  # an acronym: IBM, ESPRIT, INSAT
    return score


def _looks_tech(piece: str) -> bool:
    toks = [t.strip() for t in re.split(r"\s*[,/|•·]\s*", piece) if t.strip()]
    return len(toks) >= 2 and all(words(t) <= 3 for t in toks) and len(find_skills(piece)) >= 1


def _items_text(text: str) -> str:
    text = re.sub(r"\s*[•|·▪]\s*", ", ", text)
    text = re.sub(r"(,\s*){2,}", ", ", text)
    return _strip_seps(text)


# ================================================================ parsing ====
@dataclass
class _Layout:
    """Page geometry measured on the whole document (column edges, usual line spacing)."""
    right: dict[tuple[int, int], float]
    left: dict[tuple[int, int], float]
    leading: float


def _layout(lines: list[Line]) -> _Layout:
    right: dict[tuple[int, int], float] = {}
    left: dict[tuple[int, int], float] = {}
    for ln in lines:
        k = (ln.page, ln.col)
        right[k] = max(right.get(k, 0.0), ln.x1)
        left[k] = min(left.get(k, 1e9), ln.bx)
    gaps = [ln.dy / ln.size for ln in lines if ln.dy and ln.size and 0.8 < ln.dy / ln.size < 2.2]
    return _Layout(right, left, statistics.median(gaps) if gaps else 1.2)


def _merge_wrapped(lines: list[Line], src: str, lay: _Layout) -> list[Line]:
    """Join the lines a PDF wrapped back into one logical line (a long bullet, a paragraph)."""
    if not lines:
        return []
    right, left, leading = lay.right, lay.left, lay.leading
    out: list[Line] = []
    for ln in lines:
        if out and _continues(out[-1], ln, src, right, left, leading):
            prev = out[-1]
            t = ln.text
            join = "" if prev.text.endswith("-") and t[:1].islower() else " "
            prev.segs[-1] = prev.segs[-1] + join + t
            if prev.runs:
                prev.runs[-1] = prev.runs[-1] + [(join, False, False)] + [r for seg in ln.runs for r in seg]
            prev.x1, prev.y, prev.page, prev.col = ln.x1, ln.y, ln.page, ln.col
            prev.links += ln.links
        else:
            out.append(copy.deepcopy(ln))
    return out


def _continues(prev: Line, ln: Line, src: str, right: dict, left: dict, leading: float) -> bool:
    if ln.bullet or ln.hint or len(ln.segs) != 1 or prev.hint:
        return False
    t = ln.text
    if not t or (not prev.bullet and len(prev.segs) > 1):
        return False
    first = t[0]
    if src == "docx":
        return False
    if src == "txt":
        if prev.bullet:
            return ln.dy == 1.0 and (ln.x0 > 0 or first.islower())
        return ln.dy == 1.0 and first.islower() and not prev.text.endswith(":")
    if ln.page != prev.page or ln.col != prev.col:
        return False
    size = ln.size or prev.size or 10.0
    if ln.dy is None or ln.dy > leading * size * 1.3 + 0.5:
        return False
    if (ln.bold and not prev.bold) or (ln.italic and not prev.italic and words(t) < 12):
        return False
    if find_dates(t) and words(t) <= 8 and not first.islower():
        return False
    if prev.text.endswith(":"):
        return False
    label = LABEL_LINE_RX.match(t)  # "Data & BI: Power BI, Excel" starts a new skills line, even after a full one
    if not prev.bullet and label and words(label.group("label")) <= 4 and first.isupper():
        return False
    k = (ln.page, ln.col)
    width = right[k] - left[k]
    full = prev.x1 >= right[k] - max(0.12 * width, 2.5 * size)
    if prev.bullet:
        return ln.x0 >= prev.bx - 2 and (full or first.islower())
    return ln.x0 >= prev.x0 - 3 and (full or first.islower())


def _body_size(lines: list[Line]) -> float:
    sizes = Counter()
    for ln in lines:
        if ln.size:
            sizes[round(ln.size * 2) / 2] += len(ln.text)
    return sizes.most_common(1)[0][0] if sizes else 0.0


def _caps(text: str) -> bool:
    letters = re.sub(r"[^A-Za-zÀ-ÿ]", "", text)
    return len(letters) >= 3 and letters.isupper()


def _heading_shape(ln: Line) -> bool:
    t = ln.text
    if ln.bullet or not t or len(t) > 60 or len(ln.segs) > 1:
        return False
    spaced = bool(re.fullmatch(r"(?:\S ){2,}\S.*", t))
    if words(t) > 6 and not spaced:
        return False
    if "@" in t or "http" in t or re.search(r"\d{3,}", t) or t.endswith((".", ",", ";")):
        return False
    if ":" in t and t.split(":", 1)[1].strip():
        return False
    return True


def _signature(ln: Line, body: float) -> tuple:
    return (round(ln.size * 2) / 2 if ln.size else 0.0, ln.bold, _caps(ln.text), ln.hint == "heading")


def find_headings(lines: list[Line], src: str) -> dict[int, tuple[str, str]]:
    """{line index: (kind, title as written)} for the section titles."""
    body = _body_size(lines)
    cands: dict[int, str] = {}
    for i, ln in enumerate(lines):
        if not _heading_shape(ln):
            continue
        kind = title_kind(ln.text)
        if not kind:
            continue
        emphasis = (ln.hint == "heading" or _caps(ln.text) or ln.bold or ln.text.endswith(":")
                    or (body and ln.size >= body + 0.5) or (src == "txt" and (ln.dy or 2) >= 2))
        if emphasis:
            cands[i] = kind
    if not cands:
        return {}
    sigs = Counter(_signature(lines[i], body) for i in cands)
    top, n = sigs.most_common(1)[0]
    if n >= 2 and n >= 0.5 * len(cands):
        cands = {i: k for i, k in cands.items() if _signature(lines[i], body) == top or lines[i].hint == "heading"}
        distinct = (top[0] and body and top[0] >= body + 1) or top[3]
        if distinct:  # other lines with exactly that title look are titles too ("Leadership", "Divers")
            for i, ln in enumerate(lines):
                if i not in cands and _heading_shape(ln) and _signature(ln, body) == top and words(ln.text) <= 4 \
                        and not find_dates(ln.text):
                    cands[i] = "other"
    return {i: (k, _title_text(lines[i].text)) for i, k in sorted(cands.items())}


def _title_text(text: str) -> str:
    t = text.strip().rstrip(":").strip()
    if re.fullmatch(r"(?:\S ){2,}\S(?:\s+(?:\S ){1,}\S)*", t):
        t = " ".join(re.sub(r" ", "", w) for w in re.split(r"\s{2,}", text.strip()))
    t = re.sub(r"^[\W\d_]+(?=\w)", "", t).strip()
    if _caps(t):  # "EXPÉRIENCE PROFESSIONNELLE" -> "Expérience professionnelle"
        t = t[:1] + t[1:].lower()
    return t


def _name_shape(text: str) -> bool:
    t = text.strip()
    if not t or len(t) > 45 or re.search(r"[\d@/:|]", t) or title_kind(t):
        return False
    toks = t.split()
    if not 2 <= len(toks) <= 5:
        return False
    particles = {"de", "da", "di", "du", "van", "von", "ben", "bin", "bent", "el", "al", "la", "le", "der",
                 "del", "della", "des", "ibn", "y", "d'", "e"}
    if all(re.fullmatch(r"[\u0621-\u064A\u0671-\u06D3\u064B-\u0652]+", tok) for tok in toks):
        return True  # an Arabic name: "سارة بن علي"
    for tok in toks:
        if not re.fullmatch(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'’.-]*", tok):
            return False
        if not (tok[0].isupper() or tok.lower() in particles or tok.lower().startswith(("d'", "d’", "el-", "al-"))):
            return False
    return True


def _split_header_text(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\s*[|•·◦⋄♦▪◆●]\s*|\s+[–—]\s+|\s+-\s+", text) if p.strip()]


EMAIL_RX = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
URL_RX = re.compile(r"(?:https?://|www\.)[^\s,;|]+|\b(?:[a-z0-9-]+\.)+(?:com|io|dev|me|net|org|fr|tn|ai|app|co|"
                    r"uk|de|ca|eu|info|site|tech|xyz|page|github\.io)(?:/[^\s,;|]*)?", re.I)
PHONE_RX = re.compile(r"(?:\+|00)\s?\d[\d\s().-]{6,}\d|\(?\d{2,4}\)?[\s.-]?\d{2,3}(?:[\s.-]?\d{2,3}){2,4}")
CONTACT_LABEL_RX = re.compile(
    r"^(?P<l>e-?mail|courriel|mail|t[ée]l(?:[ée]phone)?\.?|phone|mobile|portable|gsm|cell(?:ulaire)?|adresse|"
    r"address|linkedin|github|gitlab|site(?: web)?|website|portfolio|web|localisation|location|lieu|ville|city|"
    r"domicile)\s*:\s*", re.I)
PERSONAL_RX = re.compile(r"\b(\d{2} ans|\d{2} years old|n[ée]e? le|born|date de naissance|birth|nationalit|"
                         r"permis|driving|driver'?s licen|mari[ée]e?|single|c[ée]libataire|married|"
                         r"situation familiale|sexe|gender)\b", re.I)
LOOKING_RX = re.compile(r"looking for|seeking|searching for|in search of|available (?:for|from)|open to|"
                        r"[àa] la recherche|recherche (?:un|une|d['’])|je recherche|souhaite|en qu[êe]te|"
                        r"disponible|actively looking|interested in", re.I)


def _phone(text: str) -> str | None:
    for m in PHONE_RX.finditer(text):
        p = m.group(0).strip()
        digits = re.sub(r"\D", "", p)
        if 8 <= len(digits) <= 15 and not re.fullmatch(rf"{YEAR}\s*[-–/]\s*{YEAR}", p):
            return p
    return None


def _display(url: str) -> str:
    return re.sub(r"^(https?://)?(www\.)?", "", url).rstrip("/")


@dataclass
class _Contact:
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin: str = ""
    github: str = ""
    portfolio: str = ""
    other: list[str] = field(default_factory=list)
    urls: dict[str, str] = field(default_factory=dict)  # display text -> url

    def add_url(self, text: str, url: str = "") -> None:
        url = url or (text if text.startswith("http") else f"https://{text}")
        disp = _display(text if "." in text else url)
        low = url.lower()
        if "linkedin.com" in low:
            if not self.linkedin:
                self.linkedin = disp
        elif "github.com" in low and re.fullmatch(r"github\.com/[\w.-]+", _display(url)):
            if not self.github:
                self.github = disp
        elif re.search(r"github\.com/|gitlab\.com/|kaggle\.com|huggingface\.co|medium\.com|behance|dribbble|"
                       r"scholar\.google|\.github\.io|portfolio|notion\.site|vercel\.app|netlify\.app", low) \
                or not self.portfolio:
            if not self.portfolio:
                self.portfolio = disp
            elif disp not in self.other and disp != self.portfolio:
                self.other.append(disp)
        else:
            if disp not in self.other and disp != self.portfolio:
                self.other.append(disp)
        self.urls.setdefault(disp, url)


def _contact_from_line(ln: Line, c: _Contact, doc_links: list[str]) -> list[str]:
    """Take the contact items out of a line; return what is left (headline, city, other text)."""
    rest = []
    for seg in ln.segs:
        for tok in _split_header_text(seg):
            m = CONTACT_LABEL_RX.match(tok)
            label = normalize(m.group("l")) if m else ""
            tok = tok[m.end():].strip() if m else tok
            if not tok:
                continue
            for e in EMAIL_RX.findall(tok):
                c.email = c.email or e
            tok = EMAIL_RX.sub(" ", tok)
            for u in URL_RX.findall(tok):
                if u[:1].isupper() and "/" not in u and not u.lower().startswith("www"):
                    continue  # "ASP.NET", "Node.JS": not links
                link = next((x for x in ln.links + doc_links if _display(u).lower() in x.lower()), "")
                c.add_url(u.rstrip(".,)"), link)
                tok = tok.replace(u, " ")
            ph = _phone(tok)
            if ph:
                c.phone = c.phone or ph
                tok = tok.replace(ph, " ")
            tok = _strip_seps(tidy(tok))
            if not tok:
                continue
            low = normalize(tok)
            if low in ("linkedin", "github", "gitlab", "portfolio", "website", "site web", "kaggle", "email",
                       "e-mail", "mail", "phone", "telephone", "tel"):
                key = {"site web": "website"}.get(low, low)
                link = next((x for x in ln.links if key.split()[0] in x.lower()), "") or \
                    (next((x for x in ln.links if x.startswith("http")), "") if key in ("portfolio", "website") else "")
                if link:
                    c.add_url(_display(link), link)
                continue
            if label in ("adresse", "address", "localisation", "location", "lieu", "ville", "city", "domicile") \
                    or (is_location(tok) and not c.location):
                c.location = c.location or tok
                continue
            rest.append(tok)
    for link in ln.links:  # icon-only links (a LinkedIn logo with a hyperlink)
        if link.startswith("mailto:"):
            c.email = c.email or link[7:].split("?")[0]
        elif link.startswith("tel:"):
            c.phone = c.phone or link[4:]
        elif link.startswith("http") and not any(_display(link).lower() == k.lower() for k in c.urls):
            if any(s in link.lower() for s in ("linkedin.com", "github.com", "gitlab.com", "kaggle.com")):
                c.add_url(_display(link), link)
    return rest


def _contact_only(ln: Line) -> bool:
    """A line made only of contact items (moved to the header wherever it is)."""
    t = ln.text
    left = EMAIL_RX.sub(" ", t)
    left = re.sub(r"(?:https?://)?(?:www\.)?(?:linkedin\.com/in/[\w%.-]+|github\.com/[\w.-]+)/?", " ", left)
    ph = _phone(left)
    if ph:
        left = left.replace(ph, " ")
    left = CONTACT_LABEL_RX.sub("", _strip_seps(left)).strip()
    return left != _strip_seps(t) and not re.search(r"\w{3,}", re.sub(r"(?i)linkedin|github|e-?mail|t[ée]l|phone", "", left))


# ------------------------------------------------------------ sections ----
def _is_label_line(t: str) -> bool:
    m = LABEL_LINE_RX.match(t)
    return bool(m and words(m.group("label")) <= 4 and not find_dates(m.group("label")))


def _is_entry_header(it: Line, cur: dict | None, kind: str) -> bool:
    if it.bullet:
        return False
    t = it.text
    if _is_label_line(t) or TECH_LABEL_RX.match(t):
        return False
    n = words(t)
    if find_dates(t) and n <= 22:
        return True
    if len(it.segs) > 1 and n <= 22:
        return True
    if (it.bold or it.lead_bold) and n <= 14 and not t.endswith("."):
        return True
    ekind = "education" if kind == "education" else "experience"
    keyword = _role_score(t, ekind) or _org_score(t, ekind)
    if cur is not None and cur["body"] and not keyword:
        return False
    if VERB_START_RX.match(normalize(t)) and not keyword:
        return False
    return n <= 10 and not t.endswith((".", "!"))


PIECE_SEP_RX = re.compile(r"\s+[|•·–—]\s+|\s*\|\s*|\s+-\s+|\s+[–—]$|^[–—]\s+")


def _date_split(text: str) -> list[tuple[str, bool]]:
    """Cut a text around its dates: [("Vermeg", False), ("Jul 2025 – Sep 2025", True)]."""
    m = find_dates(text)
    if not m:
        return [(text, False)]
    return [(text[:m.start()], False), (fmt_dates(m), True)] + _date_split(text[m.end():])


def _pieces(it: Line) -> list[tuple[str, int, bool, bool, bool]]:
    """(text, seg index, bold, italic, is a date) pieces of a header line: style runs, then dates,
    then separators ("Data intern | Vermeg")."""
    out = []
    for si, seg_runs in enumerate(it.runs or [[(s, False, False)] for s in it.segs]):
        styles = {(b, i) for t, b, i in seg_runs if re.search(r"\w", t)}
        chunks = [(t, b, i) for t, b, i in seg_runs] if len(styles) > 1 else \
            [("".join(t for t, _, _ in seg_runs), *next(iter(styles), (False, False)))]
        for text, b, i in chunks:
            for part, is_date in _date_split(text):
                if is_date:
                    out.append((part, si, b, i, True))
                    continue
                for p in PIECE_SEP_RX.split(part):
                    p = _strip_seps(p)
                    if p:
                        out.append((p, si, b, i, False))
    return out


def _split_single(p: str, kind: str) -> tuple[str, str]:
    """"Data Science Intern at Vermeg" -> (org "Vermeg", role "Data Science Intern")."""
    for sep in (r"\s+at\s+", r"\s+chez\s+", r"\s+@\s+", r"\s+within\s+", r"\s+au sein d[eu']\s*", r"\s+لدى\s+"):
        m = re.search(sep, p)
        if m and kind != "education":
            return _strip_seps(p[m.end():]), _strip_seps(p[:m.start()])
    if re.search(r"[,،]", p):
        for m in re.finditer(r"[,،]\s*", p):
            a, b = _strip_seps(p[:m.start()]), _strip_seps(p[m.end():])
            if not a or not b:
                continue
            ra, rb = _role_score(a, kind), _role_score(b, kind)
            oa, ob = _org_score(a, kind), _org_score(b, kind)
            if ra > oa and ob >= rb and (ob > 0 or rb == 0):
                return b, a
            if rb > ob and oa >= ra:
                return a, b
    if kind == "education":
        m = re.search(r"\s+(?:at|from|-|à l['’]|à|au)\s+(?=\S)", p)
        if m:
            a, b = _strip_seps(p[:m.start()]), _strip_seps(p[m.end():])
            if _org_score(b, kind) and _role_score(a, kind):
                return b, a
    return p, ""


def _entry_fields(head: list[Line], kind: str) -> dict:
    dates, location, extra_dur = "", "", ""
    parts: list[tuple[str, int, bool, bool]] = []
    for li, it in enumerate(head):
        pieces = _pieces(it)
        dated_segs = {si for _, si, _, _, is_date in pieces if is_date}
        for text, si, b, i, is_date in pieces:
            if is_date:
                dates = dates or text
                continue
            if DURATION_RX.fullmatch(text.strip()):
                extra_dur = extra_dur or text.strip(" ()")
                continue
            not_first = bool(parts) or li > 0
            # the location sits next to the dates (right-aligned) or after a separator
            beside_dates = si > 0 and si in dated_segs and words(text) <= 5 and not _role_score(text, kind) \
                and not _org_score(text, kind)
            if not location and not_first and (is_location(text) or beside_dates):
                location = text
                continue
            parts.append((text, si + li * 10, b, i))
    if extra_dur and dates and extra_dur not in dates:
        dates = f"{dates} ({extra_dur})"
    names = [p for p in parts]
    org = role = ""
    if len(names) == 1:
        org, role = _split_single(names[0][0], kind)
    elif names:
        texts = [p[0] for p in names]
        r_idx = [i for i, t in enumerate(texts) if _role_score(t, kind) > _org_score(t, kind)]
        o_idx = [i for i, t in enumerate(texts) if _org_score(t, kind) > _role_score(t, kind)]
        if r_idx and (not o_idx or o_idx[0] != r_idx[0]):
            ri = r_idx[0]
            oi = next((i for i in o_idx if i != ri), next(i for i in range(len(texts)) if i != ri))
        elif o_idx:
            oi = o_idx[0]
            ri = next(i for i in range(len(texts)) if i != oi)
        else:
            bold = [i for i, p in enumerate(names) if p[2] and not p[3]]
            ital = [i for i, p in enumerate(names) if p[3]]
            if bold and ital and bold[0] != ital[0]:
                oi, ri = bold[0], ital[0]
            else:
                oi, ri = 0, 1
        org, role = texts[oi], texts[ri]
        rest = [t for i, t in enumerate(texts) if i not in (oi, ri)]
        for t in rest:
            if not location and is_location(t):
                location = t
            else:
                role = f"{role}, {t}" if role else t
    if not location and "," in org:  # "Groupe SEB, Lyon"
        a, b = org.rsplit(",", 1)
        if _strip_seps(a) and is_location(b):
            org, location = _strip_seps(a), _strip_seps(b)
    return {"org": org, "role": role, "dates": dates, "location": location}


def _entries(items: list[Line], kind: str) -> list[dict]:
    groups: list[dict] = []
    cur: dict | None = None
    for it in items:
        if _is_entry_header(it, cur, kind):
            has_date = bool(find_dates(it.text))
            new = (cur is None or cur["body"] or len(cur["head"]) >= 3
                   or (has_date and any(find_dates(h.text) for h in cur["head"]))
                   or ((it.bold or it.lead_bold) and len(cur["head"]) >= 2 and any(h.bold or h.lead_bold for h in cur["head"])))
            if new:
                cur = {"head": [it], "body": []}
                groups.append(cur)
            else:
                cur["head"].append(it)
        else:
            if cur is None:
                cur = {"head": [], "body": []}
                groups.append(cur)
            cur["body"].append(it.text)
    out = []
    for g in groups:
        f = _entry_fields(g["head"], kind) if g["head"] else {"org": "", "role": "", "dates": "", "location": ""}
        f["bullets"] = [_strip_seps(b) if b.endswith((",", ";")) else b for b in g["body"]]
        if not f["org"] and f["role"]:
            f["org"], f["role"] = f["role"], ""
        if not f["org"]:
            if out:  # bullets with no header of their own belong to the entry above
                out[-1]["bullets"] += f["bullets"]
            continue
        out.append(f)
    return out


def _projects(items: list[Line]) -> list[dict]:
    out: list[dict] = []
    cur: dict | None = None

    def new(name: str) -> dict:
        p = {"name": name, "role": "", "dates": "", "text": "", "tech": "", "bullets": []}
        out.append(p)
        return p

    for it in items:
        t = it.text
        tm = TECH_LABEL_RX.match(t)
        if tm and cur is not None:
            cur["tech"] = (cur["tech"] + ", " if cur["tech"] else "") + _items_text(tm.group("v"))
            continue
        header = not it.bullet and (
            (it.bold or it.lead_bold) and words(t) <= 14 and not t.endswith(".")
            or len(it.segs) > 1 and words(t) <= 22
            or (find_dates(t) and words(t) <= 15)
            or ((cur is None or cur["text"] or cur["bullets"]) and words(t) <= 10 and not t.endswith(".")
                and not VERB_START_RX.match(normalize(t))))
        inline = None
        if not it.bullet and not header:
            # "Smart parking: IoT system that detects free spots."  or  "**Name** – one sentence"
            m = re.match(r"^(?P<n>[^:–—|]{3,60}?)\s*(?::|\s[–—|]\s)\s*(?P<t>.{15,})$", t)
            if m and words(m.group("n")) <= 8 and (it.lead_bold or cur is None or cur["text"] or cur["bullets"]):
                inline = m
        if header or inline:
            if inline:
                cur = new(_strip_seps(inline.group("n")))
                rest = inline.group("t").strip()
                if _looks_tech(rest) and not rest.endswith("."):
                    cur["tech"] = _items_text(rest)
                else:
                    cur["text"] = rest
                continue
            dates, tech, texts = "", "", []
            for text, _si, _b, _i, is_date in _pieces(it):
                if is_date:
                    dates = dates or text
                    continue
                pm = re.match(r"^(?P<n>.+?)\s*\((?P<x>[^()]+)\)$", text)  # "Name (Python, Flask)"
                if pm and _looks_tech(pm.group("x")):
                    tech, text = pm.group("x"), pm.group("n")
                texts.append(text)
            if not texts:  # a line with only the dates of the project above
                if cur is not None and not cur["dates"]:
                    cur["dates"] = dates
                continue
            cur = new(texts[0])
            cur["dates"], cur["tech"] = dates, _items_text(tech) if tech else ""
            for v in texts[1:]:
                if _looks_tech(v) and not CONTEXT_RX.search(normalize(v)):
                    cur["tech"] = (cur["tech"] + ", " if cur["tech"] else "") + _items_text(v)
                else:  # context: "Academic project, team of 4"
                    cur["role"] = f"{cur['role']}, {v}" if cur["role"] else v
            continue
        if cur is None:
            cur = new(t if words(t) <= 10 else "Project")
            if words(t) <= 10:
                continue
        if it.bullet or cur["text"]:
            cur["bullets"].append(t)
        else:
            cur["text"] = t
    return [p for p in out if p["name"]]


def _language_items(text: str) -> list[tuple[str, str]]:
    """"Arabic (native), French (C1)" -> [("Arabic", "native"), ("French", "C1")]."""
    n = normalize(text)
    hits = list(LANG_WORD_RX.finditer(n))
    if not hits:
        return []
    out = []
    for k, m in enumerate(hits):
        end = hits[k + 1].start() if k + 1 < len(hits) else len(text)
        name = text[m.start():m.end()]
        level = text[m.end():end]
        level = re.sub(r"^[\s:–—\-|,;•·]+|[\s,;|•·]+$", "", level).strip()
        if level.startswith("(") and level.endswith(")") and level.count("(") == 1:
            level = level[1:-1].strip()
        level = _strip_seps(level)
        out.append((name, level))
    return out


def _lang_text(name: str, level: str) -> str:
    """"Anglais", "C1 (TOEFL 102)" -> "Anglais (C1, TOEFL 102)"."""
    if not level:
        return name
    flat = re.sub(r"\s*\(([^()]*)\)", r", \1", level)
    return f"{name} ({flat})"


def _skills(items: list[Line], title: str) -> list[dict]:
    groups: list[dict] = []
    loose: list[str] = []
    for it in items:
        t = it.text
        if len(it.segs) > 1 and words(it.segs[0]) <= 4 and not it.segs[0].endswith("."):
            groups.append({"label": it.segs[0].rstrip(" :"), "items": _items_text(", ".join(it.segs[1:]))})
            continue
        m = LABEL_LINE_RX.match(t)
        if m and words(m.group("label")) <= 5:
            groups.append({"label": _strip_seps(m.group("label")), "items": _items_text(m.group("value"))})
            continue
        if (it.bold or t.endswith(":")) and words(t) <= 4 and "," not in t and not it.bullet:
            groups.append({"label": t.rstrip(" :"), "items": ""})
            continue
        if groups and not groups[-1]["items"]:
            groups[-1]["items"] = _items_text(t)
        elif groups and groups[-1]["label"] and not it.bullet and t[:1].islower():
            groups[-1]["items"] = _items_text(groups[-1]["items"] + ", " + t)
        else:
            loose.append(_items_text(t))
    groups = [g for g in groups if g["items"]] + [g for g in groups if not g["items"] and False]
    if loose:
        groups.append({"label": title, "items": ", ".join(x for x in loose if x)})
    return [g for g in groups if g["items"]]


def _list_items(items: list[Line]) -> list[str]:
    out: list[str] = []
    prev: Line | None = None
    for it in items:
        t = it.text
        if out and prev is not None and not it.bullet and not prev.bullet is False and it.italic and not prev.italic \
                and words(t) <= 8:
            out[-1] = f"{out[-1]}, {t}"
        else:
            out.append(t)
        prev = it
    return out


def _has_entries(items: list[Line]) -> bool:
    return any(not it.bullet and find_dates(it.text) and words(it.text) <= 22 for it in items)


# ================================================================== main ====
def extract(filename: str, data: bytes, lang: str | None = None, links: list[str] | None = None) -> dict:
    """Read one CV file. Returns {"cv": CV content JSON, "facts": facts of this CV, "warnings": [...],
    "lang": "fr"|"en", "source": "pdf"|"docx"|"txt", "pages": n}. Raises ExtractError."""
    if not data:
        raise ExtractError(f"{filename}: the file is empty.")
    try:
        lines, doc_links, notes, pages, src = read_lines(filename, data)
    except ExtractError as exc:
        raise ExtractError(f"{filename}: {exc}") from exc
    doc_links = list(dict.fromkeys((links or []) + doc_links))
    if sum(len(ln.text) for ln in lines) < 150:
        raise ExtractError(f"{filename}: almost no text could be read. If it is a scanned image, export your CV "
                           "again as a text PDF (from Word, Google Docs, LaTeX...).")
    lang = lang or guess_language(" ".join(ln.text for ln in lines))
    warnings = list(notes)

    # ---- name and headline (found first: in a sidebar layout they may sit after other blocks)
    body = _body_size(lines)
    first_page = [i for i, ln in enumerate(lines) if ln.page == 0][:60]

    def name_part(ln: Line) -> str | None:
        for p in _split_header_text(ln.segs[0]):
            if _name_shape(p):
                return p
            break
        return None

    cands = [i for i in first_page if not lines[i].bullet and name_part(lines[i])]
    name_i = None
    titled = [i for i in cands if lines[i].hint == "title"]
    if titled:
        name_i = titled[0]
    elif cands and src == "pdf" and body:
        top = max(cands, key=lambda i: (lines[i].size, -i))
        name_i = top if lines[top].size >= body + 1 else None
    if name_i is None and cands:
        early = [i for i in cands if i <= 4 and _role_score(lines[i].text, "experience") == 0]
        name_i = (early or [i for i in cands if i <= 4] or [None])[0]
    if name_i is None:
        raise ExtractError(f"{filename}: no name was found at the top of the CV. Put your full name on the first "
                           "line and upload it again.")
    name_line = lines[name_i]
    name = name_part(name_line)
    used = {name_i}
    head_extra: list[str] = []
    for p in _split_header_text(name_line.text)[1:]:
        head_extra.append(p)

    headings = find_headings(lines, src)
    if not headings:
        raise ExtractError(f"{filename}: no section titles (Experience, Education, Skills...) were recognised. "
                           "Give each part of your CV a standard title and upload it again.")
    headline = ""
    for j in range(name_i + 1, min(name_i + 3, len(lines))):
        ln = lines[j]
        if j in headings or ln.bullet or ln.page != name_line.page:
            break
        probe = _Contact()
        rest = _contact_from_line(ln, probe, [])
        if rest and not (probe.email or probe.phone or probe.urls) and words(ln.text) <= 14 \
                and not find_dates(ln.text) and not PERSONAL_RX.search(ln.text) and not LOOKING_RX.search(ln.text):
            headline = ln.text
            used.add(j)
        break
    if not headline and head_extra:
        headline = head_extra.pop(0)

    # ---- split into sections
    first_h = min(headings)
    header_lines = [ln for i, ln in enumerate(lines) if i < first_h and i not in used]
    sections: list[dict] = []
    for k, (i, (kind, title)) in enumerate(sorted(headings.items())):
        end = sorted(headings)[k + 1] if k + 1 < len(headings) else len(lines)
        sec_lines = [lines[j] for j in range(i + 1, end) if j not in used]
        if kind == "contact":
            header_lines += sec_lines
            continue
        moved = [ln for ln in sec_lines if _contact_only(ln)]
        header_lines += moved
        sec_lines = [ln for ln in sec_lines if ln not in moved]
        sections.append({"kind": kind, "title": title, "lines": sec_lines})

    # ---- header: contact, extra text
    contact = _Contact()
    texts: list[str] = list(head_extra)
    for ln in header_lines:
        texts += _contact_from_line(ln, contact, doc_links)
    for link in doc_links:  # LinkedIn / GitHub links anywhere in the file
        if any(s in link.lower() for s in ("linkedin.com/in/", "linkedin.com/pub/")) and not contact.linkedin:
            contact.add_url(_display(link), link)
        elif re.fullmatch(r"(https?://)?(www\.)?github\.com/[\w.-]+/?", link, re.I) and not contact.github:
            contact.add_url(_display(link), link)
        elif link.startswith("mailto:") and not contact.email:
            contact.email = link[7:].split("?")[0]
    summary_from_header, personal, looking = [], [], []
    for t in texts:
        if not t:
            continue
        if not headline and words(t) <= 14 and not PERSONAL_RX.search(t) and not LOOKING_RX.search(t) \
                and not find_dates(t):
            headline = t
        elif words(t) >= 8:
            summary_from_header.append(t)
        elif LOOKING_RX.search(t):
            looking.append(t)
        else:
            personal.append(t)

    # ---- sections
    cv_sections: list[dict] = []
    facts = {"education": [], "experience": [], "projects": [], "certifications": [], "skills": {},
             "languages": [], "other": list(personal)}
    skills_sec: dict | None = None
    lang_groups: list[dict] = []
    lay = _layout(lines)
    for sec in sections:
        kind, title = sec["kind"], sec["title"]
        items = _merge_wrapped(sec["lines"], src, lay)
        if not items:
            continue
        stype = SECTION_TYPE[kind]
        if stype == "auto":
            if _has_entries(items):
                stype = "experience"
            elif sum(it.bullet for it in items) >= 2 or len(items) >= 3:
                stype = "list"
            else:
                stype = "text"
        if kind == "other":
            warnings.append(f"The section \"{title}\" is not a usual CV section: it was kept as it is, check it.")
        if stype == "summary" or stype == "text":
            if stype == "text" and sum(it.bullet for it in items) >= 2:
                cv_sections.append({"type": "list", "title": title, "items": _list_items(items)})
            else:
                text = " ".join(it.text for it in items)
                cv_sections.append({"type": stype, "title": title, "text": text})
            if kind in ("interests", "volunteering", "awards", "other", "publications", "references"):
                facts["other"].append(f"{title}: " + " ".join(it.text for it in items))
        elif stype in ("experience", "education"):
            ekind = "education" if kind == "education" else "experience"
            entries = _entries(items, ekind)
            if not entries:
                cv_sections.append({"type": "text", "title": title, "text": " ".join(it.text for it in items)})
                continue
            cv_sections.append({"type": stype, "title": title, "entries": entries})
            for e in entries:
                if kind == "education":
                    facts["education"].append({"school": e["org"], "degree": e["role"], "dates": e["dates"],
                                               "location": e["location"], "details": e["bullets"]})
                elif kind == "experience":
                    tech = "; ".join(TECH_LABEL_RX.match(b).group("v") for b in e["bullets"] if TECH_LABEL_RX.match(b))
                    facts["experience"].append({"org": e["org"], "role": e["role"], "dates": e["dates"],
                                                "location": e["location"],
                                                "facts": [b for b in e["bullets"] if not TECH_LABEL_RX.match(b)],
                                                "tech": tech.replace(";", ",")})
                else:
                    head = ", ".join(x for x in (e["org"], e["role"], e["dates"]) if x)
                    facts["other"].append(f"{title}: {head}" + (": " + " ".join(e["bullets"]) if e["bullets"] else ""))
        elif stype == "projects":
            projs = _projects(items)
            if not projs:
                continue
            cv_sections.append({"type": "projects", "title": title, "entries": [
                {k: v for k, v in p.items() if v or k == "name"} for p in projs]})
            for p in projs:
                facts["projects"].append({"name": p["name"], "context": p["role"], "dates": p["dates"],
                                          "facts": [x for x in [p["text"]] + p["bullets"] if x], "tech": p["tech"]})
        elif stype == "skills":
            if kind == "languages":
                text = ", ".join(it.text for it in items)
                text = re.sub(rf"^{re.escape(title)}\s*:\s*", "", text, flags=re.I)
                langs = _language_items(text)
                if not langs:
                    langs = [(it.text, "") for it in items]
                lang_groups.append({"label": title, "items": ", ".join(_lang_text(n, lv) for n, lv in langs)})
                facts["languages"] += [{"language": n, "level": lv} for n, lv in langs]
                if skills_sec is None:
                    skills_sec = {"type": "skills", "title": title, "groups": []}
                    cv_sections.append(skills_sec)
                continue
            groups = _skills(items, title)
            if skills_sec is None or skills_sec["groups"] == [] and skills_sec["title"] in [g["label"] for g in lang_groups]:
                if skills_sec is None:
                    skills_sec = {"type": "skills", "title": title, "groups": []}
                    cv_sections.append(skills_sec)
                else:
                    skills_sec["title"] = title
            for g in groups:
                langs = _language_items(g["items"]) if re.search(r"lang", normalize(g["label"])) else []
                if langs and len(langs) >= len([x for x in g["items"].split(",") if x.strip()]) / 2:
                    facts["languages"] += [{"language": n, "level": lv} for n, lv in langs]
                else:
                    facts["skills"][g["label"]] = g["items"]
                skills_sec["groups"].append(g)
        else:  # list
            lst = _list_items(items)
            if len(lst) == 1 and not items[0].bullet and kind not in ("certifications",):
                cv_sections.append({"type": "text", "title": title, "text": lst[0]})
            else:
                cv_sections.append({"type": "list", "title": title, "items": lst})
            if kind == "certifications":
                facts["certifications"] += lst
            else:
                facts["other"] += [f"{title}: {x}" for x in lst]
    if skills_sec is not None:
        taken = {normalize(g["label"]).strip() for g in skills_sec["groups"]}
        for g in lang_groups:  # "Languages: Python, SQL" already there: the spoken ones get their own label
            if normalize(g["label"]).strip() in taken:
                g["label"] = {"en": "Spoken languages", "fr": "Langues parlées", "ar": "اللغات المحكية"}.get(lang, "Spoken languages")
            skills_sec["groups"].append(g)
        if not skills_sec["groups"]:
            cv_sections.remove(skills_sec)
    if summary_from_header and not any(s["type"] == "summary" for s in cv_sections):
        cv_sections.insert(0, {"type": "summary", "title": STANDARD[lang]["summary"],
                               "text": " ".join(summary_from_header)})
    if not cv_sections:
        raise ExtractError(f"{filename}: the section titles were found but no content under them could be read.")

    # ---- contact lines (as cv_builder shows them) and the facts header
    line1 = [{"text": contact.email, "url": f"mailto:{contact.email}"}] if contact.email else []
    if contact.phone:
        line1.append({"text": contact.phone, "url": "tel:" + re.sub(r"[^\d+]", "", contact.phone)})
    if contact.location:
        line1.append({"text": contact.location})
    line2 = [{"text": d, "url": contact.urls.get(d) or f"https://{d}"}
             for d in [contact.linkedin, contact.github, contact.portfolio, *contact.other] if d]
    city, country = split_location(contact.location)
    summary_text = " ".join(s["text"] for s in cv_sections if s["type"] == "summary")
    looking_for = next((s.strip() for s in re.split(r"(?<=[.!?])\s+", summary_text) if LOOKING_RX.search(s)), "")
    looking_for = looking_for or " ".join(looking)
    if looking and looking_for != " ".join(looking):
        facts["other"] += looking
    facts.update({
        "name": name, "headline": headline,
        "contact": {"email": contact.email, "phone": contact.phone, "city": city, "country": country,
                    "location": contact.location, "linkedin": contact.linkedin, "github": contact.github,
                    "portfolio": contact.portfolio, "other": contact.other},
        "looking_for": looking_for,
        "text": " ".join([headline, summary_text, " ".join(looking)]),
    })
    cv = {"meta": {"language": lang, "font": "palatino", "target": f"Base CV ({LANG_NAME[lang]})"},
          "name": name, "headline": headline, "contact": [x for x in (line1, line2) if x],
          "sections": [_clean_section(s) for s in cv_sections]}
    if not headline:
        warnings.append("No title line was found under your name (for example \"Data science student\"): "
                        "add one in the profile.")
    return {"cv": cv, "facts": facts, "warnings": warnings, "lang": lang, "source": src, "pages": pages}


def _clean_section(s: dict) -> dict:
    if s["type"] in ("experience", "education"):
        s["entries"] = [{k: e.get(k, "") for k in ("org", "role", "dates", "location", "bullets")} for e in s["entries"]]
    return s


def split_location(loc: str) -> tuple[str, str]:
    parts = [re.sub(r"\b\d{4,5}\b", "", p).strip() for p in (loc or "").split(",")]
    parts = [p for p in parts if p]
    if not parts:
        return "", ""
    if normalize(parts[-1]).strip() in COUNTRIES:
        return (parts[-2] if len(parts) > 1 else ""), parts[-1]
    return parts[-1], ""


def guess_language(text: str) -> str:
    letters = re.findall(r"[^\W\d_]", text)
    if letters and sum("\u0600" <= c <= "\u06ff" for c in letters) / len(letters) > 0.3:
        return "ar"
    toks = re.findall(r"[a-zàâçéèêëîïôûùüÿœ']+", text.lower())
    fr = sum(t in {"le", "la", "les", "des", "et", "en", "du", "une", "dans", "pour", "avec", "sur", "au", "aux",
                   "de", "formation", "compétences", "expérience", "langues", "projets", "stage"} for t in toks)
    en = sum(t in {"the", "and", "of", "in", "with", "for", "to", "on", "at", "a", "an", "skills", "experience",
                   "education", "projects", "languages", "internship"} for t in toks)
    return "fr" if fr > en else "en"


# ================================================================== facts ====
def _numbers(text: str) -> set[str]:
    t = re.sub(r"(?<=\d)[ ,.  ](?=\d{3}\b)", "", text)
    out = set()
    for n in re.findall(r"\d+(?:[.,]\d+)?", t):
        n = n.replace(",", ".")
        if re.fullmatch(YEAR, n):
            continue
        out.add(str(int(n)) if n.isdigit() else n)
    return out


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]{2,}", normalize(text))
            if w not in {"de", "la", "le", "les", "des", "du", "of", "the", "and", "et", "for", "pour", "in", "en"}}


def _similar(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    return len(ta & tb) / min(len(ta), len(tb)) if ta and tb else 0.0


def _match(main: list[dict], other: list[dict], name_key: str) -> list[tuple[int, int]]:
    pairs, taken = [], set()
    for i, a in enumerate(main):
        best, best_score = None, 0.0
        for j, b in enumerate(other):
            if j in taken:
                continue
            ya = {d[:4] for d in date_key(a.get("dates", ""))}
            yb = {d[:4] for d in date_key(b.get("dates", ""))}
            score = 2.0 * (bool(ya) and ya == yb) + 2.0 * (_similar(a[name_key], b[name_key]) >= 0.5)
            score += 1.0 * (_similar(a.get("tech", ""), b.get("tech", "")) >= 0.5) + 0.5 * (i == j)
            if score > best_score:
                best, best_score = j, score
        if best is not None and best_score >= 2.5:
            pairs.append((i, best))
            taken.add(best)
    return pairs


def lang_key(name: str) -> str:
    n = normalize(name).strip()
    return next((k for k, v in LANGUAGES.items() if n in v), n)


def build_facts(results: dict[str, dict], today: dt.date | None = None) -> dict:
    """Merge the facts of the French and English CVs of one person into the fact-sheet JSON
    (the shape profile_store.render_master_profile reads), with preferences and to_confirm."""
    today = today or dt.date.today()
    order = [lg for lg in ("en", "fr") if lg in results] + [lg for lg in results if lg not in ("en", "fr")]
    main_lang = order[0]
    f = copy.deepcopy(results[main_lang]["facts"])
    confirm: list[str] = []
    other_lang = order[1] if len(order) > 1 else None
    if other_lang:
        o = results[other_lang]["facts"]
        on, mn = LANG_NAME.get(other_lang, other_lang), LANG_NAME.get(main_lang, main_lang)
        for key, name_key, label in (("experience", "org", "experience"), ("education", "school", "education entry"),
                                     ("projects", "name", "project")):
            pairs = _match(f[key], o[key], name_key)
            matched = {j for _, j in pairs}
            for i, j in pairs:
                a, b = f[key][i], o[key][j]
                ka, kb = date_key(a.get("dates", "")), date_key(b.get("dates", ""))
                if ka and kb:
                    if any("-" in x for x in ka) and any("-" in x for x in kb):
                        differ = ka != kb
                    else:
                        differ = [x[:4] for x in ka] != [x[:4] for x in kb]
                    if differ:
                        confirm.append(f"The dates of \"{a[name_key]}\" differ between your CVs ({mn}: "
                                       f"{a['dates']}, {on}: {b['dates']}): which ones are right?")
                facts_a = " ".join(a.get("facts") or a.get("details") or [])
                facts_b = " ".join(b.get("facts") or b.get("details") or [])
                na, nb = _numbers(facts_a), _numbers(facts_b)
                if na and nb and na != nb:
                    only_a, only_b = sorted(na - nb), sorted(nb - na)
                    confirm.append(f"The numbers for \"{a[name_key]}\" differ between your CVs ({mn} only: "
                                   f"{', '.join(only_a) or 'none'}, {on} only: {', '.join(only_b) or 'none'}): "
                                   "which ones are right?")
            for j, b in enumerate(o[key]):
                if j not in matched:
                    f[key].append(b)
                    confirm.append(f"\"{b[name_key]}\" ({label}) is only in your {on} CV: should it be on both?")
            for i, a in enumerate(f[key][:len(f[key]) - (len(o[key]) - len(matched))]):
                if i not in {x for x, _ in pairs}:
                    confirm.append(f"\"{a[name_key]}\" ({label}) is only in your {mn} CV: should it be on both?")
        seen = {normalize(c) for c in f["certifications"]}
        f["certifications"] += [c for c in o["certifications"] if normalize(c) not in seen]
        have = {normalize(x.strip()) for v in f["skills"].values() for x in v.split(",")}
        extra = [x.strip() for v in o["skills"].values() for x in v.split(",")
                 if x.strip() and normalize(x.strip()) not in have]
        if extra:
            f["skills"][f"Also in the {on} CV"] = ", ".join(dict.fromkeys(extra))
        known = {lang_key(x["language"]) for x in f["languages"]}
        f["languages"] += [x for x in o["languages"] if lang_key(x["language"]) not in known]
        # the other CV's interests / awards are usually the same facts translated: add only new kinds
        kinds = {title_kind(x.split(":", 1)[0]) for x in f["other"]}
        f["other"] += [x for x in o["other"] if x not in f["other"] and title_kind(x.split(":", 1)[0]) not in kinds]
        for k in ("email", "phone", "city", "country", "linkedin", "github", "portfolio"):
            f["contact"][k] = f["contact"].get(k) or o["contact"].get(k, "")
        if not f["looking_for"]:
            f["looking_for"] = o["looking_for"]
        if f["name"] and o["name"] and normalize(f["name"]) != normalize(o["name"]):
            confirm.append(f"Your name is written differently in your CVs (\"{f['name']}\" and \"{o['name']}\"): "
                           "which spelling is right?")
    for e in f["experience"]:
        if not e["dates"]:
            confirm.append(f"No dates were found for \"{e['org']}\": add them if they are missing.")
        if not e["role"]:
            confirm.append(f"No job title was found for \"{e['org']}\": what was your role?")
    for e in f["education"]:
        if not e["dates"]:
            confirm.append(f"No dates were found for \"{e['school']}\": add them if they are missing.")
    if not f["contact"].get("email"):
        confirm.append("No email address was found in your CV: add it to the profile.")
    if not f["contact"].get("phone"):
        confirm.append("No phone number was found in your CV: add it if you want it on your CVs.")
    for x in f["languages"]:
        if not x["level"]:
            confirm.append(f"No level is given for {x['language']}: which one (A1 to C2, native)?")
    texts = " ".join(results[lg]["facts"].get("text", "") for lg in order)
    prefs = preferences(f, texts, today)
    if not prefs.get("contract") and not prefs.get("start_window"):
        confirm.append("Your CVs do not say what you are looking for (contract, start date, duration): "
                       "set it in Preferences.")
    f["preferences"] = prefs
    f["to_confirm"] = list(dict.fromkeys(confirm))
    f.pop("text", None)
    return f


CONTRACTS = [
    (r"\bpfe\b|(?:stage|internship) de fin d'etudes|stage de fin d'etude|end[- ]of[- ]stud(?:y|ies)(?: internship| project)?|"
     r"projet de fin d'etudes|final[- ]year (?:internship|project)|graduation (?:internship|project)|"
     r"master'?s? (?:thesis|internship)|stage de master",
     "end-of-study internship"),
    (r"alternance|apprentissage|apprenticeship|work[- ]study|contrat pro", "work-study (alternance)"),
    (r"summer internship|stage d'ete|stage ouvrier", "summer internship"),
    (r"\bstage\b|\binternship\b", "internship"),
    (r"\bcdi\b|full[- ]time (?:position|job|role)|permanent (?:position|contract|job)|premier emploi|first job",
     "full-time job (CDI)"),
    (r"\bcdd\b|fixed[- ]term", "fixed-term contract (CDD)"),
    (r"\bfreelance\b", "freelance"),
]
MONTHS_FULL = {"janvier": 1, "january": 1, "jan": 1, "janv": 1, "fevrier": 2, "february": 2, "feb": 2, "fev": 2,
               "fevr": 2, "mars": 3, "march": 3, "mar": 3, "avril": 4, "april": 4, "apr": 4, "avr": 4, "mai": 5,
               "may": 5, "juin": 6, "june": 6, "jun": 6, "juillet": 7, "july": 7, "jul": 7, "juil": 7, "aout": 8,
               "august": 8, "aug": 8, "septembre": 9, "september": 9, "sept": 9, "sep": 9, "octobre": 10,
               "october": 10, "oct": 10, "novembre": 11, "november": 11, "nov": 11, "decembre": 12,
               "december": 12, "dec": 12}


def preferences(f: dict, text: str, today: dt.date) -> dict:
    """What the candidate is looking for, read from the headline, the profile and the header."""
    raw = " ".join([f.get("looking_for") or "", text])
    look, back = "", []  # normalized text (no accents, lowercase) + where each of its characters comes from
    for i, ch in enumerate(raw):
        n = normalize(ch)
        look += n
        back += [i] * len(n)
    contract = next((label for rx, label in CONTRACTS if re.search(rx, look)), "")
    dur = re.search(r"\b(\d{1,2})\s*(?:(?:-|–|a|to)\s*(\d{1,2})\s*)?[- ]?(?:mois|months?)\b", look)
    duration = {}
    if dur:
        lo, hi = int(dur.group(1)), int(dur.group(2) or dur.group(1))
        duration = {"ideal": hi, "min": lo, "max": hi}
        if contract:
            contract = f"{hi}-month {contract}" if lo == hi else f"{lo} to {hi}-month {contract}"
    starts = []
    month_rx = "|".join(sorted(MONTHS_FULL, key=len, reverse=True))
    for m in re.finditer(r"(?:starting|from|as of|beginning|begin|start(?:ing)? in|available (?:from|in)|"
                         r"a partir d[eu']|a compter d[eu']|des|debut|disponible(?: a partir d[eu']| des| en| le)?)"
                         rf"\s+(?:(?:le|the)\s+)?(?:\d{{1,2}}(?:er|st|nd|rd|th)?\s+)?(?P<m>{month_rx})\.?\s*(?P<y>20\d\d)?\b",
                         look):
        month = MONTHS_FULL[m.group("m")]
        year = int(m.group("y")) if m.group("y") else (today.year if month >= today.month else today.year + 1)
        starts.append(f"{year}-{month:02d}")
    roles = []
    dm = re.search(r"(?:internship|stage|alternance|apprenticeship|job|position|poste|role|cdi|cdd|opportunit\w*)"
                   r"[^.]*?\b(?:in|en|dans|on)\s+(?:the field of\s+|le domaine (?:de la |du |de l'|des |de )?)?"
                   r"(?P<d>[a-z][\w'&+ -]+?)(?=\s+(?:starting|from|as of|beginning|a partir|des|debut|at|within|for|"
                   r"pour|based|located|available|disponible|in|a|au|en|dans|or|ou)\b|[,.;]|$)", look)
    if dm and not is_location(dm.group("d")) and words(dm.group("d")) <= 6:
        roles.append(raw[back[dm.start("d")]:back[dm.end("d") - 1] + 1].strip())  # as written, with accents
    if f.get("headline"):  # "Data Science Student" -> "Data Science"
        role = re.sub(r"(?i)\b(student|[ée]tudiante?|[ée]l[èe]ve|final[- ]year|junior)\b", " ", f["headline"])
        role = _strip_seps(re.sub(r"\s+", " ", role))
        if words(role) >= 1:
            roles.append(role)
    city, country = f["contact"].get("city", ""), f["contact"].get("country", "")
    langs = {x["language"]: x["level"] for x in f.get("languages", []) if x.get("level")}
    return {
        "contract": contract,
        "start_window": list(dict.fromkeys(starts)),
        "duration_months": duration,
        "target_roles": list(dict.fromkeys(roles)),
        "acceptable_roles": [],
        "home_city": city,
        "home_country": country,
        "open_to_remote": bool(re.search(r"remote|teletravail|a distance|hybrid", look)) or True,
        "open_to_abroad": bool(re.search(r"mobilite (?:internationale|geographique)|open to relocat|willing to "
                                         r"relocate|international mobility|pret a (?:me deplacer|demenager)|abroad|"
                                         r"a l'etranger", look)),
        "languages": langs,
    }


def relabel(cv: dict, lang: str) -> dict:
    """A copy of a CV for the other language when it was not uploaded and cannot be translated:
    the same content, with the standard section titles of that language."""
    out = copy.deepcopy(cv)
    out["meta"] = {**out.get("meta", {}), "language": lang, "target": f"Base CV ({LANG_NAME[lang]}, copy)"}
    for s in out["sections"]:
        kind = title_kind(s.get("title", "")) or s["type"]
        kind = {"list": "certifications", "text": "interests"}.get(kind, kind)
        s["title"] = STANDARD[lang].get(kind, s.get("title", ""))
        if s["type"] == "skills":
            for g in s["groups"]:
                if title_kind(g["label"]) == "languages":
                    g["label"] = STANDARD[lang]["languages"]
    return out


# =================================================================== CLI ====
def summary(res: dict, filename: str) -> str:
    cv = res["cv"]
    out = [f"{filename} ({res['lang']}, {res['source']}, {res['pages']} page{'s' if res['pages'] > 1 else ''})",
           f"  Name      {cv['name']}", f"  Headline  {cv['headline'] or '-'}",
           "  Contact   " + " · ".join(it["text"] for line in cv["contact"] for it in line)]
    for s in cv["sections"]:
        n = (f"{len(s['entries'])} entries" if "entries" in s else f"{len(s['groups'])} groups" if "groups" in s
             else f"{len(s['items'])} items" if "items" in s else f"{len(s.get('text', ''))} characters")
        out.append(f"  {s['type']:<10}  {s['title']}: {n}")
        for e in s.get("entries", []):
            head = " | ".join(x for x in (e.get("org") or e.get("name"), e.get("role"), e.get("dates"), e.get("location")) if x)
            out.append(f"              - {head} ({len(e.get('bullets', []))} bullets)")
    for w in res["warnings"]:
        out.append(f"  ! {w}")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Read CV files into CV content JSON and a fact sheet (no AI).")
    ap.add_argument("files", nargs="+", help="PDF, DOCX, TXT or MD files of one person")
    ap.add_argument("--lang", help="language of each file, fr or en (comma-separated, default: detected)")
    ap.add_argument("--json", help="write the CV content JSON here (one file only)")
    ap.add_argument("--facts", help="write the merged fact sheet JSON here")
    args = ap.parse_args(argv)
    langs = (args.lang or "").split(",") if args.lang else []
    results: dict[str, dict] = {}
    for k, name in enumerate(args.files):
        path = Path(name)
        if not path.is_file():
            print(f"{name}: file not found", file=sys.stderr)
            return 1
        lang = langs[k].strip() if k < len(langs) and langs[k].strip() else None
        if lang and lang not in LANG_NAME:
            print(f"--lang must be fr or en, not {lang!r}", file=sys.stderr)
            return 1
        try:
            res = extract(path.name, path.read_bytes(), lang)
        except ExtractError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print(summary(res, path.name))
        results[res["lang"] if res["lang"] not in results else f"{res['lang']}{k}"] = res
    if args.json:
        if len(args.files) > 1:
            print("--json takes one file only", file=sys.stderr)
            return 1
        Path(args.json).write_text(json.dumps(next(iter(results.values()))["cv"], ensure_ascii=False, indent=2) + "\n",
                                   encoding="utf-8")
        print(f"CV content written to {args.json}")
    if args.facts:
        facts = build_facts({k: v for k, v in results.items() if k in LANG_NAME} or results)
        Path(args.facts).write_text(json.dumps(facts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Fact sheet written to {args.facts}")
        for q in facts["to_confirm"]:
            print(f"  ? {q}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
