"""Forecasting for any uploaded series (B6). Rule fixed in RESEARCH_NOTES Phase 7 part 5, B1, before this code:

  n < 30        simple methods only: last value, mean of earlier points, linear trend (with a prediction interval),
                and last-period share for share series; chosen by rolling-origin one-step MAE on the earlier points only
  30 <= n <= 200  the simple methods plus linear regression with calendar terms (only if the periods are dates)
  n > 200       HistGradientBoosting with lag and calendar features (never on a few annual points)
Every forecast is ASSUMED (it extrapolates). "too_short_to_trust" is set when n < 5 (threshold chosen by Claude).

Series of an upload (from the network, per printed version set; see app/sim/engine.py):
  <stream>|generated               tonnes generated per period
  <stream>|<route>                 tonnes received by a destination per period
  <stream>|<route>|share           route tonnes / generated tonnes per period
"""
import math
import re

import numpy as np
import pandas as pd

from sim.engine import collect_streams, natural_key, pick, version_sets

SIMPLE = ("last value", "mean of earlier points", "linear trend", "last-period share")
TOO_SHORT = 5
Z90 = 1.6448536269514722          # standard normal 95th percentile (two-sided 90 % interval)


def _series(G):
    S = collect_streams(G)
    vsets = version_sets(S)
    out = {}
    for vi, vset in enumerate(vsets):
        tag = "" if len(vsets) == 1 else f"@v{vi + 1}"
        for s, info in S.items():
            periods = sorted(info["versions"], key=natural_key)
            pts = [(p, pick(info, p, vset)) for p in periods]
            pts = [(p, v) for p, v in pts if v is not None]
            out[f"{s}|generated{tag}"] = {"kind": "tonnes", "unit": info["unit"], "version_set": vset["label"],
                                          "points": [(p, v["generated"]) for p, v in pts]}
            for r in info["routes"]:
                q = [(p, v["routes"][r]) for p, v in pts if r in v["routes"]]
                out[f"{s}|{r}{tag}"] = {"kind": "tonnes", "unit": info["unit"], "version_set": vset["label"], "points": q}
                sh = [(p, v["routes"][r] / v["generated"]) for p, v in pts if r in v["routes"] and v["generated"] > 0]
                out[f"{s}|{r}|share{tag}"] = {"kind": "share", "unit": "fraction", "version_set": vset["label"], "points": sh}
    return out


def list_series(G):
    return [{"series": k, "kind": v["kind"], "unit": v["unit"], "version_set": v["version_set"], "length": len(v["points"]),
             "method_class": method_class(len(v["points"]))} for k, v in sorted(_series(G).items())]


def method_class(n):
    return "simple" if n < 30 else ("simple + linear with calendar terms" if n <= 200 else "HistGradientBoosting with lags and calendar")


def _simple_candidates(kind):
    """For share series "last-period share" replaces "last value" (the same calculation, named as in Phase 5)."""
    if kind == "share":
        return ["last-period share", "mean of earlier points", "linear trend"]
    return ["last value", "mean of earlier points", "linear trend"]


def _predict_simple(method, y):
    """One-step forecast from the earlier points y (and its interval half-width if the method gives one)."""
    y = np.asarray(y, dtype=float)
    if method in ("last value", "last-period share"):
        return float(y[-1]), None
    if method == "mean of earlier points":
        return float(y.mean()), None
    if method == "linear trend":
        n = len(y)
        if n < 3:
            return None, None
        x = np.arange(n, dtype=float)
        b, a = np.polyfit(x, y, 1)
        resid = y - (a + b * x)
        s = math.sqrt(float((resid ** 2).sum()) / (n - 2))
        x0 = float(n)
        se = s * math.sqrt(1 + 1 / n + (x0 - x.mean()) ** 2 / float(((x - x.mean()) ** 2).sum()))
        from scipy import stats
        return float(a + b * x0), float(stats.t.ppf(0.95, n - 2) * se)
    raise ValueError(method)


def _rolling_origin(method, y, start):
    errs = []
    for t in range(start, len(y)):
        p, _ = _predict_simple(method, y[:t])
        if p is not None:
            errs.append(y[t] - p)
    return errs


def _as_dates(periods):
    try:
        d = pd.to_datetime(pd.Series(periods), errors="raise")
        return d if d.notna().all() else None
    except Exception:
        return None


def forecast(G, series_id, series_map=None):
    """series_map: the result of _series(G), to avoid recomputing it for every series (same output)."""
    r = _forecast(G, series_id, series_map)
    raw = r.get("forecast_raw", r.get("forecast"))
    r.setdefault("forecast_raw", raw)
    if raw is not None and raw < 0:
        r["display_note"] = "forecast was negative; shown as 0"
    return r


def _forecast(G, series_id, series_map=None):
    ser = (series_map if series_map is not None else _series(G)).get(series_id)
    if ser is None:
        raise KeyError(f"unknown series {series_id!r}")
    periods = [p for p, _ in ser["points"]]
    y = np.array([v for _, v in ser["points"]], dtype=float)
    n = len(y)
    base = {"series": series_id, "unit": ser["unit"], "kind": ser["kind"], "version_set": ser["version_set"], "length": n,
            "periods": periods, "method_class": method_class(n), "evidence": "ASSUMED",
            "too_short_to_trust": n < TOO_SHORT, "note": "Every forecast extrapolates and is ASSUMED.",
            "last_value": float(y[-1]) if n else None}
    if n < 2:
        return {**base, "forecast": float(y[-1]) if n else None, "interval_90": None, "method": "last value" if n else None,
                "selection": "fewer than 2 points: no method can be compared"}
    if n > 200:
        return {**base, **_boosting(periods, y)}
    cands = _simple_candidates(ser["kind"])
    start = 3 if n >= 4 else 1                   # origins need >= 3 earlier points for a trend; fewer: compare what can be
    scores = {}
    for m in cands:
        e = _rolling_origin(m, y, start)
        if e:
            scores[m] = (float(np.mean(np.abs(e))), e)
    cal = None
    if 30 <= n <= 200:
        cal = _calendar_linear(periods, y)
        if cal:
            scores["linear with calendar terms"] = (cal["mae"], cal["errors"])
    if not scores:
        m = "last value"
        p, _ = _predict_simple(m, y)
        return {**base, "forecast": p, "interval_90": None, "method": m, "selection": "no rolling-origin errors available"}
    m = min(scores, key=lambda k: (scores[k][0], (list(cands) + ["linear with calendar terms"]).index(k)))
    if m == "linear with calendar terms":
        p, half = cal["forecast"], None
    else:
        p, half = _predict_simple(m, y)
    errs = np.array(scores[m][1])
    if half is None:
        half = float(np.quantile(np.abs(errs), 0.90)) if len(errs) >= 5 else (Z90 * float(np.std(errs, ddof=1)) if len(errs) >= 2 else None)
    lo, hi = (None, None) if half is None else (p - half, p + half)
    if lo is not None and lo < 0:
        lo = 0.0                                 # tonnes and shares cannot be negative
    return {**base, "forecast": max(p, 0.0), "forecast_raw": p, "interval_90": None if lo is None else [lo, hi], "method": m,
            "selection": {k: v[0] for k, v in scores.items()}, "selection_rule": "lowest rolling-origin one-step MAE on earlier points only"}


def _calendar_linear(periods, y):
    d = _as_dates(periods)
    if d is None:
        return None
    from sklearn.linear_model import LinearRegression
    X = pd.get_dummies(d.dt.month.astype(str), prefix="m").assign(t=np.arange(len(y)))
    errs = []
    start = max(len(y) // 2, X.shape[1] + 2)
    for t in range(start, len(y)):
        f = LinearRegression().fit(X.iloc[:t], y[:t])
        errs.append(float(y[t] - f.predict(X.iloc[[t]])[0]))
    if not errs:
        return None
    nxt = X.iloc[[-1]].copy()
    nxt["t"] = len(y)
    f = LinearRegression().fit(X, y)
    return {"mae": float(np.mean(np.abs(errs))), "errors": errs, "forecast": float(f.predict(nxt)[0])}


def _boosting(periods, y):
    from sklearn.ensemble import HistGradientBoostingRegressor
    df = pd.DataFrame({"y": y})
    for k in (1, 2, 3):
        df[f"lag{k}"] = df["y"].shift(k)
    d = _as_dates(periods)
    if d is not None:
        df["month"], df["dow"], df["hour"] = d.dt.month.values, d.dt.dayofweek.values, d.dt.hour.values
    df = df.dropna()
    cut = int(len(df) * 0.8)
    feats = [c for c in df.columns if c != "y"]
    m = HistGradientBoostingRegressor(random_state=42).fit(df[feats].iloc[:cut], df["y"].iloc[:cut])
    errs = df["y"].iloc[cut:].to_numpy() - m.predict(df[feats].iloc[cut:])
    m = HistGradientBoostingRegressor(random_state=42).fit(df[feats], df["y"])
    nxt = {f"lag{k}": y[-k] for k in (1, 2, 3)}
    if d is not None:
        step = d.iloc[-1] - d.iloc[-2]
        t = d.iloc[-1] + step
        nxt.update(month=t.month, dow=t.dayofweek, hour=t.hour)
    p = float(m.predict(pd.DataFrame([nxt])[feats])[0])
    half = float(np.quantile(np.abs(errs), 0.90))
    return {"forecast": max(p, 0.0), "forecast_raw": p, "interval_90": [max(p - half, 0.0), p + half], "method": "HistGradientBoosting (lags 1-3"
            + (", calendar)" if d is not None else ", no calendar: periods are not dates)"),
            "selection": f"rule: n > 200; interval from the last 20 % held out in time order ({len(errs)} errors)"}
