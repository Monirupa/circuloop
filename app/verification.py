"""Team verification: item keys, the confirmation rule and status lookup (Phase 8B).

Rule (fixed 2026-12-13, before any confirmation exists):
  - one team member's "match" marks an item CONFIRMED;
  - any "mismatch" marks it DISPUTED, whatever the other results say;
  - "unreadable" (or no result) leaves it unconfirmed.

Items come from docs/verification/pack.csv (scripts/build_verification_pack.py). Returned results are imported into
data/team_confirmations.csv (scripts/import_confirmations.py). A fact in an upload is linked to an item by
(file name, PDF page, column, value as printed), read from the fact's note; a pathway record by its pathway_id.
If data/team_confirmations.csv does not exist, or has no row for an item, nothing changes anywhere.
data/kg.json is never written.
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / "docs" / "verification" / "pack.csv"
CONFIRMATIONS = ROOT / "data" / "team_confirmations.csv"
RESULTS = ("match", "mismatch", "unreadable")


def norm_value(v):
    return re.sub(r"\s+", " ", str(v or "")).strip()


def fact_key(file, pdf_page, column, value):
    return (Path(str(file or "")).name.lower(), str(pdf_page or "").strip(), str(column or "").strip().lower(), norm_value(value))


def key_from_note(note, page):
    """Key of an uploaded fact from its note (formats of the committed samples) and its page column; None if absent."""
    n = note or ""
    f = re.search(r"\bfile ([^;]+\.pdf)", n)
    if not f:
        return None
    col = re.search(r"\((current|previous)-year column\)", n)
    val = re.search(r"value as printed '([^']*)'", n) or re.search(r"printed text '([^']*)'", n)
    if not val:
        return None
    return fact_key(f.group(1), page, col.group(1) if col else "", val.group(1))


def aggregate(rows):
    """Per item: status by the fixed rule, and who / when (from the rows that decide it)."""
    by = {}
    for r in rows:
        by.setdefault(r["item_id"], []).append(r)
    out = {}
    for item, rs in by.items():
        mism = [r for r in rs if r["result"] == "mismatch"]
        match = [r for r in rs if r["result"] == "match"]
        if mism:
            st, deciding = "DISPUTED", mism
        elif match:
            st, deciding = "CONFIRMED", match
        else:
            st, deciding = "UNCONFIRMED", rs
        out[item] = {"status": st, "by": "; ".join(sorted({r["checker"] for r in deciding if r["checker"]})),
                     "date": max((r["date"] for r in deciding if r["date"]), default=""),
                     "results": len(rs)}
    return out


def _read(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


_cache = {}


def load():
    """{"facts": {fact_key: rec}, "pathways": {pathway_id: rec}} or None when there is no confirmations file."""
    if not CONFIRMATIONS.exists() or not PACK.exists():
        return None
    stamp = (CONFIRMATIONS.stat().st_mtime_ns, PACK.stat().st_mtime_ns)
    if _cache.get("stamp") == stamp:
        return _cache["data"]
    rows = [r for r in _read(CONFIRMATIONS) if r.get("result") in RESULTS]
    agg = aggregate(rows)
    facts, paths = {}, {}
    for it in _read(PACK):
        rec = agg.get(it["item_id"])
        if rec is None:
            continue
        rec = {**rec, "item_id": it["item_id"]}
        if it["kind"] == "pathway record":
            paths[it["match_key_pathway"]] = rec
        else:
            facts[fact_key(it["match_key_file"], it["pdf_page"], it["match_key_column"], it["match_key_value"])] = rec
    data = {"facts": facts, "pathways": paths}
    _cache.update(stamp=stamp, data=data)
    return data


def fact_status(note, page):
    d = load()
    if d is None:
        return None
    k = key_from_note(note, page)
    return d["facts"].get(k) if k else None


def pathway_status(pathway_id):
    d = load()
    return None if d is None else d["pathways"].get(pathway_id)
