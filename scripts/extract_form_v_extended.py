"""Extract the approved Form V tables T1 (mill scale), T2 (dust and sludge), T3 (spent chemicals and residues) into the
canonical schema (step A3; plan: docs/extraction_plan_A2.md, approved 2026-12-12 for T1, T2, T3).

Values are read from the PDFs in data/sources/form_v/ by `pdftotext -table` (xpdf 4.06), one page at a time. Nothing
is retyped. Every value is TEXT-EXTRACTION ONLY until the team checks it on the rendered page
(data/form_v_visual_checks_extended.csv). Claude has not visually checked any value.

Rules (from the request and the A2 decisions):
  - each item keeps its printed name as the material, without the list number and the footnote "*" (no merging
    across the FY2024-25 category change)
  - both year columns of every statement; period = the year printed in that table's column header, as printed
    (a header that looks wrong is kept and flagged)
  - unit = as printed in the table header ("Tonnes", "tonnes", "Tons"); not converted here
  - "-" is not a value: it is not extracted, and is listed in the visual-check file as printed
  - one file per statement (the same files as Phase 1); the second copies of four statements are parsed only to
    compare, never written as facts (so no value is counted twice)
Canonical rows: PART-D items and PART-E "(a) From Process" = generated (direction out, process_id "Main Steel Works",
the name printed in every page footer); PART-E recycled / sold / disposed = direction in at Use:Recycled / Use:Sold /
Use:Disposed (the labels of data/samples/tata_formv_as_upload.csv). Basis OBSERVED (printed values).

Run:  venv\\Scripts\\python.exe -I scripts\\extract_form_v_extended.py
Writes data/samples/tata_formv_extended.csv, data/form_v_visual_checks_extended.csv, data/form_v_extended_crosscheck.csv
"""
import csv
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "sources" / "form_v"
sys.path.insert(0, str(ROOT / "app"))
from ingest.schema import COLUMNS  # noqa: E402

# statement FY -> (file, url, PDF pages holding PART-D and PART-E)  [the files and URLs used in Phase 1]
STATEMENTS = {
    # added 2026-12-12 with approval (candidate #6); the file sits in its own download folder
    "2019-20": ("../form_v_fy2019-20/environmental-statement-form-5-tata-steel-limited-main-works-jamshedpur-yearly-april-2019-to-march-2020.pdf",
                "https://www.tatasteel.com/media/12685/environmental-statement-form-5-tata-steel-limited-main-works-jamshedpur-yearly-april-2019-to-march-2020.pdf", [8, 9]),
    "2020-21": ("ec-compliance-main-works-tata-steel-jamshedpur-half-yearly-april-2021-to-september-2021.pdf",
                "https://www.tatasteel.com/media/14761/ec-compliance-main-works-tata-steel-jamshedpur-half-yearly-april-2021-to-september-2021.pdf", [90, 91]),
    "2021-22": ("1-20230531_eccr_fy23h2_tsj-works.pdf", "https://www.tatasteel.com/media/18383/1-20230531_eccr_fy23h2_tsj-works.pdf", [103, 104]),
    "2022-23": ("1-20231128_eccr_tsj-works_fy24h1.pdf", "https://www.tatasteel.com/media/19658/1-20231128_eccr_tsj-works_fy24h1.pdf", [109, 110]),
    "2023-24": ("1-20240927_main-works-tsj_es_fy24.pdf", "https://www.tatasteel.com/media/22123/1-20240927_main-works-tsj_es_fy24.pdf", [5, 6]),
    "2024-25": ("es_fy25_tsj-main-works_s.pdf", "https://www.tatasteel.com/media/24837/es_fy25_tsj-main-works_s.pdf", [4, 5]),
    "2025-26": ("es_fy26_tsj-main-works_s.pdf", "https://www.tatasteel.com/media/26454/es_fy26_tsj-main-works_s.pdf", [4, 5]),
}
COPIES = {   # second copies: compared only
    "2021-22": ("1-ec-compliance-main-works-tata-steel-jamshedpur-half-yearly-apr-2022-to-sep-2022_r1.pdf", [90, 91]),
    "2022-23": ("1-20240530_eccr_tsj-works_fy24h2.pdf", [103, 104]),
    "2023-24": ("eccr-tsj-works-fy25h2.pdf", [91, 92]),
    "2024-25": ("eccr-tsj-works-fy26h2.pdf", [240, 241]),
}
# approved items (printed names, compared after removing numbering, "*" and extra spaces, case-insensitive)
TABLES = {
    "T1 mill scale": ["mill scale"],
    "T1+T2 mill scale and mill sludge printed together": ["mill scale & mill sludge"],
    "T2 dust and sludge": ["kiln dust", "gcp sludge", "mill sludge", "zinc dust ash", "apce dust", "bod sludge",
                           "bot sludge", "dolo & kiln dust", "process dust", "flue dust",
                           "zinc fines or dust or ash or skimming in dispersible form", "exhaust air or gas cleaning residue"],
    "T3 spent chemicals and residues": ["waste oil", "used oil", "used or spent oil", "wastes or residues containing oil",
                                        "waste grease", "tar sludge", "decanter tank tar sludge", "chrome sludge",
                                        "iron hydroxide sludge", "spent pickling liquor", "inorganic acid/mixed chemical",
                                        "iron oxide"],
}
ITEM_TABLE = {name: t for t, names in TABLES.items() for name in names}
VAL = re.compile(r"^(-|\d[\d,]*(?:\.\d+)?)$")
YEAR = re.compile(r"\((\d{4}-\d{2})\)")
NUMBERED = re.compile(r"^(\d{1,2})\.\s+(.*)$")
PROCESS = "Main Steel Works"
ROUTE = {"recycled": "Use:Recycled", "sold": "Use:Sold", "disposed": "Use:Disposed"}


def sha256(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def page_text(path, page):
    return subprocess.run(["pdftotext", "-q", "-table", "-f", str(page), "-l", str(page), str(path), "-"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def material_name(item):
    """The printed item name without its list number ("4. ") and footnote marker ("*"); the printed text keeps both."""
    return " ".join(re.sub(r"^\d{1,2}\.\s+", "", item).replace("*", "").split())


def key(name):
    n = re.sub(r"^\d{1,2}\.\s+", "", name).replace("*", "")
    return " ".join(n.split()).lower()


def parse(path, pages):
    """Rows of PART-D and PART-E as printed: item, section, measure, unit, the two year headers, the two printed values."""
    out, part, measure, sub, unit, years = [], None, None, None, None, None
    pending = None                                   # an item whose name or values continue on the next line(s)

    def flush():
        nonlocal pending
        if pending:
            vals = [t for t in pending["tokens"] if VAL.match(t)]
            words = [t for t in pending["tokens"] if not VAL.match(t)]
            pending.update(item=" ".join(words).strip(), values=vals)
            out.append(pending)
        pending = None

    for pg in pages:
        txt = page_text(path, pg)
        footer = re.findall(r"Page\s+(\d+)", txt)
        printed_page = footer[-1] if footer else ""
        for raw in txt.splitlines():
            s = " ".join(raw.split())
            if not s:
                continue
            if re.fullmatch(r"PART\s*-\s*[A-I]", s):
                flush()
                part, measure, sub = s.replace(" ", ""), ("generated" if "D" in s or "E" in s else None), None
                continue
            if part not in ("PART-D", "PART-E"):
                continue
            m = re.search(r"Total Quantity \((Tonnes|tonnes|Tons)\)|Quantity Generated \((tonnes)\)", s)
            if m:
                unit = m.group(1) or m.group(2)
            low = s.lower()
            if "from process" in low:
                flush(); sub = "(a) From Process"
            if "from pollution control" in low:
                flush(); sub = "(b) From Pollution Control Facilities"
            if part == "PART-E" and ("recycled" in low and ("re-utilized" in low or "reutilized" in low)):
                flush(); measure = "recycled"
            if part == "PART-E" and (low.startswith("sold") or "quantity sold" in low or low.startswith("(2) sold")):
                flush(); measure = "sold"
            if part == "PART-E" and ("disposed" in low):
                flush(); measure = "disposed"
            ys = YEAR.findall(s)
            if len(ys) == 2:
                flush(); years = ys
                continue
            if len(ys) == 1 and years is None:
                continue
            toks = s.split()
            numbered = NUMBERED.match(s)
            has_val = any(VAL.match(t) for t in toks)
            starts_item = numbered or (has_val and not VAL.match(toks[0]) and not s.startswith(("(", "*", "Tata Steel", "Hazardous Waste", "Name of", "During")))
            if starts_item and not numbered and pending and NUMBERED.match(pending["lines"][0]) and \
                    len([t for t in pending["tokens"] if VAL.match(t)]) < 2:
                starts_item = False                  # e.g. "dispersible form 944": the second value of a numbered item
            if starts_item:
                flush()
                pending = {"file": path.name, "pdf_page": pg, "printed_page": printed_page, "part": part, "section": sub,
                           "measure": measure, "unit": unit, "years": list(years) if years else None,
                           "tokens": toks, "lines": [s]}
            elif pending and not s.startswith(("Tata Steel", "Environmental Statement", "*", "(b)", "(c)", "Sold", "Disposed", "PART")):
                pending["tokens"] += toks
                pending["lines"].append(s)
                if not numbered and len([t for t in pending["tokens"] if VAL.match(t)]) >= 2 and not NUMBERED.match(pending["lines"][0]):
                    flush()
            else:
                flush()
        flush()
    return out


def priority_ld_sold_2019_20():
    """User decision 2026-12-12: the existing LD slag sold 2019-20 fact goes to the top of the check list as priority 1,
    because the FY2019-20 statement prints no LD slag row in its Sold table. Read from the Phase 1 sample (not retyped)."""
    with open(ROOT / "data/samples/tata_formv_as_upload.csv", newline="", encoding="utf-8") as fh:
        hit = [r for r in csv.DictReader(fh) if r["period"] == "2019-20" and r["process_id"] == "Use:Sold"
               and r["material"] == "LD (steel) slag" and r["source_doc"].endswith("FY2020-21")]
    assert len(hit) == 1, hit
    r = hit[0]
    m = re.search(r"file (\S+); printed page (\S+); printed text '([^']*)'; visual check (\S+)", r["note"])
    fname, printed_page, printed, vc = m.groups()
    path = SRC / fname
    return {"priority": "1", "statement": "FY2020-21", "file": f"form_v/{fname}", "sha256": sha256(path), "pdf_page": r["page"],
            "printed_page": printed_page, "table": "existing slag fact (Phase 1, data/kg.json)", "part": "PART-E",
            "section": "(c)(2) Total Quantity Sold", "measure": "sold", "item_as_printed": "LD Slag", "column": "previous",
            "material_in_sample": r["material"], "period_header_as_printed": r["period"], "value_as_printed": printed,
            "unit_as_printed": "tonnes", "printed_text": printed,
            "flags": "The FY2019-20 statement (form_v_fy2019-20/..., PDF p. 9, printed p. 7) prints NO LD slag row in its "
                     "'Total Quantity Sold' table; this value exists only in the FY2020-21 statement's previous-year column",
            "extracted": "already in data/kg.json (Phase 1); not part of the extended sample",
            "reason": "priority 1: check this value on the rendered FY2020-21 page and confirm the FY2019-20 Sold table has no LD row",
            "visual_check": f"pending (team); Phase 1 status: visual check {vc}"}


def main():
    facts, checks, cross = [], [], []
    for fy, (fname, url, pages) in STATEMENTS.items():
        path = (SRC / fname).resolve()
        h = sha256(path)
        fname = path.relative_to(SRC.parent).as_posix()          # e.g. form_v/<file> or form_v_fy2019-20/<file>
        src = f"Tata Steel Jamshedpur Form V FY{fy}"
        rows = parse(path, pages)
        for r in rows:
            t = ITEM_TABLE.get(key(r["item"]))
            if t is None:
                continue
            flags = []
            if r["years"] is None or len(r["values"]) != 2:
                flags.append(f"could not read two columns (values found: {r['values']})")
            if r["years"] and fy not in r["years"]:
                flags.append(f"column headers print {r['years']}, but this is the FY{fy} statement")
            if r["years"] and r["years"][0] == r["years"][1]:
                flags.append("both column headers print the same year")
            if key(r["item"]) == "bot sludge":
                flags.append("printed 'BOT Sludge'; later statements print 'BOD Sludge' (kept as printed, not merged)")
            if key(r["item"]) == "mill scale & mill sludge":
                flags.append("mill scale and mill sludge printed as one generation row; recycling is printed separately")
            if len(r["lines"]) > 1:
                flags.append("item spans several text lines")
            if r["unit"] == "Tons":
                flags.append("unit printed 'Tons' (the canonical schema rejects it as ambiguous: metric or short tons)")
            for col, (period, val) in enumerate(zip(r["years"] or [None, None], (r["values"] + [None, None])[:2])):
                column = "previous" if col == 0 else "current"
                printed = " | ".join(r["lines"])
                base = {"statement": f"FY{fy}", "file": fname, "sha256": h, "pdf_page": r["pdf_page"], "printed_page": r["printed_page"],
                        "table": t, "part": r["part"], "section": r["section"], "measure": r["measure"], "item_as_printed": r["item"],
                        "column": column, "material_in_sample": material_name(r["item"]), "period_header_as_printed": period, "value_as_printed": val,
                        "unit_as_printed": r["unit"], "printed_text": printed, "flags": "; ".join(flags)}
                if val is None or val == "-" or period is None:
                    checks.append({**base, "extracted": "no", "reason": "printed '-' (not a value)" if val == "-" else "not read",
                                   "visual_check": "pending (team)"})
                    continue
                q = float(val.replace(",", ""))
                d = "out" if r["measure"] == "generated" else "in"
                pid = PROCESS if d == "out" else ROUTE[r["measure"]]
                note = (f"statement FY{fy} ({column}-year column); table {t}; {r['part']} {r['section'] or ''} {r['measure']}; "
                        f"file {fname}; SHA-256 {h}; url {url}; PDF page {r['pdf_page']}; printed page {r['printed_page']}; "
                        f"printed text '{printed}'; value as printed '{val}'; unit as printed '{r['unit']}'; "
                        f"TEXT EXTRACTION ONLY (pdftotext -table), visual check pending" + (f"; FLAGS: {'; '.join(flags)}" if flags else ""))
                facts.append({"period": period, "process_id": pid, "material": material_name(r["item"]), "direction": d, "quantity": q,
                              "unit": r["unit"], "basis": "OBSERVED", "source_doc": src, "page": r["pdf_page"], "note": note})
                checks.append({**base, "extracted": "yes", "reason": "", "visual_check": "pending (team)"})
        # cross-check against the second copy of the same statement
        if fy in COPIES:
            cf, cp = COPIES[fy]
            other = {(key(r["item"]), r["measure"], tuple(r["years"] or ()), tuple(r["values"])) for r in parse(SRC / cf, cp)
                     if key(r["item"]) in ITEM_TABLE}
            mine = {(key(r["item"]), r["measure"], tuple(r["years"] or ()), tuple(r["values"])) for r in rows if key(r["item"]) in ITEM_TABLE}
            cross.append({"statement": f"FY{fy}", "file": fname, "copy": cf, "rows_in_file": len(mine), "rows_in_copy": len(other),
                          "identical": mine == other, "only_in_file": sorted(mine - other), "only_in_copy": sorted(other - mine)})
    with open(ROOT / "data/samples/tata_formv_extended.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(facts)
    checks = [priority_ld_sold_2019_20()] + [{"priority": "", **c} for c in checks]
    fields = list(checks[1])
    with open(ROOT / "data/form_v_visual_checks_extended.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(checks)
    with open(ROOT / "data/form_v_extended_crosscheck.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(cross[0]))
        w.writeheader()
        w.writerows(cross)
    print(f"{len(facts)} facts; {len(checks)} visual-check rows ({sum(c['extracted'] == 'no' for c in checks)} not extracted)")
    for c in cross:
        print("copy check", c["statement"], "identical" if c["identical"] else f"DIFFERENT: only in file {c['only_in_file']} | only in copy {c['only_in_copy']}")


if __name__ == "__main__":
    main()
