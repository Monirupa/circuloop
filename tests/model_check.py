"""Shared check for the protected energy model (Phase 8F).

Locally the saved model must be the original file (SHA-256 starting cf45e8d1). A fresh checkout has no model: train.py
re-creates one with the same metrics but different pickle bytes. With CIRCULOOP_RETRAINED_MODEL=1 (README "First run"),
the check instead requires that the retrained model reproduces the recorded holdout MAE in results/energy_holdout.csv
(same split and rounding as train.py). Without the variable, a different model file fails as before.
"""
import csv
import hashlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORIGINAL = "cf45e8d1"


def model_unchanged():
    p = ROOT / "models" / "energy_model.joblib"
    if hashlib.sha256(p.read_bytes()).hexdigest().startswith(ORIGINAL):
        return True
    if os.environ.get("CIRCULOOP_RETRAINED_MODEL") != "1":
        return False
    import joblib
    from sklearn.metrics import mean_absolute_error
    sys.path.insert(0, str(ROOT / "app"))
    cwd = os.getcwd()
    os.chdir(ROOT)
    try:
        from prep import FEATURES, TARGET, load
        d = load()
    finally:
        os.chdir(cwd)
    test = d.iloc[int(len(d) * 0.8):]
    mae = mean_absolute_error(test[TARGET], joblib.load(p).predict(test[FEATURES]))
    with open(ROOT / "results" / "energy_holdout.csv", newline="", encoding="utf-8") as fh:
        rec = next(r for r in csv.DictReader(fh) if r["model"].startswith("Gradient boosting"))
    return f"{mae:.3f}" == rec["mae_kwh"]
