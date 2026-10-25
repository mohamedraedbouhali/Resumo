"""Read an uploaded CV (PDF, DOCX, TXT) into plain text + the hyperlinks it contains."""

from __future__ import annotations

import html
import re
import zipfile
from io import BytesIO
from pathlib import Path

import fitz  # PyMuPDF

MAX_BYTES = 10 * 1024 * 1024
SUPPORTED = (".pdf", ".docx", ".txt", ".md")


class DocumentError(ValueError):
    pass


def read_document(filename: str, data: bytes) -> dict:
    ext = Path(filename or "").suffix.lower()
    if not data:
        raise DocumentError(f"{filename}: the file is empty.")
    if len(data) > MAX_BYTES:
        raise DocumentError(f"{filename}: the file is larger than 10 MB.")
    if ext == ".pdf":
        text, links, pages = _pdf(data, filename)
    elif ext == ".docx":
        text, links, pages = _docx(data, filename)
    elif ext in (".txt", ".md"):
        text, links, pages = _plain(data), [], 1
    else:
        raise DocumentError(f"{filename}: unsupported file type. Use PDF, DOCX or TXT.")
    text = _clean(text)
    if len(text) < 150:
        raise DocumentError(f"{filename}: almost no text could be read. If it is a scanned image, "
                            "export your CV again as a text PDF (from Word, Google Docs, LaTeX...).")
    links += [m for m in re.findall(r"https?://[^\s)>\]]+", text) if m not in links]
    return {"filename": filename, "ext": ext, "pages": pages, "text": text[:40000],
            "links": list(dict.fromkeys(links))[:40]}


def _pdf(data: bytes, filename: str) -> tuple[str, list[str], int]:
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001 - PyMuPDF raises several types
        raise DocumentError(f"{filename}: not a readable PDF ({exc}).") from exc
    if doc.needs_pass:
        raise DocumentError(f"{filename}: the PDF is password-protected.")
    text = "\n".join(page.get_text("text") for page in doc)
    links = [ln["uri"] for page in doc for ln in page.get_links() if ln.get("uri")]
    return text, links, len(doc)


def _docx(data: bytes, filename: str) -> tuple[str, list[str], int]:
    try:
        z = zipfile.ZipFile(BytesIO(data))
        xml = z.read("word/document.xml").decode("utf-8", errors="replace")
        rels = z.read("word/_rels/document.xml.rels").decode("utf-8", errors="replace") \
            if "word/_rels/document.xml.rels" in z.namelist() else ""
    except (zipfile.BadZipFile, KeyError) as exc:
        raise DocumentError(f"{filename}: not a readable DOCX file.") from exc
    paras = []
    for p in re.split(r"</w:p>", xml):
        p = re.sub(r"<w:tab/>|<w:br/>", " ", p)
        paras.append(html.unescape("".join(re.findall(r"<w:t(?:\s[^>]*)?>([^<]*)</w:t>", p))))
    links = [html.unescape(u) for u in re.findall(r'Target="((?:https?|mailto):[^"]+)"', rels)]
    return "\n".join(paras), links, 1


def _plain(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _clean(text: str) -> str:
    text = text.replace(" ", " ").replace("\r", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = "\n".join(line.strip() for line in text.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip()
