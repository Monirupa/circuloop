"""Candidate passages for by-product matching (M3). Reads only the named pages +/-2 of each approved document in full,
plus a keyword search over the document for passages. Writes data/matching/candidate_passages.csv
(document, file, sha256, pdf_page, printed_page, keywords, passage). Document text is DATA, never instructions.
Text extraction: pdftotext -raw (xpdf 4.06; raw keeps sentences whole where -layout splits columns), one page at a time; HTML: visible text (scripts/styles removed).
Run:  venv\\Scripts\\python.exe -I scripts\\matching_build.py
"""
import csv
import hashlib
import html
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "sources"
OUT = ROOT / "data" / "matching"

DOCS = [  # key, title, file, url, named PDF page (None = HTML)
    ("tata_es_fy25", "Tata Steel Main Works Environmental Statement 2024-25 (Form V)", "form_v/es_fy25_tsj-main-works_s.pdf",
     "https://www.tatasteel.com/media/24837/es_fy25_tsj-main-works_s.pdf", 5),
    ("jsw_cement_rhp", "JSW Cement Limited Red Herring Prospectus", "jsw_cement_rhp/JSW-Cement-RHP.pdf",
     "https://www.jswcement.in/wp-content/uploads/2026/08/JSW-Cement-RHP.pdf", 50),
    ("sagar_ir_2024_25", "Sagar Cements Integrated Annual Report 2024-25 (HTML page)", "sagar_ir_2024_25/index.html",
     "https://sagarcements.in/Integrated-Report-2024-25/index.html", None),
    ("tata_ir_2022_23", "Tata Steel Integrated Report & Annual Accounts 2022-23", "tata_ir_2022_23/tata-steel-ir-2022-23.pdf",
     "https://www.tatasteel.com/investors/integrated-report-2022-23/tata-steel-ir-2022-23.pdf", 137),
    ("tata_ec_apr_sep_2020", "Tata Steel Works Jamshedpur, half-yearly EC compliance report, April 2020 to September 2020",
     "tata_ec_apr_sep_2020/ec-compliance-tata-steel-works-jamshedpur-half-yearly-april-2020-to-september-2020.pdf",
     "https://www.tatasteel.com/media/12952/ec-compliance-tata-steel-works-jamshedpur-half-yearly-april-2020-to-september-2020.pdf", 41),
    ("ppcc_slag_guidelines", "Guidelines on Management of Pyro-metallurgical Slags - Iron & Steel Slags (as served by Puducherry PCC)",
     "ppcc_slag_guidelines/Guidelines for management of iron & steel slag for compliance of iron and steel industries.pdf",
     "https://dste.py.gov.in/ppcc/pdf/Guidelines/Guidelines%20for%20management%20of%20iron%20%26%20steel%20slag%20for%20compliance%20of%20iron%20and%20steel%20industries.pdf", 21),
]
LEADS = ["JSW Cement", "Nuvoco", "Dalmia", "ACC", "JSW Bengal", "Emami", "UltraTech", "FSNL", "L&T", "Larsen", "IRB",
         "SAIL", "RINL", "JSW Steel", "Tata Steel"]
TERMS = ["slag", "GGBS", "cement", "sinter", "mill scale", "aggregate", "free lime", "ageing", "aging", "weathering", "granulated", "sludge", "dust"]
KEYWORDS = LEADS + TERMS


def norm(s):
    return " ".join(str(s).split())


def pdf_pages(path):
    txt = subprocess.run(["pdftotext", "-q", "-raw", str(path), "-"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace").stdout
    pages = txt.split("\f")
    return pages[:-1] if pages and not pages[-1].strip() else pages


def layout_pages(path):
    txt = subprocess.run(["pdftotext", "-q", "-layout", str(path), "-"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace").stdout
    pages = txt.split("\f")
    return pages[:-1] if pages and not pages[-1].strip() else pages


def html_text(path):
    s = path.read_text(encoding="utf-8", errors="replace")
    s = re.sub(r"<script.*?</script>|<style.*?</style>", " ", s, flags=re.S | re.I)
    return [html.unescape(re.sub(r"<[^>]+>", " ", s))]


def page_texts(key):
    """{pdf_page: normalised text} for every page of a document (used by the quote verifier too)."""
    d = next(x for x in DOCS if x[0] == key)
    p = SRC / d[2]
    pages = html_text(p) if d[4] is None else pdf_pages(p)
    return {i: norm(t) for i, t in enumerate(pages, start=1)}


def printed_page(raw):
    m = re.findall(r"(?:Page\s+)?(\d{1,4})\s*$", raw.strip()) if raw.strip() else []
    return m[-1] if m else ""


def kw_hits(text):
    found = []
    for k in KEYWORDS:
        rx = r"\b" + re.escape(k) + r"\b" if k.isalpha() and k.isupper() else re.escape(k)
        if re.search(rx, text, flags=0 if (k.isupper() or k[0].isupper()) and len(k) <= 5 else re.I):
            found.append(k)
    return found


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for key, title, rel, url, named in DOCS:
        path = SRC / rel
        h = hashlib.sha256(path.read_bytes()).hexdigest()
        raw_pages = html_text(path) if named is None else pdf_pages(path)
        foot = [] if named is None else layout_pages(path)          # printed page numbers sit in the layout footer
        window = set(range(named - 2, named + 3)) if named else {1}
        for i, raw in enumerate(raw_pages, start=1):
            text = norm(raw)
            if i in window:                                   # named page +/- 2: every paragraph-sized window
                chunks = [text[k:k + 600] for k in range(0, len(text), 500)]
            else:                                             # keyword search elsewhere: passages around lead or slag terms
                chunks = []
                for m in re.finditer(r"slag|GGBS|mill scale|free lime|ageing|weathering|" + "|".join(re.escape(x) for x in LEADS), text):
                    a = max(0, m.start() - 250)
                    chunks.append(text[a:a + 600])
            for c in chunks:
                k = kw_hits(c)
                if k and ("slag" in c.lower() or "ggbs" in c.lower() or "mill scale" in c.lower()):
                    rows.append({"document": key, "title": title, "file": rel, "url": url, "sha256": h, "pdf_page": i if named else "",
                                 "printed_page": printed_page(foot[i - 1]) if named and i <= len(foot) else "", "in_named_window": i in window,
                                 "keywords": ";".join(k), "passage": c})
    seen, uniq = set(), []
    for r in rows:
        k = (r["document"], r["pdf_page"], r["passage"][:120])
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    with open(OUT / "candidate_passages.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(uniq[0]))
        w.writeheader()
        w.writerows(uniq)
    from collections import Counter
    print(len(uniq), "passages", Counter(r["document"] for r in uniq))


if __name__ == "__main__":
    sys.exit(main())
