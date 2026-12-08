"""Extract the annual production table (hot metal, crude steel) from the half-yearly EC compliance reports.

The reports answer the EC condition "No further expansion or modifications ..." with "The detail of
production of various products for last five years are as follows:" and a table:
    Product | Unit | Capacity granted in EC | <year columns> ;  rows Hot Metal (MTPA), Crude Steel.
Year columns are printed as "2016-17" or "FY'18"; FY'YY is read as the financial year ending March 20YY
(FY'18 = 2017-18). A column marked "(Till ...)" is a part year and is kept with that flag.
Every printing in every report is one row, so differences between reports stay visible.
Reports without the table are listed with status NOT_IN_REPORT. Nothing is estimated.

Run from the project folder:
    .\\venv\\Scripts\\python.exe -I scripts\\extract_production_eccr.py data\\sources\\form_v data\\eccr_production_extracted.csv
"""
import csv
import hashlib
import re
import subprocess
import sys

src_dir, out = sys.argv[1], sys.argv[2]
BASE = "https://www.tatasteel.com/media/"
REPORTS = [  # file, period covered by the report, URL path
    ("ec-compliance-main-works-tata-steel-jamshedpur-half-yearly-april-2021-to-september-2021.pdf", "Apr-Sep 2021",
     "14761/ec-compliance-main-works-tata-steel-jamshedpur-half-yearly-april-2021-to-september-2021.pdf"),
    ("1-ec-compliance-main-works-tata-steel-jamshedpur-half-yearly-apr-2022-to-sep-2022_r1.pdf", "Apr-Sep 2022",
     "16975/1-ec-compliance-main-works-tata-steel-jamshedpur-half-yearly-apr-2022-to-sep-2022_r1.pdf"),
    ("1-20230531_eccr_fy23h2_tsj-works.pdf", "Oct 2022-Mar 2023", "18383/1-20230531_eccr_fy23h2_tsj-works.pdf"),
    ("1-20231128_eccr_tsj-works_fy24h1.pdf", "Apr-Sep 2023", "19658/1-20231128_eccr_tsj-works_fy24h1.pdf"),
    ("1-20240530_eccr_tsj-works_fy24h2.pdf", "Oct 2023-Mar 2024", "20734/1-20240530_eccr_tsj-works_fy24h2.pdf"),
    ("eccr-tsj-works-fy25h2.pdf", "Oct 2024-Mar 2025", "23889/eccr-tsj-works-fy25h2.pdf"),
    ("eccr-tsj-works-fy26h2.pdf", "Oct 2025-Mar 2026", "25759/eccr-tsj-works-fy26h2.pdf"),
]
YEAR = re.compile(r"(20\d\d-\d\d)|FY'(\d\d)(\s*\(Till [^)]*\))?")
NUM = r"(\d+(?:\.\d+)?)"
TABLE = re.compile(r"production of various products for last five years are as follows:\s*Product Unit Capacity\s*granted\s*in\s*EC"
                   r"(?P<years>.*?)Hot Metal\s*MTPA(?P<hm>(?:\s*" + NUM + r")+)\s*Crude Steel(?P<cs>(?:\s*" + NUM + r")+)", re.S)


def fy_label(m):
    if m.group(1):
        return m.group(1), False
    yy = int(m.group(2))
    return f"20{yy - 1:02d}-{yy:02d}", bool(m.group(3))


rows, absent = [], []
for fn, period, url in REPORTS:
    path = f"{src_dir}/{fn}"
    sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
    pages = subprocess.run(["pdftotext", "-q", "-raw", path, "-"], capture_output=True, text=True).stdout.split("\f")
    found = 0
    for pno, page in enumerate(pages, start=1):
        flat = " ".join(page.split())
        for t in TABLE.finditer(flat):
            years = [fy_label(m) for m in YEAR.finditer(t.group("years"))]
            hm, cs = t.group("hm").split(), t.group("cs").split()
            if len(hm) != len(years) + 1 or len(cs) != len(years) + 1:
                sys.exit(f"{fn} p{pno}: {len(years)} year columns but {len(hm)} hot metal / {len(cs)} crude steel values")
            printed = (re.findall(r"Page ?(\d+)(?: of \d+)?", page) or [""])[-1]
            found += 1
            for item, vals in (("Hot metal production", hm), ("Crude steel production", cs)):
                for (fy, part), v in zip(years, vals[1:]):
                    rows.append(dict(fy=fy, item=item, status="PART_YEAR" if part else "AVAILABLE", quantity_mt=float(v),
                                     quantity_t=round(float(v) * 1_000_000), raw_text=v, capacity_in_ec_mtpa=vals[0],
                                     report_period=period, table_no_in_report=found, source_file=fn, source_url=BASE + url,
                                     sha256=sha, pdf_page=pno, printed_page=printed,
                                     section="EC compliance status: 'detail of production of various products for last five years'",
                                     source_type="EC compliance report (not Form V)", basis="OBSERVED",
                                     extraction="pdftotext -raw (xpdf 4.06), regex on whitespace-normalised page text",
                                     human_checked="NO",
                                     note=("printed with 1 decimal: +/-0.05 Mt" if len(v.split(".")[-1]) == 1 and "." in v
                                           else "printed with 2 decimals: +/-0.005 Mt") + "; quantity_t DERIVED"))
    if not found:
        absent.append((fn, period, sha, url))
for fn, period, sha, url in absent:
    rows.append(dict(fy="", item="production table", status="NOT_IN_REPORT", report_period=period, source_file=fn,
                     source_url=BASE + url, sha256=sha, source_type="EC compliance report (not Form V)",
                     note="the 'No further expansion' compliance status gives only the 11 MTPA capacity, no production table"))
cols = ["fy", "item", "status", "quantity_mt", "quantity_t", "raw_text", "capacity_in_ec_mtpa", "report_period",
        "table_no_in_report", "source_file", "source_url", "sha256", "pdf_page", "printed_page", "section", "source_type",
        "basis", "extraction", "human_checked", "note"]
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols, restval="")
    w.writeheader()
    w.writerows(rows)
print(len(rows), "rows;", len(absent), "reports without the table:", [a[1] for a in absent])
