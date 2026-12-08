"""Extract production figures (crude steel; hot metal / pig iron if printed) from the Form V statements.

Reads PART-A (iii) "Production Capacity" of each Main Works statement in data/sources/form_v with
pdftotext (xpdf) and writes data/form_v_production_extracted.csv with the same provenance fields as
the slag extraction. A year with no printed production figure gets a MISSING row; nothing is estimated.

Run from the project folder:
    .\\venv\\Scripts\\python.exe -I scripts\\extract_production.py data\\sources\\form_v data\\form_v_production_extracted.csv
"""
import csv
import hashlib
import re
import subprocess
import sys

src_dir, out = sys.argv[1], sys.argv[2]
# file, statement FY, url, PDF pages holding PART-A and PART-B, where the Form V sits in the file
STATEMENTS = [
    ("ec-compliance-main-works-tata-steel-jamshedpur-half-yearly-april-2021-to-september-2021.pdf", "2020-21",
     "https://www.tatasteel.com/media/14761/ec-compliance-main-works-tata-steel-jamshedpur-half-yearly-april-2021-to-september-2021.pdf",
     range(85, 87), "annexure in EC compliance report Apr-Sep 2021"),
    ("1-20230531_eccr_fy23h2_tsj-works.pdf", "2021-22", "https://www.tatasteel.com/media/18383/1-20230531_eccr_fy23h2_tsj-works.pdf",
     range(99, 101), "annexure in EC compliance report Oct 2022-Mar 2023"),
    ("1-20231128_eccr_tsj-works_fy24h1.pdf", "2022-23", "https://www.tatasteel.com/media/19658/1-20231128_eccr_tsj-works_fy24h1.pdf",
     range(107, 109), "annexure in EC compliance report Apr-Sep 2023"),
    ("1-20240927_main-works-tsj_es_fy24.pdf", "2023-24", "https://www.tatasteel.com/media/22123/1-20240927_main-works-tsj_es_fy24.pdf",
     range(3, 5), "standalone Form V"),
    ("es_fy25_tsj-main-works_s.pdf", "2024-25", "https://www.tatasteel.com/media/24837/es_fy25_tsj-main-works_s.pdf",
     range(3, 5), "standalone Form V"),
    ("es_fy26_tsj-main-works_s.pdf", "2025-26", "https://www.tatasteel.com/media/26454/es_fy26_tsj-main-works_s.pdf",
     range(3, 5), "standalone Form V"),
]
# years in the study with no Main Works Form V among the sources
NO_STATEMENT = ["2019-20"]
CRUDE = re.compile(r"Production during (20\d\d-\d\d):?\s*(\d+(?:\.\d+)?)\s*million\s*tons?\s*crude\s*steel"
                   r"|(\d+(?:\.\d+)?)\s*million\s*tons?\s*crude\s*steel\s*Production during (20\d\d-\d\d)", re.I)
OTHER = re.compile(r"hot\s*metal|pig\s*iron", re.I)

rows = []
base = dict(column="current", section="PART-A (iii) Production Capacity", basis="OBSERVED",
            extraction="pdftotext -raw (xpdf 4.06), regex on whitespace-normalised page text", human_checked="NO")
for fn, sfy, url, pages, where in STATEMENTS:
    path = f"{src_dir}/{fn}"
    sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
    found, other_hits = None, []
    for p in pages:
        txt = subprocess.run(["pdftotext", "-q", "-raw", "-f", str(p), "-l", str(p), path, "-"], capture_output=True, text=True).stdout
        flat = " ".join(txt.split())
        printed = (re.findall(r"Page ?(\d+)", txt) or [""])[-1]
        m = CRUDE.search(flat)
        if m and not found:
            fy = m.group(1) or m.group(4)
            val = m.group(2) or m.group(3)
            found = dict(fy=fy, raw_text=m.group(0), quantity_mt=float(val), pdf_page=p, printed_page=printed)
        if OTHER.search(flat):
            other_hits.append(p)
    prov = dict(statement_fy=sfy, located=where, source_file=fn, source_url=url, sha256=sha, **base)
    if found:
        if found["fy"] != sfy:
            sys.exit(f"{fn}: production year {found['fy']} differs from statement year {sfy}")
        rows.append(dict(fy=sfy, item="Crude steel production", status="AVAILABLE", quantity_mt=found["quantity_mt"],
                         quantity_t=round(found["quantity_mt"] * 1_000_000), unit_printed="million tons",
                         raw_text=found["raw_text"], pdf_page=found["pdf_page"], printed_page=found["printed_page"],
                         note="quantity_t = printed million tons x 1,000,000 (DERIVED); printed to 2 decimals, i.e. +/-0.005 Mt", **prov))
    else:
        rows.append(dict(fy=sfy, item="Crude steel production", status="MISSING", quantity_mt="", quantity_t="", unit_printed="",
                         raw_text="", pdf_page=f"{pages.start}-{pages.stop - 1}", printed_page="",
                         note="PART-A (iii) prints only the capacity (11 MTPA Crude Steel), no production for the year", **prov))
    rows.append(dict(fy=sfy, item="Hot metal / pig iron production", status="MISSING", quantity_mt="", quantity_t="", unit_printed="",
                     raw_text="", pdf_page=f"{pages.start}-{pages.stop - 1}", printed_page="",
                     note=("not printed in PART-A/B" + (f"; the words appear on PDF p{other_hits} but not as a production figure"
                                                         if other_hits else "")), **prov))
for fy in NO_STATEMENT:
    for item in ("Crude steel production", "Hot metal / pig iron production"):
        rows.append(dict(fy=fy, item=item, status="MISSING", quantity_mt="", quantity_t="", unit_printed="", raw_text="",
                         pdf_page="", printed_page="", statement_fy="", located="", source_file="", source_url="", sha256="",
                         note="no Main Works Form V for this year among the sources (the FY2020-21 statement prints only its own year)",
                         **base))
rows.sort(key=lambda r: (r["fy"], r["item"]))
cols = ["fy", "item", "status", "quantity_mt", "quantity_t", "unit_printed", "raw_text", "column", "statement_fy", "located",
        "source_file", "source_url", "sha256", "pdf_page", "printed_page", "section", "basis", "extraction", "human_checked", "note"]
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)
for r in rows:
    print(r["fy"], r["item"].ljust(32), r["status"].ljust(9), r["quantity_mt"], r["raw_text"][:60], "p", r["pdf_page"], "/", r["printed_page"])
