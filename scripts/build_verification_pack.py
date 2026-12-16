"""Build the team verification pack (Phase 8B).

Reads every visual-check list and writes:
  docs/verification/pack.csv           every item, with its match keys
  docs/verification/checker_1..4.csv   workloads split by document and page (each person opens each PDF page once),
                                       priority items first, plus a 10 % overlap sample (seed fixed) for agreement
  docs/verification/README.md          how to check, what counts as a match, how to return the files, counts per person

Run: venv\\Scripts\\python.exe -I scripts\\build_verification_pack.py
"""
import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from verification import fact_key  # noqa: E402

OUT = ROOT / "docs" / "verification"
SEED = 20261213          # fixed: the overlap sample must not change between runs
N_CHECKERS = 4
OVERLAP_SHARE = 0.10
WORK_COLS = ["item_id", "kind", "priority", "document", "file_or_url", "pdf_page", "printed_page", "what_to_look_for",
             "extracted_value", "overlap", "checker", "date", "result", "comment"]
PACK_COLS = WORK_COLS[:9] + ["match_key_file", "match_key_column", "match_key_value", "match_key_pathway", "source_list"]


def rows(p):
    with open(ROOT / p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def where(basename):
    """Local path under data/sources/ and URL, from the committed inventory."""
    for r in rows("data/sources_files.csv"):
        if Path(r["file"]).name == Path(basename).name:
            return r["file"], r["source_url"]
    return "", ""


def items():
    out = []
    for i, r in enumerate(rows("data/form_v_visual_checks.csv"), start=1):
        f, url = where(r["source_file"])
        out.append({"item_id": f"SF{i:03d}", "kind": "slag fact", "priority": "", "document": r["source_file"],
                    "file_or_url": f"{f} | {url}", "pdf_page": r["pdf_page"], "printed_page": "",
                    "what_to_look_for": f"{r['item']} {r['measure']} ({r['column']}-year column, FY {r['fy']}): printed text '{r['raw_text_seen']}'",
                    "extracted_value": r["raw_text_seen"], "match_key_file": r["source_file"], "match_key_column": r["column"],
                    "match_key_value": r["raw_text_seen"], "match_key_pathway": "", "source_list": "data/form_v_visual_checks.csv"})
    for i, r in enumerate(rows("data/form_v_visual_checks_extended.csv"), start=1):
        f, url = where(r["file"])
        out.append({"item_id": f"EF{i:03d}", "kind": "extended fact", "priority": r["priority"], "document": Path(r["file"]).name,
                    "file_or_url": f"{f or 'data/sources/' + r['file']} | {url}", "pdf_page": r["pdf_page"], "printed_page": r["printed_page"],
                    "what_to_look_for": f"{r['item_as_printed']} / {r['section']} / {r['period_header_as_printed']} ({r['column']}-year column): "
                                        f"row text '{r['printed_text']}'" + (f". {r['reason']}" if r["reason"] else ""),
                    "extracted_value": f"{r['value_as_printed']} {r['unit_as_printed']}".strip(), "match_key_file": r["file"],
                    "match_key_column": r["column"], "match_key_value": r["value_as_printed"], "match_key_pathway": "",
                    "source_list": "data/form_v_visual_checks_extended.csv"})
    for r in rows("data/matching/pathway_visual_checks.csv"):
        out.append({"item_id": r["pathway_id"], "kind": "pathway record", "priority": "", "document": r["document"],
                    "file_or_url": r["url"], "pdf_page": r["pdf_page"], "printed_page": r["printed_page"],
                    "what_to_look_for": f"quote: “{r['quote']}” ({r['company']}, {r['evidence_class']})",
                    "extracted_value": r["quote"], "match_key_file": "", "match_key_column": "", "match_key_value": "",
                    "match_key_pathway": r["pathway_id"], "source_list": "data/matching/pathway_visual_checks.csv"})
    # Phase 10 (2026-12-16): Main Works water (Form V PART-B) and company-level ESG Factsheet values
    for i, r in enumerate(rows("data/form_v_visual_checks_water.csv"), start=1):
        f, url = where(r["file"])
        out.append({"item_id": f"WF{i:03d}", "kind": "water fact", "priority": "", "document": Path(r["file"]).name,
                    "file_or_url": f"{f or 'data/sources/' + r['file']} | {url}", "pdf_page": r["pdf_page"], "printed_page": r["printed_page"],
                    "what_to_look_for": f"{r['item_as_printed']} ({r['column']}-year column{', ' + r['period_header_as_printed'] if r['period_header_as_printed'] else ''}): "
                                        f"printed '{r['value_as_printed']}' {r['unit_as_printed']}" + (f". {r['interpretation']}" if r["interpretation"] else ""),
                    "extracted_value": f"{r['value_as_printed']} {r['unit_as_printed']}", "match_key_file": r["file"], "match_key_column": r["column"],
                    "match_key_value": r["value_as_printed"], "match_key_pathway": "", "source_list": "data/form_v_visual_checks_water.csv"})
    for i, r in enumerate(rows("data/esg_visual_checks.csv"), start=1):
        f, url = where(r["file"])
        out.append({"item_id": f"CF{i:03d}", "kind": "company ESG fact", "priority": "", "document": Path(r["file"]).name,
                    "file_or_url": f"{f} | {url}", "pdf_page": r["pdf_page"], "printed_page": r["printed_page"],
                    "what_to_look_for": f"row '{r['row_label']}' under 'Tata Steel Limited@a', column {r['year_header']}: printed '{r['value_as_printed']}' "
                                        f"{r['unit_as_printed']} (company level, not Main Works; check the year column)",
                    "extracted_value": f"{r['value_as_printed']} {r['unit_as_printed']}", "match_key_file": r["file"], "match_key_column": "",
                    "match_key_value": r["value_as_printed"], "match_key_pathway": "", "source_list": "data/esg_visual_checks.csv"})
    return out


def page_no(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return 10 ** 6


def previous():
    """Earlier assignment {item_id: checker index} and agreement sample {item_id: second checker index}, read from the
    existing checker files, so that re-running keeps every existing item with the same person (Phase 10)."""
    own, second = {}, {}
    for c in range(N_CHECKERS):
        f = OUT / f"checker_{c + 1}.csv"
        if f.exists():
            for r in csv.DictReader(open(f, encoding="utf-8")):
                (second if r["overlap"].startswith("second") else own)[r["item_id"]] = c
    return own, second


def split(its, prev=None):
    """Whole (document, page) groups go to one person; priority groups first; then document and page order;
    each group goes to the person with the fewest items so far (ties: lowest number). Items assigned in an earlier run
    keep their person; a new item on a page someone already owns goes to that person."""
    prev = prev or {}
    groups = {}
    for it in its:
        groups.setdefault((it["document"], it["pdf_page"]), []).append(it)
    order = sorted(groups, key=lambda g: (0 if any(i["priority"] for i in groups[g]) else 1, g[0], page_no(g[1])))
    load, assign = [0] * N_CHECKERS, {}
    for g in order:                                   # first the groups that already have an owner
        owners = {prev[i["item_id"]] for i in groups[g] if i["item_id"] in prev}
        if owners:
            assign[g] = min(owners)
            load[assign[g]] += len(groups[g])
    for g in order:
        if g not in assign:
            k = min(range(N_CHECKERS), key=lambda c: (load[c], c))
            assign[g] = k
            load[k] += len(groups[g])
    return groups, order, assign


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    its = items()
    keys = {}
    for it in its:
        if it["kind"] != "pathway record":
            keys.setdefault(fact_key(it["match_key_file"], it["pdf_page"], it["match_key_column"], it["match_key_value"]), []).append(it["item_id"])
    collisions = {k: v for k, v in keys.items() if len(v) > 1}
    with open(OUT / "pack.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=PACK_COLS)
        w.writeheader()
        w.writerows({c: it.get(c, "") for c in PACK_COLS} for it in its)
    prev_own, prev_second = previous()
    groups, order, assign = split(its, prev_own)
    ids = sorted(it["item_id"] for it in its)
    if prev_own:                                      # keep the earlier sample; add 10 % of the new items (own seed)
        new_ids = sorted(i for i in ids if i not in prev_own)
        overlap = set(prev_second) | (set(random.Random(SEED + 1).sample(new_ids, round(OVERLAP_SHARE * len(new_ids)))) if new_ids else set())
    else:
        overlap = set(random.Random(SEED).sample(ids, max(1, round(OVERLAP_SHARE * len(ids)))))
    per = {c: [] for c in range(N_CHECKERS)}
    for g in order:
        for it in sorted(groups[g], key=lambda i: (0 if i["priority"] else 1, i["item_id"])):
            per[assign[g]].append({**{c: it.get(c, "") for c in WORK_COLS}, "overlap": ""})
    extra = {c: 0 for c in range(N_CHECKERS)}
    for g in order:                                   # the second person for an overlap item: the next checker
        for it in groups[g]:
            if it["item_id"] in overlap:
                second = prev_second.get(it["item_id"], (assign[g] + 1) % N_CHECKERS)
                per[second].append({**{c: it.get(c, "") for c in WORK_COLS}, "overlap": "second check (agreement sample)"})
                extra[second] += 1
                for row in per[assign[g]]:
                    if row["item_id"] == it["item_id"]:
                        row["overlap"] = "first check (agreement sample)"
    for c in range(N_CHECKERS):
        rows_c = sorted(per[c], key=lambda r: (0 if r["priority"] else 1, r["document"], page_no(r["pdf_page"]), r["item_id"]))
        with open(OUT / f"checker_{c + 1}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=WORK_COLS)
            w.writeheader()
            w.writerows(rows_c)
    kinds = {}
    for it in its:
        kinds[it["kind"]] = kinds.get(it["kind"], 0) + 1
    counts = [(c + 1, len(per[c]) - extra[c], extra[c], len(per[c]), len({(r["document"], r["pdf_page"]) for r in per[c]})) for c in range(N_CHECKERS)]
    readme = f"""# Team verification pack

Generated by `scripts/build_verification_pack.py` (seed {SEED}). Do not edit `pack.csv`; edit only your own `checker_N.csv`.

## What is in it
- {len(its)} items: {', '.join(f'{v} {k}' for k, v in kinds.items())}.
- Priority items come first in each file (priority 1: the LD slag "Total Quantity Sold" value for FY2019-20).
- {len(overlap)} items ({OVERLAP_SHARE:.0%} sample, fixed seed) are checked by a second person to measure agreement
  (column `overlap`). Check them on your own; do not compare answers first.

| Checker file | Own items | Agreement-sample items (second check) | Total rows | PDF pages to open |
|---|---|---|---|---|
""" + "\n".join(f"| checker_{a}.csv | {b} | {c} | {d} | {e} |" for a, b, c, d, e in counts) + f"""

Items are grouped by document and page, so each person opens each PDF page once for their own items.

## How to open a page
- Column `file_or_url`: the local file under `data/sources/` (not in git; download it from the URL after it if you do not
  have it), then the original URL. Pathway records give the URL only (their local copies are under `data/sources/`, too).
- Open the PDF at the page in `pdf_page` (the PDF viewer's page number, counted from 1). `printed_page` is the number
  printed on the page, when known. Some reports restart page numbers per section.

## What counts as a match
- **match**: the value (or quote), its unit, and the year in the column header all agree with the rendered page. A
  value that was extracted from the PDF text and agrees with the page when you look at it is a match.
- **mismatch**: any of value, unit or header year differs from the rendered page, or the row or quote is not on that page.
  Write what the page shows in `comment`.
- **unreadable**: the page cannot be read well enough to decide (scan quality, cut-off table). Say why in `comment`.

## How to fill and return
1. Fill `checker` (your name), `date` (YYYY-MM-DD), `result` (exactly `match`, `mismatch` or `unreadable`) and
   `comment` for every row. Leave the other columns as they are.
2. Save as CSV (UTF-8) with the same file name and send it back to the person who runs the import.
3. Import: `venv\\Scripts\\python.exe -I scripts\\import_confirmations.py docs\\verification\\returned\\checker_*.csv`.

## The rule (fixed before any check was made)
One team member's `match` makes an item CONFIRMED; any `mismatch` makes it DISPUTED regardless of other results;
`unreadable` leaves it unconfirmed. CONFIRMED facts stop counting as UNCONFIRMED in the dashboard and no longer cap an
insight's severity; DISPUTED items show a DISPUTED badge and cap severity at "review".

## Notes
- Items sharing the same file, page, column and value cannot be told apart by the link to uploaded facts:
  {len(collisions)} such key(s) {('(' + '; '.join(', '.join(v) for v in list(collisions.values())[:5]) + ')') if collisions else ''}. A result for one applies to all
  facts with that key.
- Slag-fact items (SF…) come from the Phase 1 visual-check list of `data/kg.json` facts; they link to uploaded facts only when
  an upload cites the same file, page, column and value.
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8")
    print(len(its), "items;", kinds, "; overlap", len(overlap), "; per checker (own, second, total, pages):", counts, "; key collisions", len(collisions))


if __name__ == "__main__":
    main()
