"""SHAP explanations of the walk-forward energy model (B5). UCI DAEWOO Steel data only.

Model: the last fold's model of ordering A (models/walkforward/A_fold5.joblib, from scripts/energy_walkforward.py).
Global importance = mean |SHAP| over the fold-5 test block. Per-prediction SHAP for any row of that test block, and for
every flagged anomaly (|actual - forecast| > 2 x the fold model's inner-validation MAE; rule B1).
SHAP shows which inputs the model uses for a prediction; it does not show what causes energy use.
"""
import json
import sys
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
MODEL = ROOT / "models" / "walkforward" / "A_fold5.joblib"
FOLDS = ROOT / "results" / "energy_walkforward_folds.json"


@lru_cache(maxsize=1)
def _setup():
    sys.path.insert(0, str(ROOT / "scripts"))
    import energy_walkforward as W
    import shap
    d = W.load_a()
    bounds, _ = W.folds(len(d))
    a, b = bounds[-1]
    model = joblib.load(MODEL)
    info = next(i for i in json.loads(FOLDS.read_text(encoding="utf-8")) if i["ordering"] == "A" and i["fold"] == len(bounds))
    te = d.iloc[a:b]
    X = te[W.FEATURES]
    explainer = shap.TreeExplainer(model)
    sv = explainer.shap_values(X)
    pred = model.predict(X)
    return {"W": W, "d": d, "a": a, "b": b, "X": X, "sv": np.asarray(sv), "base": float(np.ravel(explainer.expected_value)[0]),
            "pred": pred, "actual": te[W.TARGET].to_numpy(), "threshold": float(info["threshold_kwh"])}


def global_importance():
    s = _setup()
    imp = np.abs(s["sv"]).mean(axis=0)
    order = np.argsort(-imp)
    return [{"feature": s["X"].columns[i], "mean_abs_shap_kwh": float(imp[i])} for i in order]


def explain_index(index):
    """index = row position in app.prep.load() (ordering A); must lie in the last fold's test block."""
    s = _setup()
    if not (s["a"] <= index < s["b"]):
        raise IndexError(f"index must be in the last fold's test block [{s['a']}, {s['b'] - 1}]")
    j = index - s["a"]
    row = s["X"].iloc[j]
    contrib = sorted(({"feature": f, "value": float(row[f]), "shap_kwh": float(s["sv"][j][k])} for k, f in enumerate(s["X"].columns)),
                     key=lambda x: -abs(x["shap_kwh"]))
    err = float(s["actual"][j] - s["pred"][j])
    return {"index": int(index), "timestamp": str(s["d"]["date"].iloc[index]), "base_value_kwh": s["base"],
            "prediction_kwh": float(s["pred"][j]), "actual_kwh": float(s["actual"][j]), "error_kwh": err,
            "flagged": bool(abs(err) > s["threshold"]), "threshold_kwh": s["threshold"], "contributions": contrib,
            "check": "base_value + sum(shap) = prediction (within float tolerance)",
            "note": "SHAP shows what the model uses for this prediction, not what causes energy use. Data: UCI DAEWOO Steel (Korea)."}


def flagged_indices():
    s = _setup()
    return [int(s["a"] + j) for j in np.where(np.abs(s["actual"] - s["pred"]) > s["threshold"])[0]]
