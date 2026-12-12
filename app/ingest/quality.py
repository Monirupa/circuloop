"""Quality report for an upload: the project's five validators applied to canonical facts.

The rules and thresholds are those of app/consistency.py (provenance, non-negative, unit, unit plausibility,
balance; TOLERANCE_PCT and UNIT_RATIO are imported from there), but applied generically to canonical facts, so
no process or material name is fixed in code.

Balance (generic flow conservation), per period, material and unit:
    produced  = sum of quantities with direction "out"   (what processes report as leaving them)
    received  = sum of quantities with direction "in"    (what processes report as arriving)
    stock     = sum of "stock" quantities (reported as a stock change; sign as given)
    gap       = produced - received - stock;  gap % = 100 x gap / produced
Within tolerance -> balanced; outside -> flagged (a flag is the check working, not a violation).
A material that is received but never produced in a period cannot be balanced -> balance violation.
The two-reading treatment (recycled inside sold) needs knowledge of which process is which, so it is not
applied here; the report says so.
"""
from collections import defaultdict

from consistency import TOLERANCE_PCT, UNIT_RATIO   # same thresholds as the existing validators

from .mapping import USER_UPLOAD


def _median(v):
    v = sorted(v)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def quality_report(facts, rejected, assumed, rows_total, tolerance=TOLERANCE_PCT, unit_ratio=UNIT_RATIO):
    rows = [f.model_dump() for f in facts]
    viol = []
    # provenance: every fact has source_doc and basis (guaranteed by the schema); list user-upload / ASSUMED rows,
    # and OBSERVED facts without a page
    for i, r in enumerate(rows):
        if r["basis"] == "OBSERVED" and not r["page"]:
            viol.append({"validator": "provenance", "severity": "warning", "fact": i,
                         "message": f"OBSERVED fact without a page ({r['material']}, {r['period']})"})
    # non-negative and unit: enforced when parsing; rejected rows are reported as violations
    for x in rejected:
        v = "unit" if "unit" in x["reason"] else "non_negative" if "greater than or equal to 0" in x["reason"] else "parse"
        viol.append({"validator": v, "severity": "error", "line": x["line"], "message": x["reason"]})
    # unit consistency: one material at one process should be reported in one canonical unit
    kinds = defaultdict(set)
    for r in rows:
        kinds[(r["process_id"], r["material"])].add(r["unit"])
    for (p, m), us in kinds.items():
        if len(us) > 1:
            viol.append({"validator": "unit", "severity": "warning", "message": f"{p} / {m} reported in several units: {sorted(us)}"})
    # unit plausibility: a period total more than unit_ratio x above or below the median over periods
    totals = defaultdict(lambda: defaultdict(float))
    for r in rows:
        totals[(r["process_id"], r["material"], r["direction"], r["unit"])][r["period"]] += r["quantity"]
    for key, per in totals.items():
        vals = [x for x in per.values() if x > 0]
        if len(vals) < 3:
            continue
        med = _median(vals)
        for period, x in per.items():
            if x > 0 and (x / med > unit_ratio or med / x > unit_ratio):
                viol.append({"validator": "unit_plausibility", "severity": "warning",
                             "message": f"{key[0]} / {key[1]} ({key[2]}) {period}: {x:,.0f} {key[3]} is {x / med:,.1f}x the median "
                                        f"{med:,.0f} over {len(vals)} periods (possible unit slip; threshold {unit_ratio:g}x, ASSUMED)"})
    # balance
    flow = defaultdict(lambda: {"out": 0.0, "in": 0.0, "stock": 0.0, "n": 0})
    for r in rows:
        k = (r["period"], r["material"], r["unit"])
        flow[k][r["direction"]] += r["quantity"]
        flow[k]["n"] += 1
    balance = []
    for (period, material, unit), f in sorted(flow.items()):
        if f["out"] == 0:
            if f["in"] > 0:
                viol.append({"validator": "balance", "severity": "warning",
                             "message": f"{material} {period}: received {f['in']:,.0f} {unit} but nothing produced; cannot be balanced"})
            continue
        if f["in"] == 0 and f["stock"] == 0:
            continue                             # produced but no routing reported: nothing to balance against
        gap = f["out"] - f["in"] - f["stock"]
        pct = round(100 * gap / f["out"], 2)
        balance.append({"period": period, "material": material, "unit": unit, "produced": f["out"], "received": f["in"],
                        "stock": f["stock"], "gap": gap, "gap_pct": pct,
                        "status": "OK" if abs(pct) <= tolerance else "REVIEW"})
    by = defaultdict(int)
    for v in viol:
        by[v["validator"]] += 1
    return {
        "rows_in_upload": rows_total, "facts_accepted": len(rows), "rows_rejected": len(rejected),
        "rows_assumed_missing_provenance": len(assumed), "assumed_rows": assumed,
        "basis_counts": {b: sum(r["basis"] == b for r in rows) for b in ("OBSERVED", "DERIVED", "ASSUMED")},
        "user_upload_source_rows": sum(r["source_doc"] == USER_UPLOAD for r in rows),
        "violations": viol,
        "violations_by_validator": {k: by.get(k, 0) for k in ("provenance", "non_negative", "unit", "unit_plausibility", "balance", "parse")},
        "balance": balance, "balance_flagged": sum(b["status"] == "REVIEW" for b in balance),
        "thresholds": {"tolerance_pct": tolerance, "unit_ratio": unit_ratio},
        "notes": ["Balance is checked per period, material and unit: produced (direction out) vs received (in) and stock. "
                  "A flagged row asks for a records review; it is not a violation.",
                  "The two-reading check (recycled counted inside sold) is not applied to uploads, because it needs to know "
                  "which receiving process is which."],
    }
