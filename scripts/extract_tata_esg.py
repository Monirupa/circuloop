"""Company-level water and solid waste from the Tata Steel Integrated Report 2024-25 ESG Factsheet (W2).

Reads only the row group "Tata Steel Limited@a" (footnote @a: TS Jamshedpur, TS Kalinganagar for all years, TS Meramandali
merged in FY2021-22, TS Gamharia merged in FY2023-24) in the water table (PDF page 4) and the waste table (PDF page 5),
with `pdftotext -table`. NINL, Netherlands, UK and Thailand rows are ignored. Each number is assigned to the year whose
header label (FY2020-21 ... FY2024-25) is nearest in character position; the mapping is printed for every row.
Units are kept as printed. "Million m3" is not an accepted upload unit, so each such row gets a second DERIVED row in m3
(x 1,000,000, stated in its note). "Thousand Tonnes" is accepted by the upload (it converts it itself): no extra row.
Every row is company level, NOT Main Works; the scope note says so. Text extraction only: visual check pending.

Run: venv\\Scripts\\python.exe -I scripts\\extract_tata_esg.py
Writes data/samples/tata_company_esg.csv and data/esg_visual_checks.csv.
"""
import csv
import hashlib
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL = "tata_ir_2024_25_esg/Tata-Steel-IR-2024-25-ESG-Factsheet-140725.pdf"
PDF = ROOT / "data" / "sources" / REL
URL = "https://www.tatasteel.com/investors/integrated-report-2024-25/pdf/Tata-Steel-IR-2024-25-ESG-Factsheet-140725.pdf"
DOC = "Tata Steel Integrated Report 2024-25, ESG Factsheet"
SCOPE = ("Tata Steel Limited, company level (not Main Works); factsheet row group 'Tata Steel Limited@a' = TS Jamshedpur, "
         "TS Kalinganagar for all years reported, TS Meramandali merged in FY2021-22, TS Gamharia merged in FY2023-24 (footnote @a)")
PROC = "Tata Steel Limited (company level)"
# (PDF page, printed label start, material as printed, process id, direction)
ROWS = [(4, "Fresh water consumption", "Fresh water consumption", PROC, "in"),
        (4, "Effluent discharge volume", "Effluent discharge volume", PROC, "out"),
        (5, "Solid waste generated", "Solid waste generated", PROC, "out"),
        (5, "Solid waste utilised", "Solid waste utilised", "Solid waste utilised (company level)", "in"),
        (5, "Solid waste sent to landfill", "Solid waste sent to landfill / incineration", "Landfill or incineration (company level)", "in")]
COLS = ["period", "process_id", "material", "direction", "quantity", "unit", "basis", "source_doc", "page", "note"]
VC_COLS = ["item", "file", "sha256", "pdf_page", "printed_page", "row_label", "year_header", "value_as_printed", "unit_as_printed",
           "printed_text", "visual_check"]
NUM = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(#?)")


def table(p):
    return subprocess.run(["pdftotext", "-q", "-table", "-f", str(p), "-l", str(p), str(PDF), "-"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.splitlines()


def _nonblank(lines):
    return [l for l in lines if l.strip()]


def main():
    sha = hashlib.sha256(PDF.read_bytes()).hexdigest()
    rows, checks, report = [], [], []
    pages = {p: _nonblank(table(p)) for p in (4, 5)}
    for page, start, material, proc, direction in ROWS:
        L = pages[page]
        head = next(l for l in L if "UOM" in l and "FY2020-21" in l)
        centers = [(m.group(0), (m.start() + m.end()) / 2) for m in re.finditer(r"FY\d{4}-\d{2}", head)]
        grp = next(i for i, l in enumerate(L) if l.strip().startswith("Tata Steel Limited@a") and
                   any(x.strip().startswith(start) for x in L[i + 1:i + 6]))
        line = next(l for l in L[grp + 1:grp + 6] if l.strip().startswith(start))
        unit_m = re.search(r"(Million m3|Thousand Tonnes)", line)
        unit = unit_m.group(1)
        vals = [m for m in NUM.finditer(line) if m.start() > unit_m.end()]
        printed = " ".join(line.split())
        foot = [l for l in L if re.search(r"\b1[01]\d\s*(--\s*1[01]\d)?\s*$", l.strip()) and len(l.strip()) < 15]
        pp = foot[-1].strip() if foot else "not printed on this page"
        mapping = []
        for m in vals:
            c = (m.start() + m.end()) / 2
            fy = min(centers, key=lambda h: abs(h[1] - c))[0]
            mapping.append(f"{m.group(1)}{m.group(2)}->{fy}")
            v = m.group(1)
            period = fy[2:]                                   # "FY2020-21" -> "2020-21"
            assured = "; marked # (KPI assured by Price Waterhouse & Co Chartered Accountants LLP, per the page footnote)" if m.group(2) else ""
            base = (f"{SCOPE}; {DOC}; file {REL}; SHA-256 {sha}; url {URL}; PDF page {page}; printed page {pp}; row '{start}' under "
                    f"'Tata Steel Limited@a'; column header {fy} (assigned by character position, see the visual-check list); "
                    f"printed text '{printed}'; value as printed '{v}{m.group(2)}'; unit as printed '{unit}'{assured}; "
                    f"TEXT EXTRACTION ONLY (pdftotext -table), visual check pending")
            rows.append({"period": period, "process_id": proc, "material": material, "direction": direction, "quantity": v.replace(",", ""),
                         "unit": unit, "basis": "OBSERVED", "source_doc": DOC, "page": page, "note": base})
            if unit == "Million m3":                          # the upload accepts no "Million m3": a second, DERIVED row in m3
                q = round(float(v.replace(",", "")) * 1_000_000)
                rows.append({"period": period, "process_id": proc, "material": material, "direction": direction, "quantity": q, "unit": "m3",
                             "basis": "DERIVED", "source_doc": DOC, "page": page,
                             "note": base.replace("TEXT EXTRACTION ONLY", f"DERIVED: {v} Million m3 x 1,000,000 = {q:,} m3 (unit conversion only); TEXT EXTRACTION ONLY")})
            checks.append({"item": f"{material} {fy}", "file": REL, "sha256": sha, "pdf_page": page, "printed_page": pp, "row_label": start,
                           "year_header": fy, "value_as_printed": v + m.group(2), "unit_as_printed": unit, "printed_text": printed,
                           "visual_check": "pending (team)"})
        report.append(f"PDF p{page} {start} [{unit}]: " + ", ".join(mapping) + ("" if len(vals) == 5 else f"  ({len(vals)} values, expected 5)"))
    with open(ROOT / "data" / "samples" / "tata_company_esg.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    with open(ROOT / "data" / "esg_visual_checks.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=VC_COLS); w.writeheader(); w.writerows(checks)
    print("header columns:", [h for h, _ in centers])
    print("\n".join(report)); print(f"{len(rows)} rows written ({len(checks)} printed values)")


if __name__ == "__main__":
    main()
