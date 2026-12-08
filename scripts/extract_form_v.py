"""Parse slag rows from Form V PART-E (pdftotext -raw, one page at a time). Writes CSV with provenance."""
import csv, hashlib, re, subprocess, sys
src_dir, out = sys.argv[1], sys.argv[2]
FILES = [  # file, statement FY, url, pdf pages to scan, where the Form V sits in the file
 ("ec-compliance-main-works-tata-steel-jamshedpur-half-yearly-april-2021-to-september-2021.pdf", "2020-21", "https://www.tatasteel.com/media/14761/ec-compliance-main-works-tata-steel-jamshedpur-half-yearly-april-2021-to-september-2021.pdf", [90, 91], "annexure in EC compliance report Apr-Sep 2021"),
 ("1-20230531_eccr_fy23h2_tsj-works.pdf", "2021-22", "https://www.tatasteel.com/media/18383/1-20230531_eccr_fy23h2_tsj-works.pdf", [103, 104], "annexure in EC compliance report Oct 2022-Mar 2023 (identical PART-E also in Apr-Sep 2022 report, PDF pp. 90-91)"),
 ("1-20231128_eccr_tsj-works_fy24h1.pdf", "2022-23", "https://www.tatasteel.com/media/19658/1-20231128_eccr_tsj-works_fy24h1.pdf", [109, 110], "annexure in EC compliance report Apr-Sep 2023"),
 ("1-20240927_main-works-tsj_es_fy24.pdf", "2023-24", "https://www.tatasteel.com/media/22123/1-20240927_main-works-tsj_es_fy24.pdf", [5, 6], "standalone Form V"),
 ("es_fy25_tsj-main-works_s.pdf", "2024-25", "https://www.tatasteel.com/media/24837/es_fy25_tsj-main-works_s.pdf", [5], "standalone Form V"),
 ("es_fy26_tsj-main-works_s.pdf", "2025-26", "https://www.tatasteel.com/media/26454/es_fy26_tsj-main-works_s.pdf", [5], "standalone Form V"),
]
SECT = [("(a) From Process", "generated"), ("recycled or re-utilized", "recycled_in_plant"), ("Recycled/", "recycled_in_plant"), ("(c)(2)", "sold"), ("Sold", "sold"), ("Disposed", "disposed")]
row_re = re.compile(r"^(?:\d\.\s*)?((?:Granulated |Air Cooled )?BF Slag|(?:BOF )?LD Slag)\s+(\S+)\s+(\S+)\s*$")
num = lambda s: None if s == "-" else float(s.replace(",", ""))
rows = []
for fn, sfy, url, pages, where in FILES:
    path = f"{src_dir}/{fn}"
    sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
    sect, years = None, None
    for p in pages:
        txt = subprocess.run(["pdftotext", "-q", "-raw", "-f", str(p), "-l", str(p), path, "-"], capture_output=True, text=True).stdout
        printed = (re.findall(r"Page ?(\d+)", txt) or [""])[-1]
        lines = txt.splitlines()
        for i, ln in enumerate(lines):
            for key, name in SECT:
                if key in ln and (key != "Sold" or ln.strip().startswith(("Sold", "(2) Sold"))):
                    sect = name
            yrs = re.findall(r"\((20\d\d-\d\d)\)", ln)
            if yrs:
                years = (years or []) + yrs
                years = years[-2:]
            m = row_re.match(ln.strip())
            if m and sect and years and len(years) == 2:
                for col, val, fy in (("previous", m.group(2), years[0]), ("current", m.group(3), years[1])):
                    rows.append(dict(fy=fy, item=m.group(1), measure=sect, quantity_t=num(val), raw_text=val,
                                     column=col, statement_fy=sfy, located=where, source_file=fn, source_url=url, sha256=sha,
                                     pdf_page=p, printed_page=printed, section="PART-E Solid Wastes",
                                     basis="OBSERVED", extraction="pdftotext -raw (xpdf 4.06), parsed by script; cross-checked with -table mode",
                                     human_checked="NO"))
# Optional 3rd argument: CSV of visual checks against the rendered PDF. A check only applies when the
# printed text seen matches the extracted text; otherwise the script stops, so a mismatch is never hidden.
for r in rows:
    r["check_by"] = r["check_on"] = r["check_note"] = ""
if len(sys.argv) > 3:
    with open(sys.argv[3], newline="", encoding="utf-8") as f:
        checks = list(csv.DictReader(f))
    for c in checks:
        key = (c["source_file"], int(c["pdf_page"]), c["fy"], c["item"], c["measure"], c["column"])
        hits = [r for r in rows if (r["source_file"], r["pdf_page"], r["fy"], r["item"], r["measure"], r["column"]) == key]
        if len(hits) != 1:
            sys.exit(f"visual check matches {len(hits)} rows, expected 1: {key}")
        r = hits[0]
        if r["raw_text"] != c["raw_text_seen"]:
            sys.exit(f"visual check text {c['raw_text_seen']!r} differs from extracted {r['raw_text']!r}: {key}")
        r["human_checked"], r["check_by"], r["check_on"], r["check_note"] = c["status"], c["checked_by"], c["checked_on"], c["note"]
    print(len(checks), "visual checks applied")
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for r in rows: print(r["statement_fy"], r["column"], r["fy"], r["measure"], r["item"], r["raw_text"], "p", r["pdf_page"], "/", r["printed_page"])
print(len(rows), "rows")
