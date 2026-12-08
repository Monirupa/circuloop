"""Mass-balance check behind competency question CQ9 (read-only).

For each slag stream (BF, LD) and each year, from each statement's own figures:
    generated, recycled in plant, sold, and the gap under two readings of the records
      Reading A: recycled is separate from sold   gap = generated - recycled - sold
      Reading B: recycled is inside sold          gap = generated - sold
    A reading is REVIEW when |gap| > TOLERANCE_PCT % of generated (same rule as the dashboard).

For each flagged row it lists competing explanations (no verdict), the fact that would separate
each explanation from the others, and the lineage: every source fact with its PDF page, printed
page and visual-check status.

The check itself lives in app/consistency.py; this script only prints its results.
Reads data/kg.json (the figures and their provenance) and data/form_v_slag_extracted.csv (only for the
rows the graph leaves out: "disposed" and values printed "-"). Writes nothing.
Run from the project folder:   .\\venv\\Scripts\\python.exe scripts\\mass_balance_check.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import consistency as C  # noqa: E402

TOLERANCE_PCT = C.TOLERANCE_PCT
# Years whose figures await a page-image check before they are relied on. FY2023-24 (printed differently in
# the FY2023-24 and FY2024-25 statements) was checked on 2026-12-08: all 14 values VISUAL_MATCH, so none is pending.
PENDING_PAGE_CHECK = set()
# expected FY2021-22 results, as shown by the dashboard (/api/overview): sanity check
DASHBOARD = {"BF": (0.74, 1.06), "LD": (-16.04, 4.98)}

G = C.load_graph(ROOT / "data" / "kg.json")
CSV = C.load_form_v_rows(ROOT / "data" / "form_v_slag_extracted.csv")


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


def fmt(x):
    return f"{x:,.2f}" if isinstance(x, float) and not x.is_integer() else f"{int(x):,}"


if __name__ == "__main__":
    out = C.balance(G, CSV, TOLERANCE_PCT)
    results = out["results"]
    same = {(s["fy"], s["statement_fy"], s["column"]): (s["fy"], s["same_as_statement_fy"], "current") for s in out["same_as_own"]}
    version = lambda r: (r["fy"], r["statement_fy"], r["column"])
    print(f"TOLERANCE_PCT = {TOLERANCE_PCT}; one row per stream per statement version (fy, statement, column)\n")
    print(f"{'stream':6} {'FY':8} {'statement':10} {'column':8} {'generated':>12} {'recycled':>10} {'sold':>12} "
          f"{'A gap %':>8} {'A':6} {'B gap %':>8} {'B':6}  evidence")
    for r in results:
        fy, sfy, col = version(r)
        ev = r["evidence"] + ("; FY2023-24 PENDING USER PAGE CHECK" if fy in PENDING_PAGE_CHECK else "")
        print(f"{r['stream']:6} {fy:8} {sfy:10} {col:8} {fmt(r['generated_t']):>12} {fmt(r['recycled_t']):>10} {fmt(r['sold_t']):>12} "
              f"{r['gap_a_pct']:>8.2f} {r['status_a']:6} {r['gap_b_pct']:>8.2f} {r['status_b']:6}  {ev}"
              + ("  [notes]" if r["notes"] else ""))
    if same:
        print("\nprevious-year columns identical to the year's own statement (not repeated above):")
        for p, o in sorted(same.items()):
            print(f"   FY{p[0]} in FY{p[1]} statement = FY{o[1]} statement")
    print("\nnotes on rows the graph leaves out (all rows, flagged or not):")
    for r in results:
        for n in r["notes"]:
            print(f"   {r['stream']} FY{r['fy']} (FY{r['statement_fy']} statement, {r['column']}): {n}")

    print("\n================ flagged rows: competing explanations (no verdict) and lineage ================")
    for r in results:
        if not r["flagged"]:
            continue
        fy, sfy, col = version(r)
        others = [f"FY{x['statement_fy']} statement ({x['column']} column, different figures)" for x in results
                  if x["stream"] == r["stream"] and x["fy"] == fy and version(x) != version(r)]
        others += [f"FY{p[1]} statement ({p[2]} column, identical figures)" for p, o in same.items() if o == version(r)]
        print(f"\n{r['stream']} slag FY{fy}, FY{sfy} statement ({col}-year column)")
        print(f"   Reading A gap {fmt(r['gap_a_t'])} t ({r['gap_a_pct']:+.2f} %, {r['status_a']}); "
              f"Reading B gap {fmt(r['gap_b_t'])} t ({r['gap_b_pct']:+.2f} %, {r['status_b']}); basis {r['basis']}")
        print(f"   evidence: {r['evidence']}" + ("; uses FY2023-24 figures awaiting the user's page check (step 3a.1)" if fy in PENDING_PAGE_CHECK else ""))
        for e, sep in explanations(r["stream"], version(r), r, others):
            print(f"   {e}\n       would be separated by: {sep}")
        for n in r["notes"]:
            print(f"   note: {n}")
        lin = C.lineage(G, r["stream"], fy, sfy, col)[0]
        print(f"   lineage (weakest basis: inputs {lin['weakest_basis_inputs']}, whole path {lin['weakest_basis_path']}; "
              f"the gap itself is {lin['result_basis']}):")
        for f in lin["inputs"]:
            m = f["role"].split(": ")[1]
            node = f["to"] if m == "generated" else f["from"]
            print(f"     {m:9} {node:20} {f['printed_text']:>12}  {f['source_file']}  "
                  f"PDF p{f['page']} / printed p{f['printed_page']}  visual check: {f['visual_check']}")
        for f in lin["path"]:
            print(f"     path      {f['from']} {f['relation']} {f['to']}  ({f['basis']}; {f['source_file']} PDF p{f['page']}; "
                  f"visual check: {f['visual_check']})")

    print("\n================ sanity check: FY2021-22 own statement vs dashboard ================")
    ok = True
    for s, (ea, eb) in DASHBOARD.items():
        r = next(x for x in results if x["stream"] == s and version(x) == ("2021-22", "2021-22", "current"))
        match = (r["gap_a_pct"], r["gap_b_pct"]) == (ea, eb)
        ok &= match
        print(f"   {s}: script {r['gap_a_pct']} / {r['gap_b_pct']}  dashboard {ea} / {eb}  {'MATCH' if match else 'MISMATCH'}")
    n = sum(r["flagged"] for r in results)
    print(f"\nsummary: {len(results)} rows, {n} flagged, sanity check {'passed' if ok else 'FAILED'}")
    sys.exit(0 if ok else 1)
