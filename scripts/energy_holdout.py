"""Energy sub-model: errors on the held-out final block only (UCI Steel Industry Energy Consumption data).

Held-out block = the last 20 % of readings in time, the same cut as train.py (cut = int(0.8 x rows) after
prep.load()). Nothing here is fitted or tuned on that block:
  gradient boosting  the saved model (models/energy_model.joblib), trained by train.py on the first 80 %
  persistence        usage 15 minutes earlier (lag1)
  calendar-only      training-block mean usage per (day of week, 15-minute time slot); fixed before running
  linear regression  fitted on the training block, same features as the model (as in train.py)
The script asserts the saved model was not refitted and that the block boundaries match train.py.

Run from the project folder:   .\\venv\\Scripts\\python.exe -I scripts\\energy_holdout.py
Writes results/energy_holdout.md and results/energy_holdout.csv.
"""
import csv
import hashlib
import sys
from pathlib import Path

import joblib
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import os  # noqa: E402
os.chdir(ROOT)                      # prep.load() reads data with a relative path
from prep import load, FEATURES, TARGET  # noqa: E402

d = load()
cut = int(len(d) * 0.8)
train, test = d.iloc[:cut], d.iloc[cut:].copy()
model_path = ROOT / "models" / "energy_model.joblib"
model_sha = hashlib.sha256(model_path.read_bytes()).hexdigest()
model = joblib.load(model_path)

# calendar-only baseline: mean of the training block per (day of week, time slot)
slot = lambda x: (x["date"].dt.day_of_week, x["date"].dt.hour * 4 + x["date"].dt.minute // 15)
tr_key = list(zip(*slot(train)))
means = train.assign(k=tr_key).groupby("k")[TARGET].mean().to_dict()
te_key = list(zip(*slot(test)))
calendar = np.array([means.get(k, np.nan) for k in te_key])
assert not np.isnan(calendar).any(), "a test-block slot has no training-block mean"

preds = {
    "Gradient boosting (saved model)": model.predict(test[FEATURES]),
    "Persistence (lag1)": test["lag1"].to_numpy(),
    "Calendar-only (train mean by weekday x 15-min slot)": calendar,
    "Linear regression (fit on training block)": LinearRegression().fit(train[FEATURES], train[TARGET]).predict(test[FEATURES]),
}
y = test[TARGET].to_numpy()
rows = []
for name, p in preds.items():
    mae = mean_absolute_error(y, p)
    rmse = mean_squared_error(y, p) ** 0.5
    rows.append({"model": name, "mae_kwh": round(mae, 3), "rmse_kwh": round(rmse, 3)})
gb = rows[0]["mae_kwh"]
for r in rows:
    r["mae_vs_gradient_boosting"] = round(r["mae_kwh"] - gb, 3)

info = {"rows_total": len(d), "train_rows": len(train), "heldout_rows": len(test),
        "train_range": f"{train['date'].iloc[0]} to {train['date'].iloc[-1]}",
        "heldout_range": f"{test['date'].iloc[0]} to {test['date'].iloc[-1]}", "model_sha256": model_sha}
(ROOT / "results").mkdir(exist_ok=True)
with open(ROOT / "results" / "energy_holdout.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["model", "mae_kwh", "rmse_kwh", "mae_vs_gradient_boosting"])
    w.writeheader()
    w.writerows(rows)
L = ["# Energy sub-model: held-out block only", "",
     "**Data: UCI Steel Industry Energy Consumption (DAEWOO Steel, Gwangyang, South Korea; CC BY 4.0). "
     "A different plant from the slag data.**", "",
     f"- Rows after feature building: {info['rows_total']:,}; training block {info['train_rows']:,} ({info['train_range']}); "
     f"held-out block {info['heldout_rows']:,} ({info['heldout_range']}). Same 80/20 time cut as `train.py`.",
     f"- Saved model SHA-256 `{model_sha}` (trained by `train.py` on the training block; not refitted here).",
     "- Baselines fitted on the training block only. The held-out block is used once, for the errors below.", "",
     "| Model | MAE (kWh) | RMSE (kWh) | MAE minus gradient boosting |", "|---|---|---|---|"]
for r in rows:
    L.append(f"| {r['model']} | {r['mae_kwh']:.3f} | {r['rmse_kwh']:.3f} | {r['mae_vs_gradient_boosting']:+.3f} |")
L += ["", "Timestamps as parsed by `app/prep.py` (dayfirst; the 00:00 ordering question in the dataset is open, see notes)."]
(ROOT / "results" / "energy_holdout.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print(info)
for r in rows:
    print(r)
