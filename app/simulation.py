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


# ----------------------------------------------------------------------------- plausibility
def slag_per_tonne(slag_t, production_t):
    """kg of slag per tonne of product (DERIVED)."""
    return 1000.0 * slag_t / production_t
