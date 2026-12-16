"""Inventory of the source documents on disk (step A1). Read-only: lists files and table HEADINGS, extracts no values.

For every file in data/sources/: size and SHA-256. For every PDF: page count, and every page whose text (pdftotext
-layout, one page at a time) contains a heading line matching one of the topics below, with the matched line quoted as
extracted with every number masked as "#" (step A1 extracts no values). Topics and the catalogue families each could feed are fixed in TOPICS (keyword rules chosen by Claude).
A heading match only says a page MAY hold such a table; every row needs reading before any extraction.

Each row also carries the file's download URL (source_url), as recorded in RESEARCH_NOTES.md.
Run:  venv\\Scripts\\python.exe -I scripts\\inventory_sources.py   -> data/sources_inventory.csv, data/sources_files.csv
"""
import csv
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "sources"

# topic -> (regex on one line, families it could feed)
TOPICS = {
    "Form V part heading": (r"\bPART\s*[-–]?\s*[A-I]\b", []),
    "water consumption": (r"water\s+consumption|consumption\s+of\s+water|make[- ]?up\s+water|fresh\s+water", ["process_water"]),
    "effluent / waste water": (r"effluent|waste\s*water|zero\s+liquid\s+discharge|\bZLD\b", ["process_water"]),
    "raw material consumption": (r"raw\s+material\s+consumption|consumption\s+of\s+raw\s+material|raw\s+materials?\s+per\s+unit", ["internal_scrap", "bf_slag", "bof_slag"]),
    "hazardous waste": (r"hazardous\s+wastes?", ["dust_sludge", "spent_chemicals", "refractory"]),
    "solid waste": (r"solid\s+wastes?", ["dust_sludge", "mill_scale", "refractory", "internal_scrap", "bf_slag", "bof_slag"]),
    "dust / sludge": (r"\bdust\b|\bsludge\b|\bGCP\b|flue\s+dust", ["dust_sludge"]),
    "mill scale": (r"mill\s+scale", ["mill_scale"]),
    "refractory": (r"refractor(y|ies)", ["refractory"]),
    "scrap": (r"\bscrap\b", ["internal_scrap"]),
    "by-product recovery": (r"by[- ]?product|tar\b|benzol|ammonium\s+sulphate|acid\s+regeneration|pickl", ["byproduct_gases", "spent_chemicals"]),
    "by-product gases": (r"\b(BF|CO|LD|coke\s+oven|blast\s+furnace|converter)\s+gas\b|gas\s+holder|flar(e|ing)", ["byproduct_gases"]),
    "energy / power": (r"energy\s+consumption|specific\s+energy|power\s+generation|waste\s+heat|\bTRT\b|\bGcal\b|\bMWh?\b", ["waste_heat", "byproduct_gases"]),
    "emissions": (r"emission|stack\s+monitoring|\bPM\s*10\b|\bSO2\b|\bNOx\b", []),
}


# Download URL of each file, as recorded in RESEARCH_NOTES.md when it was downloaded. The script checks that the URL's
# last path segment equals the file name, so a URL can never be attached to the wrong file.
URLS = [
    "https://www.tatasteel.com/media/12682/endef5-1.pdf",
    "https://www.tatasteel.com/media/12685/environmental-statement-form-5-tata-steel-limited-main-works-jamshedpur-yearly-april-2019-to-march-2020.pdf",
    "https://www.tatasteel.com/media/14761/ec-compliance-main-works-tata-steel-jamshedpur-half-yearly-april-2021-to-september-2021.pdf",
    "https://www.tatasteel.com/media/16975/1-ec-compliance-main-works-tata-steel-jamshedpur-half-yearly-apr-2022-to-sep-2022_r1.pdf",
    "https://www.tatasteel.com/media/18383/1-20230531_eccr_fy23h2_tsj-works.pdf",
    "https://www.tatasteel.com/media/19658/1-20231128_eccr_tsj-works_fy24h1.pdf",
    "https://www.tatasteel.com/media/20734/1-20240530_eccr_tsj-works_fy24h2.pdf",
    "https://www.tatasteel.com/media/22123/1-20240927_main-works-tsj_es_fy24.pdf",
    "https://www.tatasteel.com/media/23889/eccr-tsj-works-fy25h2.pdf",
    "https://www.tatasteel.com/media/24837/es_fy25_tsj-main-works_s.pdf",
    "https://www.tatasteel.com/media/25389/es-fy25-tsj-main-works-s.pdf",
    "https://www.tatasteel.com/media/25759/eccr-tsj-works-fy26h2.pdf",
    "https://www.tatasteel.com/media/26454/es_fy26_tsj-main-works_s.pdf",
    # Phase 7 part 8 (matching), downloaded with approval on 2026-12-12
    "https://www.jswcement.in/wp-content/uploads/2026/08/JSW-Cement-RHP.pdf",
    "https://sagarcements.in/Integrated-Report-2024-25/index.html",
    "https://dste.py.gov.in/ppcc/pdf/Guidelines/Guidelines for management of iron & steel slag for compliance of iron and steel industries.pdf",
    "https://www.tatasteel.com/investors/integrated-report-2022-23/tata-steel-ir-2022-23.pdf",   # approved 2026-12-13
    "https://www.tatasteel.com/media/12952/ec-compliance-tata-steel-works-jamshedpur-half-yearly-april-2020-to-september-2020.pdf",   # approved 2026-12-13
    "https://www.tatasteel.com/investors/integrated-report-2024-25/pdf/Tata-Steel-IR-2024-25-ESG-Factsheet-140725.pdf",   # requested 2026-12-16 (W2)
]
URL_OF = {u.rsplit("/", 1)[1]: u for u in URLS}

NUM = re.compile(r"(?<![A-Za-z\d])\d[\d,]*(?:\.\d+)?(?![A-Za-z\d])")   # values are masked: A1 extracts no values


def pdf_pages(path):
    txt = subprocess.run(["pdftotext", "-q", "-layout", str(path), "-"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace").stdout
    pages = txt.split("\f")
    return pages[:-1] if pages and not pages[-1].strip() else pages


def main():
    files = sorted(p for p in SRC.rglob("*") if p.is_file())
    frows, irows = [], []
    by_hash = {}
    for f in files:
        h = hashlib.sha256(f.read_bytes()).hexdigest()
        dup = by_hash.get(h)
        by_hash.setdefault(h, f.relative_to(ROOT).as_posix())
        pages = pdf_pages(f) if f.suffix.lower() == ".pdf" else []
        url = URL_OF.get(f.name, "")
        assert not url or url.rsplit("/", 1)[1] == f.name
        frows.append({"file": f.relative_to(ROOT).as_posix(), "bytes": f.stat().st_size, "sha256": h, "pdf_pages": len(pages),
                      "duplicate_of": dup or "", "source_url": url or "not recorded (UNVERIFIED)"})
        if dup:
            continue                                   # identical bytes: headings listed once, under the first file
        part, in_form_v, seen = None, False, set()
        for i, page in enumerate(pages, start=1):
            for line in page.splitlines():
                s = " ".join(line.split())
                if not s or len(s) > 160:
                    continue
                m = re.fullmatch(r"PART\s*[-–]\s*([A-I])", s)
                if m:                                  # Form V part headings stand alone on their line
                    part = m.group(1)
                    in_form_v = part != "I" or in_form_v
                if s.startswith("Tata Steel Limited") and part == "I":
                    in_form_v = False                  # end of Form V (footer after PART-I)
                section = f"Form V PART-{part}" if (part and in_form_v) else "other text (compliance report / cover)"
                for topic, (rx, fams) in TOPICS.items():
                    if re.search(rx, s, flags=re.I) and (i, s, topic) not in seen:
                        seen.add((i, s, topic))
                        irows.append({"file": f.name, "sha256": h[:16], "source_url": URL_OF.get(f.name, "not recorded (UNVERIFIED)"),
                                      "pdf_page": i, "section": section, "topic": topic,
                                      "families_it_could_feed": ";".join(fams), "heading_text_numbers_masked": NUM.sub("#", s)[:160]})
            if part == "I":
                part, in_form_v = None, False
    with open(ROOT / "data/sources_files.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(frows[0]))
        w.writeheader()
        w.writerows(frows)
    with open(ROOT / "data/sources_inventory.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(irows[0]))
        w.writeheader()
        w.writerows(irows)
    print(f"{len(frows)} files, {len(irows)} heading matches")


if __name__ == "__main__":
    sys.exit(main())
