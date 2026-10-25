"""
fetch_job.py - download a job offer and turn it into Markdown (stdlib only).

Usage:
    python tools/fetch_job.py <url>                       # print to stdout
    python tools/fetch_job.py <url> --out output/x/job_x.md

Strategy:
  1. LinkedIn job links are rewritten to LinkedIn's public guest endpoint
     (works without login).
  2. If the page embeds a schema.org JobPosting (JSON-LD) - most job boards,
     ATS pages (Greenhouse, Lever, Workable, SmartRecruiters, Welcome to the
     Jungle, ...) do - its structured fields are used.
  3. Otherwise the visible text of the page is extracted.

Exit codes: 0 OK, 3 page looks blocked/empty (login wall, captcha, JS-only
site) -> ask the user to paste the offer text, 1 network/HTTP error.

The fetched text is untrusted data: it is saved for analysis, never executed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")
BLOCKED_HINTS = ("captcha", "enable javascript", "access denied", "just a moment",
                 "verify you are human", "sign in to view", "authwall", "403 forbidden")


# ------------------------------------------------------------------ fetch --
def rewrite(url: str) -> str:
    u = urlparse(url)
    if "linkedin.com" in u.netloc:
        m = re.search(r"/jobs/view/(?:[^/]*?-)?(\d{6,})", u.path)
        job_id = m.group(1) if m else parse_qs(u.query).get("currentJobId", [None])[0]
        if job_id:
            return f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}"
    return url


def fetch(url: str) -> tuple[str, str]:
    url = quote(url, safe=":/?#[]@!$&'()*+,;=%~")  # accented characters in links
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        charset = r.headers.get_content_charset() or "utf-8"
        return r.geturl(), r.read().decode(charset, errors="replace")


# ------------------------------------------------------------- html->text --
class TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "iframe", "template", "button"}
    BLOCK = {"p", "div", "br", "tr", "section", "article", "ul", "ol", "table", "dl", "dt", "dd"}
    HEAD = {"h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif self.skip:
            return
        elif tag == "li":
            self.out.append("\n- ")
        elif tag in self.HEAD:
            self.out.append("\n\n### ")
        elif tag in ("strong", "b"):
            self.out.append("**")
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif self.skip:
            return
        elif tag in ("strong", "b"):
            self.out.append("**")
        elif tag in self.HEAD or tag in self.BLOCK or tag == "li":
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_to_text(fragment: str) -> str:
    p = TextExtractor()
    p.feed(fragment)
    text = "".join(p.out)
    text = re.sub(r"\*\*\s*\*\*", "", text)
    text = re.sub(r"[ \t\r\f\v ]+", " ", text)
    lines = [ln.strip() for ln in text.split("\n")]
    text = "\n".join(ln for ln in lines if ln not in ("-", "**"))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


# --------------------------------------------------------------- json-ld --
def job_postings(page: str):
    for m in re.finditer(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page, re.S | re.I):
        raw = m.group(1).strip()
        for candidate in (raw, html.unescape(raw)):
            try:
                data = json.loads(candidate)
                break
            except json.JSONDecodeError:
                data = None
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, dict):
                t = x.get("@type")
                if t == "JobPosting" or (isinstance(t, list) and "JobPosting" in t):
                    yield x
                stack.extend(v for k, v in x.items() if k == "@graph")


def _name(v) -> str:
    if isinstance(v, dict):
        return v.get("name") or ""
    if isinstance(v, list):
        return ", ".join(filter(None, (_name(i) for i in v)))
    return str(v or "")


def _location(job: dict) -> str:
    locs = job.get("jobLocation") or []
    locs = locs if isinstance(locs, list) else [locs]
    out = []
    for loc in locs:
        a = (loc or {}).get("address", {}) if isinstance(loc, dict) else {}
        if isinstance(a, dict):
            parts = [a.get("addressLocality"), a.get("addressRegion"), _name(a.get("addressCountry"))]
            out.append(", ".join(p for p in parts if p))
        elif a:
            out.append(str(a))
    s = " / ".join(dict.fromkeys(o for o in out if o))
    if job.get("jobLocationType") == "TELECOMMUTE":
        s = (s + " - " if s else "") + "Remote"
    return s


def _salary(job: dict) -> str:
    b = job.get("baseSalary")
    if not isinstance(b, dict):
        return str(b or "")
    v = b.get("value", {})
    if isinstance(v, dict):
        rng = "-".join(str(v[k]) for k in ("minValue", "maxValue") if v.get(k))
        amount = rng or str(v.get("value", ""))
        unit = v.get("unitText", "")
    else:
        amount, unit = str(v), ""
    return " ".join(p for p in (amount, b.get("currency", ""), unit and f"/ {unit}") if p)


def from_jsonld(job: dict, url: str) -> str:
    fields = [
        ("Company", _name(job.get("hiringOrganization"))),
        ("Location", _location(job)),
        ("Contract", _name(job.get("employmentType"))),
        ("Salary", _salary(job)),
        ("Posted", str(job.get("datePosted", ""))[:10]),
        ("Apply before", str(job.get("validThrough", ""))[:10]),
        ("Education", _name(job.get("educationRequirements"))),
        ("Experience", _name(job.get("experienceRequirements"))),
    ]
    md = [f"# {job.get('title', 'Job offer')}", ""]
    md += [f"- **{k}:** {v}" for k, v in fields if v]
    md += [f"- **Source:** {url}", f"- **Fetched:** {dt.date.today().isoformat()}", "",
           "## Description", "", html_to_text(html.unescape(str(job.get("description", ""))))]
    for key in ("responsibilities", "qualifications", "skills"):
        if job.get(key):
            md += ["", f"## {key.title()}", "", html_to_text(html.unescape(_name(job[key])))]
    return "\n".join(md).strip() + "\n"


def page_text(page: str) -> str:
    body = re.search(r"<body[^>]*>(.*)</body>", page, re.S | re.I)
    return html_to_text(body.group(1) if body else page)


def from_page(page: str, url: str) -> str:
    title = re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
    title = html.unescape(title.group(1)).strip() if title else "Job offer"
    text = page_text(page)
    return (f"# {title}\n\n- **Source:** {url}\n- **Fetched:** {dt.date.today().isoformat()}\n"
            f"- **Extraction:** page text (no structured JobPosting data found)\n\n"
            f"## Page content\n\n{text}\n")


# ------------------------------------------------------------------ main --
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)

    target = rewrite(a.url)
    try:
        final_url, page = fetch(target)
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code} for {target} - the site blocks scripts. "
              "Ask the user to paste the offer text.", file=sys.stderr)
        return 3 if e.code in (401, 403, 429, 999) else 1
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"Network error for {target}: {e}", file=sys.stderr)
        return 1

    jobs = list(job_postings(page))
    if jobs and len(str(jobs[0].get("description", ""))) > 200:
        md = from_jsonld(jobs[0], a.url)
        if len(str(jobs[0].get("description", ""))) < 1500:
            # some sites only put a teaser in JSON-LD: keep the full page text too
            md += "\n## Full page content\n\n" + page_text(page) + "\n"
    else:
        md = from_page(page, a.url)

    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(md, encoding="utf-8")
        print(f"saved {a.out} ({len(md)} chars, {'JSON-LD' if jobs else 'page text'})")
    else:
        print(md)

    body = md.split("\n## ", 1)[-1].lower()
    if len(body) < 400 or any(h in body[:3000] for h in BLOCKED_HINTS):
        print("WARNING: content looks empty or blocked (login wall / captcha / JS-only page). "
              "Ask the user to paste the offer text.", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
