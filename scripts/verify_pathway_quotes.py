"""Verify the matching evidence (M3): every quote in data/matching/pathways.csv, specs.csv and material_pathway_rules.csv
appears in the page text it cites (after whitespace normalisation; text from pdftotext -raw or the HTML's visible text,
as in scripts/matching_build.py) and is at most 25 words; CONFIRMED_PATHWAY and PROCESSING_PARTNER records carry quote,
document, URL, PDF page and printed page (blank only for an HTML source, which has no pages), retrieval date and a SHA-256
equal to the file on disk. Exits 1 on any failure (the build fails).
Run:  venv\\Scripts\\python.exe -I scripts\\verify_pathway_quotes.py
"""
import csv
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import matching_build as B  # noqa: E402

M = ROOT / "data" / "matching"
CLASSES = {"CONFIRMED_PATHWAY", "PROCESSING_PARTNER", "POTENTIAL_RECIPIENT", "UNVERIFIED_LEAD"}


def rows(name):
    with open(M / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main():
    by_title = {d[1]: d for d in B.DOCS}
    texts, errors = {}, []

    def page_text(title, pdf_page):
        d = by_title.get(title)
        if d is None:
            return None
        texts.setdefault(d[0], B.page_texts(d[0]))
        return texts[d[0]].get(int(pdf_page) if str(pdf_page).strip() else 1)

    def check_quote(where, title, pdf_page, quote):
        if not quote:
            return
        if len(quote.split()) > 25:
            errors.append(f"{where}: quote has {len(quote.split())} words (> 25)")
        t = page_text(title, pdf_page)
        if t is None or B.norm(quote) not in t:
            errors.append(f"{where}: quote not found on {title!r} page {pdf_page or '(HTML)'}")

    for r in rows("pathways.csv"):
        w = f"pathways {r['pathway_id']}"
        if r["evidence_class"] not in CLASSES:
            errors.append(f"{w}: evidence class {r['evidence_class']!r}")
        if r["evidence_class"] in ("CONFIRMED_PATHWAY", "PROCESSING_PARTNER"):
            html = by_title.get(r["document"], (None,) * 5)[4] is None
            for k in ("quote", "document", "url", "retrieved_on", "sha256") + (() if html else ("pdf_page", "printed_page")):
                if not r[k]:
                    errors.append(f"{w}: missing {k}")
            d = by_title.get(r["document"])
            if d and hashlib.sha256((B.SRC / d[2]).read_bytes()).hexdigest() != r["sha256"]:
                errors.append(f"{w}: SHA-256 differs from the file on disk")
        if r["evidence_class"] == "POTENTIAL_RECIPIENT" and not (r["document"] and r["url"]):
            errors.append(f"{w}: POTENTIAL_RECIPIENT needs the cited source of its relevance")
        if r["evidence_class"] == "UNVERIFIED_LEAD" and "not found in documents read" not in r["note"]:
            errors.append(f"{w}: lead without 'not found in documents read'")
        check_quote(w, r["document"], r["pdf_page"], r["quote"])
        check_quote(w + " context_quote", r["document"], r["pdf_page"], r.get("context_quote", ""))
    for name in ("specs.csv", "material_pathway_rules.csv"):
        for i, r in enumerate(rows(name), start=2):
            check_quote(f"{name} line {i}", r["source"], r["pdf_page"], r["quote"])
    for e in errors:
        print("FAIL", e)
    print("verified" if not errors else f"{len(errors)} failures")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
