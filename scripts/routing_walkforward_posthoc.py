"""POST-HOC walk-forward exercise for slag routing shares (NOT a validation).

Design fixed in RESEARCH_NOTES Phase 5 step 5.12 before this code. The linear-trend model was proposed after
the validation results showed LD's recycled share falling, so these results are post-hoc and must not be
reported as validation.

For each target year t (FY2022-23 .. FY2025-26), fit on all earlier years only:
  trend       OLS share ~ year index (FY2019-20 = 0); 90 % prediction interval with Student t (n-2 df)
  stationary  mean of earlier years; 90 % interval mean +/- t(n-1) * s * sqrt(1 + 1/n)
  naive       previous year's share (no interval)
Predicted tonnes = predicted share x the year's printed generated. Two histories: FY2023-24 from the FY2023-24
statement (H-FY24) and from the FY2024-25 statement (H-FY25).

Run from the project folder:   .\\venv\\Scripts\\python.exe -I scripts\\routing_walkforward_posthoc.py
Writes results/routing_walkforward_posthoc.md and .csv.
"""
import csv
import math
import sys
from pathlib import Path

from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import consistency as C  # noqa: E402

YEARS = ["2019-20", "2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "2025-26"]
TARGETS = YEARS[3:]
MEASURES = ("recycled", "sold")


def histories():
    res = C.balance(C.load_graph(ROOT / "data" / "kg.json"))["results"]
    pick = {}
    for r in res:
        own = r["statement_fy"] == r["fy"] and r["column"] == "current"
        first = r["fy"] == "2019-20" and r["statement_fy"] == "2020-21"
        if own or first:
            pick.setdefault(("own", r["stream"], r["fy"]), r)
        if r["fy"] == "2023-24" and r["statement_fy"] == "2024-25":
            pick[("fy25", r["stream"], r["fy"])] = r
    out = {}
    for h, alt in (("H-FY24", None), ("H-FY25", "fy25")):
        for s in ("BF", "LD"):
            out[(h, s)] = [pick[(alt, s, y)] if (alt and (alt, s, y) in pick) else pick[("own", s, y)] for y in YEARS]
    return out


def trend(xs, ys, x0):
    n = len(xs)
    xb, yb = sum(xs) / n, sum(ys) / n
    sxx = sum((x - xb) ** 2 for x in xs)
    b = sum((x - xb) * (y - yb) for x, y in zip(xs, ys)) / sxx
    a = yb - b * xb
    p = a + b * x0
    s = math.sqrt(sum((y - (a + b * x)) ** 2 for x, y in zip(xs, ys)) / (n - 2))
    h = stats.t.ppf(0.95, n - 2) * s * math.sqrt(1 + 1 / n + (x0 - xb) ** 2 / sxx)
    return max(p, 0.0), max(p - h, 0.0), max(p + h, 0.0)


def stationary(ys):
    n = len(ys)
    m = sum(ys) / n
    s = math.sqrt(sum((y - m) ** 2 for y in ys) / (n - 1))
    h = stats.t.ppf(0.95, n - 1) * s * math.sqrt(1 + 1 / n)
    return m, max(m - h, 0.0), m + h


rows = []
for (h, s), hist in histories().items():
    for t in TARGETS:
        i = YEARS.index(t)
        past, cur = hist[:i], hist[i]
        xs = list(range(i))
        for m in MEASURES:
            ys = [r[f"{m}_t"] / r["generated_t"] for r in past]
            printed = cur[f"{m}_t"]
            preds = {"trend": trend(xs, ys, i), "stationary": stationary(ys), "naive": (ys[-1], None, None)}
            row = {"history": h, "stream": s, "fy": t, "measure": m, "fitted_on": f"{YEARS[0]}..{YEARS[i - 1]} ({i} years)",
                   "generated_t": cur["generated_t"], "printed_t": printed,
                   "printed_share_pct": round(100 * printed / cur["generated_t"], 3)}
            for k, (p, lo, hi) in preds.items():
                tp = p * cur["generated_t"]
                row[f"{k}_share_pct"] = round(100 * p, 3)
                row[f"{k}_t"] = round(tp)
                row[f"{k}_pct_error"] = None if printed == 0 else round(100 * (tp - printed) / printed, 1)
                if lo is not None:
                    row[f"{k}_lo_t"], row[f"{k}_hi_t"] = round(lo * cur["generated_t"]), round(hi * cur["generated_t"])
                    row[f"{k}_inside"] = lo * cur["generated_t"] <= printed <= hi * cur["generated_t"]
            rows.append(row)

summ = []
for h in ("H-FY24", "H-FY25"):
    for s in ("BF", "LD"):
        for m in ("recycled", "sold", "both"):
            sel = [r for r in rows if r["history"] == h and r["stream"] == s and (m == "both" or r["measure"] == m)]
            line = {"history": h, "stream": s, "measure": m}
            for k in ("trend", "stationary", "naive"):
                e = [abs(r[f"{k}_pct_error"]) for r in sel if r[f"{k}_pct_error"] is not None]
                line[f"{k}_mape"] = round(sum(e) / len(e), 1) if e else None
                if k != "naive":
                    line[f"{k}_coverage"] = f"{sum(r[f'{k}_inside'] for r in sel)}/{len(sel)}"
            line["n_with_error"] = len([r for r in sel if r["trend_pct_error"] is not None])
            summ.append(line)

cols = ["history", "stream", "fy", "measure", "fitted_on", "generated_t", "printed_t", "printed_share_pct",
        "trend_share_pct", "trend_t", "trend_lo_t", "trend_hi_t", "trend_pct_error", "trend_inside",
        "stationary_share_pct", "stationary_t", "stationary_lo_t", "stationary_hi_t", "stationary_pct_error", "stationary_inside",
        "naive_share_pct", "naive_t", "naive_pct_error"]
with open(ROOT / "results" / "routing_walkforward_posthoc.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
fmt = lambda x: "n/a" if x is None else (("yes" if x else "no") if isinstance(x, bool) else f"{x:,}")
L = ["# Routing shares: POST-HOC walk-forward exercise (not a validation)", "",
     "**POST-HOC. The trend model was chosen after seeing the validation results (LD recycled share falling). "
     "These results are not an independent validation and must not be reported as one. The validation results are in "
     "`results/simulation_validation.md` and `results/simulation_validation_production.md`.**", "",
     "Design: RESEARCH_NOTES Phase 5 step 5.12 (written before this code). Each year is predicted from earlier years only. "
     "Shares from Form V (`data/kg.json`); predicted tonnes = share x printed generated. 90 % intervals.", "",
     "## MAPE and interval coverage", "",
     "| History | Stream | Measure | Trend MAPE | Stationary MAPE | Naive MAPE | Trend coverage | Stationary coverage | Years with % error |",
     "|---|---|---|---|---|---|---|---|---|"]
for x in summ:
    L.append(f"| {x['history']} | {x['stream']} | {x['measure']} | {fmt(x['trend_mape'])} % | {fmt(x['stationary_mape'])} % | "
             f"{fmt(x['naive_mape'])} % | {x['trend_coverage']} | {x['stationary_coverage']} | {x['n_with_error']} |")
L += ["", "## Rows", "",
      "| History | Stream | FY | Measure | Fitted on | Printed share | Trend share [90 % tonnes] | % err | Stationary share | % err | Naive share | % err |",
      "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    L.append(f"| {r['history']} | {r['stream']} | {r['fy']} | {r['measure']} | {r['fitted_on']} | {r['printed_share_pct']} % | "
             f"{r['trend_share_pct']} % [{fmt(r['trend_lo_t'])}, {fmt(r['trend_hi_t'])}] | {fmt(r['trend_pct_error'])} | "
             f"{r['stationary_share_pct']} % | {fmt(r['stationary_pct_error'])} | {r['naive_share_pct']} % | {fmt(r['naive_pct_error'])} |")
(ROOT / "results" / "routing_walkforward_posthoc.md").write_text("\n".join(L) + "\n", encoding="utf-8")
for x in summ:
    print(x)
