"""Main Works water rows from Form V PART-B (W1). Text extraction only; every value goes on the visual-check list.

For each Main Works statement FY2019-20 to FY2024-25 (files and URLs as in scripts/extract_form_v_extended.py) this
reads PART-B "WATER & RAW MATERIAL CONSUMPTION" with `pdftotext -layout` and writes, with the extended sample's schema:
  i)  water consumption in m3/day by printed category (older layout: "Industrial Consumption (inside Works as Makeup
      water)" and "Domestic Consumption (Inside Works as drinking water)", previous- and current-year columns; newer
      layout: "Process & Cooling" and "Domestic Consumption", one figure with no year printed beside it), and
  ii) "Process water consumption/unit of product output" for Crude Steel in m3/tcs, previous- and current-year columns.
Units are kept as printed (m3/day, m3/tcs); nothing is converted. A statement whose PART-B has no water row is reported.

Run: venv\\Scripts\\python.exe -I scripts\\extract_form_v_water.py
Writes data/samples/tata_formv_water.csv and data/form_v_visual_checks_water.csv.
"""
import csv
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from extract_form_v_extended import STATEMENTS  # noqa: E402  (statement FY -> (file, url, PART-D/E pages))

SRC = ROOT / "data" / "sources" / "form_v"
FYS = ["2019-20", "2020-21", "2021-22", "2022-23", "2023-24", "2024-25"]
COLS = ["period", "process_id", "material", "direction", "quantity", "unit", "basis", "source_doc", "page", "note"]
VC_COLS = ["statement", "file", "sha256", "pdf_page", "printed_page", "item_as_printed", "column", "period_header_as_printed",
           "value_as_printed", "unit_as_printed", "printed_text", "interpretation", "visual_check"]
# two integers at the end of a line (in the older layout the first pair shares a line with the "Domestic" label)
TWO_INT = re.compile(r"(?<![\d.,])(\d[\d,]*\d)\s+(\d[\d,]*\d)\s*$")
TWO_DEC = re.compile(r"^\s*(\d+\.\d+)\s+(\d+\.\d+)\s*$")
YEAR = re.compile(r"\((\d{4}-\d{2})\)")


def page_text(path, p):
    return subprocess.run(["pdftotext", "-q", "-layout", "-f", str(p), "-l", str(p), str(path), "-"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def part_b(path, first_de_page):
    """(pdf page, printed page, lines of PART-B up to raw materials) searching the 5 pages before PART-D."""
    for p in range(max(1, first_de_page - 5), first_de_page + 1):
        t = page_text(path, p)
        if "PART-B" in t and "WATER" in t.upper():
            lines = t[t.index("PART-B"):].splitlines()
            stop = next((i for i, l in enumerate(lines) if l.strip().startswith("ii)")), len(lines))
            pp = re.findall(r"Page\s+(\d+)\s*$", t, flags=re.M)
            return p, (pp[-1] if pp else ""), lines[:stop]
    return None, None, None


def main():
    rows, checks, report = [], [], []
    for fy in FYS:
        fname, url, pages = STATEMENTS[fy]
        path = (SRC / fname).resolve()
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        rel = str(path.relative_to(ROOT / "data" / "sources")).replace("\\", "/")
        p, pp, L = part_b(path, pages[0])
        if L is None:
            report.append(f"FY{fy}: no PART-B water block found on PDF pages {max(1, pages[0] - 5)}-{pages[0]}")
            continue
        text = "\n".join(L)
        years = YEAR.findall(text)
        found = 0

        def add(period, material, value, unit, column, header, printed, interp):
            nonlocal found
            found += 1
            note = (f"statement FY{fy} ({column}-year column); PART-B WATER & RAW MATERIAL CONSUMPTION; file {rel}; SHA-256 {sha}; url {url}; "
                    f"PDF page {p}; printed page {pp}; printed text '{printed.strip()}'; value as printed '{value}'; unit as printed '{unit}'; "
                    f"{interp + '; ' if interp else ''}TEXT EXTRACTION ONLY (pdftotext -layout), visual check pending")
            rows.append({"period": period, "process_id": "Main Steel Works", "material": material, "direction": "in",
                         "quantity": value.replace(",", ""), "unit": unit, "basis": "OBSERVED",
                         "source_doc": f"Tata Steel Jamshedpur Form V FY{fy}", "page": p, "note": note})
            checks.append({"statement": f"FY{fy}", "file": rel, "sha256": sha, "pdf_page": p, "printed_page": pp, "item_as_printed": material,
                           "column": column, "period_header_as_printed": header, "value_as_printed": value, "unit_as_printed": unit,
                           "printed_text": printed.strip(), "interpretation": interp, "visual_check": "pending (team)"})

        if "Industrial Consumption" in text:                      # older layout: two columns, values one line below labels
            ints = [m for m in (TWO_INT.search(l) for l in L) if m]
            labels = ["Industrial Consumption (inside Works as Makeup water)", "Domestic Consumption (Inside Works as drinking water)"]
            if len(ints) >= 2 and len(years) >= 2:
                for lab, m in zip(labels, ints[:2]):
                    for col, yr, v in (("previous", years[0], m.group(1)), ("current", years[1], m.group(2))):
                        add(yr, lab, v, "m3/day", col, yr, m.group(0),
                            "values paired with labels by line order: in the text layout the first number pair shares a line with the Domestic label (check on the page)")
        else:                                                      # newer layout: one figure per category, no year printed
            for lab in ("Process & Cooling", "Domestic Consumption"):
                m = re.search(re.escape(lab) + r"\s*:\s*([\d,]+)", text)
                if m:
                    add(fy, lab, m.group(1), "m3/day", "current", "", m.group(0),
                        "no year printed beside this figure; period taken from the statement year (check on the page)")
        dec = [m for m in (TWO_DEC.match(l) for l in L) if m]
        if dec and len(years) >= 2:
            lab = "Process water consumption/unit of product output (Crude Steel)"
            yrs = years[-2:]
            for col, yr, v in (("previous", yrs[0], dec[0].group(1)), ("current", yrs[1], dec[0].group(2))):
                add(yr, lab, v, "m3/tcs", col, yr, dec[0].group(0), "")
        report.append(f"FY{fy}: {found} water rows (PDF page {p}, printed page {pp}; years in the block: {', '.join(years) or 'none'})")
        if not found:
            report.append(f"FY{fy}: PART-B found but it prints no water row that could be read")
    with open(ROOT / "data" / "samples" / "tata_formv_water.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    with open(ROOT / "data" / "form_v_visual_checks_water.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=VC_COLS); w.writeheader(); w.writerows(checks)
    print("\n".join(report)); print(f"{len(rows)} rows written")


if __name__ == "__main__":
    main()
