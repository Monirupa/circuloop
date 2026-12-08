"""Mass-balance check behind competency question CQ9 (read-only).

For each slag stream (BF, LD) and each year, from each statement's own figures:
    generated, recycled in plant, sold, and the gap under two readings of the records
      Reading A: recycled is separate from sold   gap = generated - recycled - sold
      Reading B: recycled is inside sold          gap = generated - sold
    A reading is REVIEW when |gap| > TOLERANCE_PCT % of generated (same rule as the dashboard).

For each flagged row it lists competing explanations (no verdict), the fact that would separate
each explanation from the others, and the lineage: every source fact with its PDF page, printed
page and visual-check status.

Reads data/kg.json (the figures and their provenance) and data/form_v_slag_extracted.csv (only for the
rows the graph leaves out: "disposed" and values printed "-"). Writes nothing.
Run from the project folder:   .\\venv\\Scripts\\python.exe scripts\\mass_balance_check.py
"""
import csv
import json
import sys
from pathlib import Path

from networkx.readwrite import json_graph

ROOT = Path(__file__).resolve().parent.parent
TOLERANCE_PCT = 2.0   # as in app/main.py
STREAMS = {"BF": ["Stream:BF_slag", "Stream:BF_slag_granulated", "Stream:BF_slag_aircooled"], "LD": ["Stream:LD_slag"]}
ITEMS = {"BF": {"BF Slag", "Granulated BF Slag", "Air Cooled BF Slag"}, "LD": {"LD Slag", "BOF LD Slag"}}
# Years whose figures await a page-image check before they are relied on. FY2023-24 (printed differently in
# the FY2023-24 and FY2024-25 statements) was checked on 2026-12-08: all 14 values VISUAL_MATCH, so none is pending.
PENDING_PAGE_CHECK = set()
# expected FY2021-22 results, as shown by the dashboard (/api/overview): sanity check
DASHBOARD = {"BF": (0.74, 1.06), "LD": (-16.04, 4.98)}

with open(ROOT / "data" / "kg.json") as f:
    G = json_graph.node_link_graph(json.load(f), multigraph=True, directed=True)
with open(ROOT / "data" / "form_v_slag_extracted.csv", newline="", encoding="utf-8") as f:
    CSV = list(csv.DictReader(f))


def facts(stream, version):
    """Source facts for one stream and one version (fy, statement_fy, column), by measure."""
    fy, sfy, col = version
    out = {"generated": [], "recycled": [], "sold": []}
    for u, v, e in G.edges(data=True):
        if (e.get("fy"), e.get("statement_fy"), e.get("column")) != version:
            continue
        if e["relation"] == "PRODUCES" and v in STREAMS[stream]:
            out["generated"].append((u, v, e))
        elif e["relation"] == "ROUTED_TO" and u in STREAMS[stream]:
            out["recycled" if v == "Use:Recycled" else "sold"].append((u, v, e))
    return out


def versions():
    """Each year's own statement (current-year column). A previous-year column is added as a separate
    version when no own statement exists for that year, or when its figures differ from the own one."""
    own, prev = set(), set()
    for _, _, e in G.edges(data=True):
        if e.get("fy") and e.get("statement_fy") and e.get("quantity_t") is not None:
            (own if e["column"] == "current" else prev).add((e["fy"], e["statement_fy"], e["column"]))
    out = sorted(own)
    own_fys = {v[0] for v in own}
    total = lambda s, v: {m: sum(e["quantity_t"] for _, _, e in fs) for m, fs in facts(s, v).items()}
    same_as_own = {}
    for p in sorted(prev):
        if p[0] not in own_fys:
            out.append(p)
            continue
        o = next(v for v in own if v[0] == p[0])
        if any(total(s, p) != total(s, o) for s in STREAMS):
            out.append(p)
        else:
            same_as_own[p] = o
    return sorted(out, key=lambda v: (v[0], v[1])), same_as_own


def csv_notes(stream, version):
    """Rows the graph leaves out: values printed '-', rows not printed, and disposed tonnes."""
    fy, sfy, col = version
    rows = [r for r in CSV if r["statement_fy"] == sfy and r["column"] == col and r["item"] in ITEMS[stream]]
    notes = []
    gen_items = {r["item"] for r in rows if r["measure"] == "generated" and r["fy"] == fy}
    for m, label in (("recycled_in_plant", "recycled"), ("sold", "sold")):
        for it in sorted(gen_items):
            hit = [r for r in rows if r["measure"] == m and r["item"] == it and r["fy"] == fy]
            if not hit:
                notes.append(f"no '{it}' row printed under {label}; counted as 0")
            elif hit[0]["quantity_t"] in ("", None):
                notes.append(f"'{it}' {label} printed '-' (p{hit[0]['pdf_page']}); counted as 0, meaning UNVERIFIED")
    # disposed: matched by statement and column, not by the printed year (two 'Disposed' headers carry wrong years)
    for r in rows:
        if r["measure"] == "disposed" and r["quantity_t"] not in ("", None) and float(r["quantity_t"]) != 0:
            notes.append(f"'{r['item']}' disposed {r['raw_text']} t (PDF p{r['pdf_page']} / printed p{r['printed_page']}); "
                         "not in the graph and not in the gap")
    return notes


def check_status(fs):
    allf = [e for m in fs.values() for _, _, e in m]
    if allf and all(e.get("visual_check") == "VISUAL_MATCH" for e in allf):
        return "visually checked (team confirmation pending)"
    return "text-extraction only"


def explanations(stream, version, r, others):
    a, b = r["gap_a_pct"], r["gap_b_pct"]
    alt = "; ".join(others) or "none in the graph"
    # direction of each reading that is outside tolerance: negative = more recorded out than generated
    dirs = []
    for label, p, st in (("A", a, r["status_a"]), ("B", b, r["status_b"])):
        if st == "REVIEW":
            dirs.append(f"under Reading {label} ({p:+.2f} %): " + ("drawdown, i.e. earlier years' stock sold or recycled this year"
                                                              if p < 0 else "build-up, i.e. slag stockpiled, not yet sold or recycled"))
    ex = [("(a) stock change: " + "; ".join(dirs),
           "opening and closing slag stock for the year. Form V reports no stockpile figure, so (a) is UNVERIFIED")]
    ex.append(("(b) recycled tonnes counted inside sold",
               f"a statement of whether 'sold' includes in-plant recycling (filing definition or plant confirmation). "
               f"Arithmetic only: under Reading B the gap is {b:+.2f} %"
               + (" (within tolerance)" if abs(b) <= TOLERANCE_PCT else " (still outside tolerance)")))
    ex.append(("(c) restatement or reporting error",
               f"the same year's figures in another statement (here: {alt}) and a visual check of the printed page"))
    return ex


def run():
    vs, same = versions()
    results = []
    for v in vs:
        for s in STREAMS:
            fs = facts(s, v)
            if not fs["generated"]:
                continue
            gen = sum(e["quantity_t"] for _, _, e in fs["generated"])
            rec = sum(e["quantity_t"] for _, _, e in fs["recycled"])
            sold = sum(e["quantity_t"] for _, _, e in fs["sold"])
            ga, gb = gen - rec - sold, gen - sold
            pa, pb = round(100 * ga / gen, 2), round(100 * gb / gen, 2)
            st = lambda p: "OK" if abs(p) <= TOLERANCE_PCT else "REVIEW"
            parts = len({v_ for _, v_, _ in fs["generated"]})
            results.append(dict(stream=s, version=v, gen=gen, rec=rec, sold=sold, gap_a=ga, gap_b=gb,
                                gap_a_pct=pa, gap_b_pct=pb, status_a=st(pa), status_b=st(pb),
                                flagged=st(pa) == "REVIEW" or st(pb) == "REVIEW",
                                basis="DERIVED (sum of %d printed rows per measure)" % parts if parts > 1 else "DERIVED",
                                check=check_status(fs), pending=v[0] in PENDING_PAGE_CHECK,
                                notes=csv_notes(s, v), facts=fs))
    return results, same


def fmt(x):
    return f"{x:,.2f}" if isinstance(x, float) and not x.is_integer() else f"{int(x):,}"


if __name__ == "__main__":
    results, same = run()
    print(f"TOLERANCE_PCT = {TOLERANCE_PCT}; one row per stream per statement version (fy, statement, column)\n")
    print(f"{'stream':6} {'FY':8} {'statement':10} {'column':8} {'generated':>12} {'recycled':>10} {'sold':>12} "
          f"{'A gap %':>8} {'A':6} {'B gap %':>8} {'B':6}  evidence")
    for r in results:
        fy, sfy, col = r["version"]
        ev = r["check"] + ("; FY2023-24 PENDING USER PAGE CHECK" if r["pending"] else "")
        print(f"{r['stream']:6} {fy:8} {sfy:10} {col:8} {fmt(r['gen']):>12} {fmt(r['rec']):>10} {fmt(r['sold']):>12} "
              f"{r['gap_a_pct']:>8.2f} {r['status_a']:6} {r['gap_b_pct']:>8.2f} {r['status_b']:6}  {ev}"
              + ("  [notes]" if r["notes"] else ""))
    if same:
        print("\nprevious-year columns identical to the year's own statement (not repeated above):")
        for p, o in sorted(same.items()):
            print(f"   FY{p[0]} in FY{p[1]} statement = FY{o[1]} statement")
    print("\nnotes on rows the graph leaves out (all rows, flagged or not):")
    for r in results:
        for n in r["notes"]:
            print(f"   {r['stream']} FY{r['version'][0]} (FY{r['version'][1]} statement, {r['version'][2]}): {n}")

    print("\n================ flagged rows: competing explanations (no verdict) and lineage ================")
    for r in results:
        if not r["flagged"]:
            continue
        fy, sfy, col = r["version"]
        others = [f"FY{x['version'][1]} statement ({x['version'][2]} column, different figures)" for x in results
                  if x["stream"] == r["stream"] and x["version"][0] == fy and x["version"] != r["version"]]
        others += [f"FY{p[1]} statement ({p[2]} column, identical figures)" for p, o in same.items() if o == r["version"]]
        print(f"\n{r['stream']} slag FY{fy}, FY{sfy} statement ({col}-year column)")
        print(f"   Reading A gap {fmt(r['gap_a'])} t ({r['gap_a_pct']:+.2f} %, {r['status_a']}); "
              f"Reading B gap {fmt(r['gap_b'])} t ({r['gap_b_pct']:+.2f} %, {r['status_b']}); basis {r['basis']}")
        print(f"   evidence: {r['check']}" + ("; uses FY2023-24 figures awaiting the user's page check (step 3a.1)" if r["pending"] else ""))
        for e, sep in explanations(r["stream"], r["version"], r, others):
            print(f"   {e}\n       would be separated by: {sep}")
        for n in r["notes"]:
            print(f"   note: {n}")
        print("   lineage:")
        for m in ("generated", "recycled", "sold"):
            for u, v, e in r["facts"][m]:
                node = v if m == "generated" else u
                print(f"     {m:9} {G.nodes[node]['name']:20} {e['printed_text']:>12}  {e['source_file']}  "
                      f"PDF p{e['page']} / printed p{e['printed_page']}  visual check: {e['visual_check']}")

    print("\n================ sanity check: FY2021-22 own statement vs dashboard ================")
    ok = True
    for s, (ea, eb) in DASHBOARD.items():
        r = next(x for x in results if x["stream"] == s and x["version"] == ("2021-22", "2021-22", "current"))
        match = (r["gap_a_pct"], r["gap_b_pct"]) == (ea, eb)
        ok &= match
        print(f"   {s}: script {r['gap_a_pct']} / {r['gap_b_pct']}  dashboard {ea} / {eb}  {'MATCH' if match else 'MISMATCH'}")
    n = sum(r["flagged"] for r in results)
    print(f"\nsummary: {len(results)} rows, {n} flagged, sanity check {'passed' if ok else 'FAILED'}")
    sys.exit(0 if ok else 1)
