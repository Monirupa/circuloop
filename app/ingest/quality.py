"""Quality report for an upload: the project's five validators applied to canonical facts.

The rules and thresholds are those of app/consistency.py (provenance, non-negative, unit, unit plausibility,
balance; TOLERANCE_PCT and UNIT_RATIO are imported from there), but applied generically to canonical facts, so
no process or material name is fixed in code.

Several documents may report the same period (e.g. a year in its own statement and again in the next
statement's previous-year column), so balance is computed per SOURCE DOCUMENT and never summed across sources,
and unit plausibility compares per-source period totals.

Balance (generic flow conservation), per source document, period, material and unit:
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


def unit_key_lower(u):
    return "".join(str(u).split()).lower()


def _median(v):
    v = sorted(v)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


SHORT_TON_T = 0.90718474   # 1 US short ton = 2000 lb x 0.45359237 kg/lb, exact by definition


def quality_report(facts, rejected, assumed, rows_total, tolerance=TOLERANCE_PCT, unit_ratio=UNIT_RATIO,
                   unit_overrides=None, override_log=None):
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
    # unit plausibility: a per-source period total more than unit_ratio x above or below the median of all such totals
    totals = defaultdict(lambda: defaultdict(float))
    for r in rows:
        totals[(r["process_id"], r["material"], r["direction"], r["unit"])][(r["period"], r["source_doc"])] += r["quantity"]
    for key, per in totals.items():
        vals = [x for x in per.values() if x > 0]
        if len({p for p, _ in per}) < 3 or not vals:     # no positive total (e.g. printed zeros only): nothing to compare
            continue
        med = _median(vals)
        for (period, src), x in per.items():
            if x > 0 and (x / med > unit_ratio or med / x > unit_ratio):
                viol.append({"validator": "unit_plausibility", "severity": "warning",
                             "message": f"{key[0]} / {key[1]} ({key[2]}) {period} [{src}]: {x:,.0f} {key[3]} is {x / med:,.1f}x the median "
                                        f"{med:,.0f} over {len(vals)} period totals (possible unit slip; threshold {unit_ratio:g}x, ASSUMED)"})
    # balance, per source document (documents reporting the same period are never added together)
    flow = defaultdict(lambda: {"out": 0.0, "in": 0.0, "stock": 0.0, "n": 0})
    for r in rows:
        k = (r["source_doc"], r["period"], r["material"], r["unit"])
        flow[k][r["direction"]] += r["quantity"]
        flow[k]["n"] += 1
    balance = []
    for (src, period, material, unit), f in sorted(flow.items()):
        if f["out"] == 0:
            if f["in"] > 0:
                viol.append({"validator": "balance", "severity": "warning",
                             "message": f"{material} {period} [{src}]: received {f['in']:,.0f} {unit} but nothing produced; cannot be balanced"})
            continue
        if f["in"] == 0 and f["stock"] == 0:
            continue                             # produced but no routing reported: nothing to balance against
        gap = f["out"] - f["in"] - f["stock"]
        pct = round(100 * gap / f["out"], 2)
        balance.append({"source_doc": src, "period": period, "material": material, "unit": unit, "produced": f["out"],
                        "received": f["in"], "stock": f["stock"], "gap": gap, "gap_pct": pct,
                        "status": "OK" if abs(pct) <= tolerance else "REVIEW"})
    # unit overrides confirmed by a person: shown, never hidden
    ov_rows = []
    for o in (unit_overrides or {}).values():
        n = sum(1 for x in (override_log or []) if x["printed"] == o["printed"])
        item = {**o, "rows_affected": n, "status": "unit assumed (UNVERIFIED)"}
        if unit_key_lower(o["printed"]) in ("ton", "tons") and o["to"].strip().lower() in ("t", "tonne", "tonnes"):
            item["if_short_tons"] = (f"If '{o['printed']}' meant US short tons (1 short ton = {SHORT_TON_T} t, exact by definition), "
                                     f"every affected value would be {100 * (1 - SHORT_TON_T):.2f} % lower (about 10 %).")
        ov_rows.append(item)
        viol.append({"validator": "unit_assumed", "severity": "warning",
                     "message": f"unit '{o['printed']}' read as '{o['to']}' on {n} rows ({o['assumption']}; confirmed by "
                                f"{o['confirmed_by']}): unit assumed (UNVERIFIED)" + (f". {item['if_short_tons']}" if 'if_short_tons' in item else "")})
    by = defaultdict(int)
    for v in viol:
        by[v["validator"]] += 1
    return {
        "rows_in_upload": rows_total, "facts_accepted": len(rows), "rows_rejected": len(rejected),
        "rows_assumed_missing_provenance": len(assumed), "assumed_rows": assumed,
        "basis_counts": {b: sum(r["basis"] == b for r in rows) for b in ("OBSERVED", "DERIVED", "ASSUMED")},
        "user_upload_source_rows": sum(r["source_doc"] == USER_UPLOAD for r in rows),
        "violations": viol,
        "violations_by_validator": {k: by.get(k, 0) for k in ("provenance", "non_negative", "unit", "unit_plausibility", "balance", "parse", "unit_assumed")},
        "balance": balance, "balance_flagged": sum(b["status"] == "REVIEW" for b in balance),
        "unit_overrides": ov_rows,
        "thresholds": {"tolerance_pct": tolerance, "unit_ratio": unit_ratio},
        "notes": ["Balance is checked per source document, period, material and unit: produced (direction out) vs received (in) and stock. "
                  "A flagged row asks for a records review; it is not a violation.",
                  "The two-reading check (recycled counted inside sold) is not applied to uploads, because it needs to know "
                  "which receiving process is which."],
    }
