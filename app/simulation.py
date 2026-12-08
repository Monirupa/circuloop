"""Simulation-based digital model prototype of slag routing (CircuLoop, Phase 5).

No live plant link: it runs on published annual Form V figures only (or on a CSV in the same shape).

Model (the fallback the project chose because crude steel production is printed for no validation year):
given the printed tonnes GENERATED for a stream and year, simulate the RECYCLED and SOLD tonnes as
    recycled = generated x R,   sold = generated x Q,   unaccounted (Reading A) = generated - recycled - sold
where the shares R and Q are drawn from distributions fitted on the CALIBRATION years only.
Plain Monte Carlo (numpy). Annual totals have no event timing, so a discrete-event model (SimPy) adds nothing.

Fixed before any run (see RESEARCH_NOTES, Phase 5 step 5.2):
  primary distribution: normal, mean and sample s.d. (ddof=1) of the calibration shares, truncated at 0
  secondary distribution (reported, never chosen between): lognormal fitted to log shares
  R and Q drawn independently (three calibration points cannot support a correlation)
  N_DRAWS = 100,000, SEED = 20261208, interval = 5th-95th percentile (90 %), point estimate = median
  baselines: naive = last calibration year's printed tonnes carried forward;
             naive_share = last calibration year's shares x printed generated
All numbers it produces are DERIVED from the inputs and the ASSUMED model form.
"""
import math

import numpy as np

N_DRAWS = 100_000
SEED = 20261208
INTERVAL = (5.0, 95.0)
MEASURES = ("recycled", "sold")


# ----------------------------------------------------------------------------- fitting
def fit(calibration_rows):
    """calibration_rows: list of dicts with stream, period, generated_t, recycled_t, sold_t.
    Returns per stream: shares per year and the fitted parameters of both distributions."""
    out = {}
    for s in sorted({r["stream"] for r in calibration_rows}):
        rows = sorted([r for r in calibration_rows if r["stream"] == s], key=lambda r: r["period"])
        p = {"periods": [r["period"] for r in rows], "n": len(rows)}
        for m in MEASURES:
            sh = np.array([r[f"{m}_t"] / r["generated_t"] for r in rows], dtype=float)
            p[m] = {"shares": sh.tolist(), "mean": float(sh.mean()),
                    "sd": float(sh.std(ddof=1)) if len(sh) > 1 else 0.0}
            pos = sh[sh > 0]
            p[m]["log_mean"] = float(np.log(pos).mean()) if len(pos) else None
            p[m]["log_sd"] = float(np.log(pos).std(ddof=1)) if len(pos) > 1 else 0.0
            p[m]["zeros_in_calibration"] = int((sh == 0).sum())
        last = rows[-1]
        p["last"] = {"period": last["period"], "recycled_t": last["recycled_t"], "sold_t": last["sold_t"],
                     "generated_t": last["generated_t"]}
        out[s] = p
    return out


# ----------------------------------------------------------------------------- simulation
def _draw(par, dist, rng):
    if dist == "normal":
        x = rng.normal(par["mean"], par["sd"], N_DRAWS) if par["sd"] > 0 else np.full(N_DRAWS, par["mean"])
        return np.clip(x, 0, None)                        # a share cannot be negative
    if dist == "lognormal":
        if par["log_mean"] is None:
            return np.zeros(N_DRAWS)
        return rng.lognormal(par["log_mean"], par["log_sd"], N_DRAWS) if par["log_sd"] > 0 else np.full(N_DRAWS, math.exp(par["log_mean"]))
    raise ValueError(dist)


def simulate(generated_t, params, dist="normal", seed=SEED):
    """Monte Carlo for one stream-year. Returns median and 90 % interval of recycled, sold, unaccounted."""
    rng = np.random.default_rng(seed)
    rec = generated_t * _draw(params["recycled"], dist, rng)
    sold = generated_t * _draw(params["sold"], dist, rng)
    una = generated_t - rec - sold
    q = lambda x: {"median": float(np.median(x)), "lo": float(np.percentile(x, INTERVAL[0])),
                   "hi": float(np.percentile(x, INTERVAL[1]))}
    return {"recycled": q(rec), "sold": q(sold), "unaccounted": q(una)}


# ----------------------------------------------------------------------------- validation
def pct_error(sim, printed):
    return None if printed == 0 else 100.0 * (sim - printed) / printed


def validate(calibration_rows, validation_rows, dists=("normal", "lognormal")):
    """validation_rows: dicts with stream, period, version (label), generated_t, recycled_t, sold_t, source.
    Returns rows (one per validation row, stream and measure) and summary metrics."""
    params = fit(calibration_rows)
    rows = []
    for v in validation_rows:
        p = params.get(v["stream"])
        if p is None:
            continue
        printed = {"recycled": v["recycled_t"], "sold": v["sold_t"],
                   "unaccounted": v["generated_t"] - v["recycled_t"] - v["sold_t"]}
        sims = {d: simulate(v["generated_t"], p, d) for d in dists}
        naive = {"recycled": p["last"]["recycled_t"], "sold": p["last"]["sold_t"],
                 "unaccounted": p["last"]["generated_t"] - p["last"]["recycled_t"] - p["last"]["sold_t"]}
        lr, ls = p["last"]["recycled_t"] / p["last"]["generated_t"], p["last"]["sold_t"] / p["last"]["generated_t"]
        naive_share = {"recycled": v["generated_t"] * lr, "sold": v["generated_t"] * ls,
                       "unaccounted": v["generated_t"] * (1 - lr - ls)}
        for m in ("recycled", "sold", "unaccounted"):
            row = {"stream": v["stream"], "period": v["period"], "version": v.get("version", ""),
                   "source": v.get("source", ""), "measure": m, "generated_t": v["generated_t"],
                   "printed_t": printed[m], "naive_t": naive[m], "naive_pct_error": pct_error(naive[m], printed[m]),
                   "naive_share_t": naive_share[m], "naive_share_pct_error": pct_error(naive_share[m], printed[m])}
            for d in dists:
                s = sims[d][m]
                row.update({f"{d}_median_t": s["median"], f"{d}_lo_t": s["lo"], f"{d}_hi_t": s["hi"],
                            f"{d}_pct_error": pct_error(s["median"], printed[m]),
                            f"{d}_inside": s["lo"] <= printed[m] <= s["hi"]})
            rows.append(row)
    return {"params": params, "rows": rows, "dists": list(dists)}


def mape(rows, key, stream, version_filter=None, measures=MEASURES):
    """Mean absolute % error over recycled and sold for one stream; printed zeros are excluded and counted."""
    sel = [r for r in rows if r["stream"] == stream and r["measure"] in measures
           and (version_filter is None or version_filter(r))]
    errs = [abs(r[key]) for r in sel if r[key] is not None]
    return {"mape": (sum(errs) / len(errs)) if errs else None, "n": len(errs),
            "excluded_printed_zero": sum(1 for r in sel if r[key] is None)}


# ----------------------------------------------------------------------------- report
CSV_COLS = ["stream", "period", "version", "source", "measure", "generated_t", "printed_t",
            "normal_median_t", "normal_lo_t", "normal_hi_t", "normal_pct_error", "normal_inside",
            "lognormal_median_t", "lognormal_lo_t", "lognormal_hi_t", "lognormal_pct_error", "lognormal_inside",
            "naive_t", "naive_pct_error", "naive_share_t", "naive_share_pct_error"]


def _f(x, d=0):
    if x is None:
        return "n/a"
    if isinstance(x, bool):
        return "yes" if x else "no"
    return f"{x:,.{d}f}"


def summary(result, version_sets):
    """MAPE and interval coverage per stream for each named set of validation rows."""
    out = []
    for name, keep in version_sets.items():
        for s in sorted({r["stream"] for r in result["rows"]}):
            sel = [r for r in result["rows"] if r["stream"] == s and keep(r)]
            line = {"set": name, "stream": s, "rows": len({(r["period"], r["version"]) for r in sel})}
            for k in [f"{d}_pct_error" for d in result["dists"]] + ["naive_pct_error", "naive_share_pct_error"]:
                m = mape(sel, k, s)
                line[k.replace("_pct_error", "_mape")] = m["mape"]
                line["excluded_printed_zero"] = m["excluded_printed_zero"]
                for meas in MEASURES:   # per-measure breakdown (reporting only; added after the first run)
                    line[k.replace("_pct_error", f"_mape_{meas}")] = mape(sel, k, s, measures=(meas,))["mape"]
            for d in result["dists"]:
                rs = [r for r in sel if r["measure"] in MEASURES]
                line[f"{d}_coverage"] = f"{sum(r[f'{d}_inside'] for r in rs)}/{len(rs)}"
                ru = [r for r in sel if r["measure"] == "unaccounted"]
                line[f"{d}_coverage_unaccounted"] = f"{sum(r[f'{d}_inside'] for r in ru)}/{len(ru)}"
            out.append(line)
    return out


def render_markdown(result, summ, title, banner, context_lines):
    L = [f"# {title}", "", f"**{banner}**", ""] + context_lines + [""]
    L += ["## Fitted on calibration years", "", "| Stream | Share | Calibration values | mean | s.d. |", "|---|---|---|---|---|"]
    for s, p in result["params"].items():
        for m in MEASURES:
            vals = ", ".join(f"{per}: {100 * v:.3f} %" for per, v in zip(p["periods"], p[m]["shares"]))
            L.append(f"| {s} | {m} | {vals} | {100 * p[m]['mean']:.3f} % | {100 * p[m]['sd']:.3f} % |")
    L += ["", "## Validation rows (printed vs simulated; tonnes)", "",
          "Point = median of 100,000 draws; interval = 5th-95th percentile. % error = (simulated - printed) / printed. "
          "'inside' = printed value within the 90 % interval. n/a = printed value 0 (% error undefined).", "",
          "| Stream | Period | Version | Measure | Printed | Normal median [90 % interval] | % err | inside | Lognormal median [90 % interval] | % err | inside | Naive (carried forward) | % err |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in result["rows"]:
        L.append(f"| {r['stream']} | {r['period']} | {r['version']} | {r['measure']} | {_f(r['printed_t'])} | "
                 f"{_f(r['normal_median_t'])} [{_f(r['normal_lo_t'])}, {_f(r['normal_hi_t'])}] | {_f(r['normal_pct_error'], 1)} | {_f(r['normal_inside'])} | "
                 f"{_f(r['lognormal_median_t'])} [{_f(r['lognormal_lo_t'])}, {_f(r['lognormal_hi_t'])}] | {_f(r['lognormal_pct_error'], 1)} | {_f(r['lognormal_inside'])} | "
                 f"{_f(r['naive_t'])} | {_f(r['naive_pct_error'], 1)} |")
    L += ["", "## Summary per stream (recycled and sold; unaccounted coverage shown separately)", "",
          "| Row set | Stream | Years | MAPE normal | MAPE lognormal | MAPE naive | MAPE naive (shares) | Printed zeros excluded | Coverage normal | Coverage lognormal | Unaccounted coverage normal |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in summ:
        L.append(f"| {s['set']} | {s['stream']} | {s['rows']} | {_f(s['normal_mape'], 1)} % | {_f(s['lognormal_mape'], 1)} % | "
                 f"{_f(s['naive_mape'], 1)} % | {_f(s['naive_share_mape'], 1)} % | {s['excluded_printed_zero']} | {s['normal_coverage']} | "
                 f"{s['lognormal_coverage']} | {s['normal_coverage_unaccounted']} |")
    L += ["", "## MAPE by measure", "",
          "| Row set | Stream | Measure | Normal | Lognormal | Naive | Naive (shares) |", "|---|---|---|---|---|---|---|"]
    for s in summ:
        for meas in MEASURES:
            L.append(f"| {s['set']} | {s['stream']} | {meas} | {_f(s[f'normal_mape_{meas}'], 1)} % | {_f(s[f'lognormal_mape_{meas}'], 1)} % | "
                     f"{_f(s[f'naive_mape_{meas}'], 1)} % | {_f(s[f'naive_share_mape_{meas}'], 1)} % |")
    L += ["", "Notes: the unaccounted remainder is not in the MAPE (it can be 0 or change sign, so % error is not meaningful); "
          "its intervals are wide, so its coverage says little. Coverage counts recycled and sold rows inside the 90 % interval."]
    return "\n".join(L) + "\n"


def write_csv(result, path):
    import csv
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLS, extrasaction="ignore")
        w.writeheader()
        w.writerows(result["rows"])


# ----------------------------------------------------------------------------- production-driven model
# Rules fixed in RESEARCH_NOTES Phase 5 step 5.9 before this code was written:
#   generated = production x k (BF: per t hot metal; LD: per t crude steel), k fitted on calibration years,
#   then the routing shares above; same draws, seed and interval.
def _par(values):
    v = np.array(values, dtype=float)
    pos = v[v > 0]
    return {"values": v.tolist(), "mean": float(v.mean()), "sd": float(v.std(ddof=1)) if len(v) > 1 else 0.0,
            "log_mean": float(np.log(pos).mean()) if len(pos) else None,
            "log_sd": float(np.log(pos).std(ddof=1)) if len(pos) > 1 else 0.0}


def fit_intensity(calibration_rows):
    """calibration_rows need production_t. Returns per stream the slag-per-tonne parameters."""
    out = {}
    for s in sorted({r["stream"] for r in calibration_rows}):
        rows = sorted([r for r in calibration_rows if r["stream"] == s], key=lambda r: r["period"])
        p = _par([r["generated_t"] / r["production_t"] for r in rows])
        p["periods"] = [r["period"] for r in rows]
        last = rows[-1]
        p["last"] = {"period": last["period"], "k": last["generated_t"] / last["production_t"],
                     "recycled_share": last["recycled_t"] / last["generated_t"], "sold_share": last["sold_t"] / last["generated_t"]}
        out[s] = p
    return out


def simulate_full(production_t, kpar, routing, dist="normal", seed=SEED):
    """Monte Carlo from production to generated, recycled, sold and unaccounted (Reading A)."""
    rng = np.random.default_rng(seed)
    gen = production_t * _draw(kpar, dist, rng)
    rec = gen * _draw(routing["recycled"], dist, rng)
    sold = gen * _draw(routing["sold"], dist, rng)
    q = lambda x: {"median": float(np.median(x)), "lo": float(np.percentile(x, INTERVAL[0])),
                   "hi": float(np.percentile(x, INTERVAL[1]))}
    return {"generated": q(gen), "recycled": q(rec), "sold": q(sold), "unaccounted": q(gen - rec - sold)}


def validate_full(calibration_rows, validation_rows, dists=("normal", "lognormal")):
    """Rows need stream, period, production_t, generated_t, recycled_t, sold_t (+ version, source)."""
    kp, rp = fit_intensity(calibration_rows), fit(calibration_rows)
    rows = []
    for v in validation_rows:
        s = v["stream"]
        if s not in kp:
            continue
        printed = {"generated": v["generated_t"], "recycled": v["recycled_t"], "sold": v["sold_t"],
                   "unaccounted": v["generated_t"] - v["recycled_t"] - v["sold_t"]}
        sims = {d: simulate_full(v["production_t"], kp[s], rp[s], d) for d in dists}
        last = rp[s]["last"]
        naive = {"generated": last["generated_t"], "recycled": last["recycled_t"], "sold": last["sold_t"],
                 "unaccounted": last["generated_t"] - last["recycled_t"] - last["sold_t"]}
        g = v["production_t"] * kp[s]["last"]["k"]
        ni = {"generated": g, "recycled": g * kp[s]["last"]["recycled_share"], "sold": g * kp[s]["last"]["sold_share"]}
        ni["unaccounted"] = g - ni["recycled"] - ni["sold"]
        for m in ("generated", "recycled", "sold", "unaccounted"):
            row = {"stream": s, "period": v["period"], "version": v.get("version", ""), "source": v.get("source", ""),
                   "variant": v.get("variant", ""), "measure": m, "production_t": v["production_t"], "printed_t": printed[m],
                   "naive_t": naive[m], "naive_pct_error": pct_error(naive[m], printed[m]),
                   "naive_intensity_t": ni[m], "naive_intensity_pct_error": pct_error(ni[m], printed[m])}
            for d in dists:
                x = sims[d][m]
                row.update({f"{d}_median_t": x["median"], f"{d}_lo_t": x["lo"], f"{d}_hi_t": x["hi"],
                            f"{d}_pct_error": pct_error(x["median"], printed[m]), f"{d}_inside": x["lo"] <= printed[m] <= x["hi"]})
            rows.append(row)
    return {"intensity": kp, "routing": rp, "rows": rows, "dists": list(dists)}


# ----------------------------------------------------------------------------- plausibility
def slag_per_tonne(slag_t, production_t):
    """kg of slag per tonne of product (DERIVED)."""
    return 1000.0 * slag_t / production_t
