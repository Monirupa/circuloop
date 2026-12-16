"""Verify the evidence behind the Potential buyers page: every quote and context quote in data/matching/buyer_records.csv
and buyer_requirements.csv appears on the page it cites (same text extraction as scripts/matching_build.py), has at most
25 words, and every source file on disk has the recorded SHA-256. Source files are in data/sources/ (git-ignored); a
source that is not on this computer is listed as NOT CHECKED, and with --strict that counts as a failure.
Run:  venv\\Scripts\\python.exe -I scripts\\verify_buyer_quotes.py [--strict]
"""
import csv
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import matching_build as B  # noqa: E402

M = ROOT / "data" / "matching"


def rows(name):
    with open(M / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main():
    errors, absent, texts, checked = [], [], {}, 0
    for s in rows("buyer_sources.csv"):
        p = B.SRC / s["file"]
        if not p.exists():
            absent.append(s["source_id"])
            continue
        if hashlib.sha256(p.read_bytes()).hexdigest() != s["sha256"]:
            errors.append(f"{s['source_id']}: SHA-256 differs from the file on disk")
        pages = B.html_text(p) if p.suffix == ".html" else B.pdf_pages(p)
        texts[s["source_id"]] = {i: B.norm(t) for i, t in enumerate(pages, start=1)}
    known = set(texts) | set(absent)
    for name in ("buyer_records.csv", "buyer_requirements.csv"):
        for i, r in enumerate(rows(name), start=2):
            where = f"{name} line {i}"
            if r["source_id"] not in known:
                errors.append(f"{where}: unknown source {r['source_id']!r}")
            for k in ("quote", "context_quote"):
                if len(r[k].split()) > 25:
                    errors.append(f"{where}: {k} has more than 25 words")
                if r[k] and r["source_id"] in texts:
                    checked += 1
                    if B.norm(r[k]) not in texts[r["source_id"]].get(int(r["pdf_page"] or 1), ""):
                        errors.append(f"{where}: {k} not found on page {r['pdf_page'] or '(HTML)'}: {r[k]!r}")
    for e in errors:
        print("FAIL", e)
    if absent:
        print("NOT CHECKED (file not on this computer):", ", ".join(absent))
    print(f"{checked} quotes checked, {len(errors)} failures, {len(absent)} sources absent")
    return 1 if errors or (absent and "--strict" in sys.argv) else 0


if __name__ == "__main__":
    sys.exit(main())
