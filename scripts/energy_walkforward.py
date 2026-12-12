"""Walk-forward evaluation of the energy forecast (UCI DAEWOO Steel data; rules: RESEARCH_NOTES Phase 7 part 5, B1).

Expanding window: first 40 % of rows = first training block; the rest = 5 equal test blocks; fold k trains on all rows
before its block. Hyperparameters are chosen inside each fold's training rows only (inner validation = last 20 % of
them, by time). Test blocks choose nothing. Baselines: persistence (lag1), seasonal naive (lag96), linear regression on
the same features, calendar-only (training mean by weekday and 15-minute slot).
Run twice (B2): ordering A = app.prep.load (unchanged); ordering B = each 00:00 row moved to the start of the next day.

Run:  venv\\Scripts\\python.exe -I scripts\\energy_walkforward.py
Writes results/energy_walkforward.md, results/energy_walkforward.csv, results/energy_walkforward_folds.json and
models/walkforward/<ordering>_fold<k>.joblib (git-ignored; not used by the app).
"""
import hashlib
import itertools
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import prep  # noqa: E402  (app/prep.py, not changed)

TARGET, FEATURES = prep.TARGET, prep.FEATURES
SEED = 42
GRID = [dict(learning_rate=lr, max_iter=it, max_leaf_nodes=ml)
        for lr, it, ml in itertools.product([0.05, 0.1], [200, 400], [15, 31])]
FIRST, N_FOLDS, INNER, DEV_X = 0.40, 5, 0.20, 2.0
OUT = ROOT / "results"
MODELS = ROOT / "models" / "walkforward"


def load_a():
    import os
    cwd = os.getcwd()
    os.chdir(ROOT)                                # prep.load reads a relative path
    try:
        return prep.load()
    finally:
        os.chdir(cwd)


def load_b():
    """Alternative reading: each 00:00 row is the end of its labelled day, i.e. the start of the next day."""
    d = pd.read_csv(ROOT / "data/raw/Steel_industry_data.csv")
    d["date"] = pd.to_datetime(d["date"], dayfirst=True)
    mid = (d["date"].dt.hour == 0) & (d["date"].dt.minute == 0)
    d.loc[mid, "date"] = d.loc[mid, "date"] + pd.Timedelta(days=1)
    d = d.sort_values("date").reset_index(drop=True)
    d["hour"] = d["date"].dt.hour + d["date"].dt.minute / 60
    d["dow"] = d["date"].dt.day_of_week
    d["weekend"] = (d["dow"] >= 5).astype(int)
    d["lag1"] = d[TARGET].shift(1)
    d["lag4"] = d[TARGET].shift(4)
    d["lag96"] = d[TARGET].shift(96)
    d["roll4"] = d[TARGET].shift(1).rolling(4).mean()
    return d.dropna().reset_index(drop=True), int(mid.sum())


def folds(n):
    first = int(n * FIRST)
    b = (n - first) // N_FOLDS
    return [(first + k * b, first + (k + 1) * b) for k in range(N_FOLDS)], n - first - N_FOLDS * b


def metrics(y, p):
    return {"mae": float(mean_absolute_error(y, p)), "rmse": float(np.sqrt(mean_squared_error(y, p))), "r2": float(r2_score(y, p))}


def calendar_mean(train, test):
    slot = lambda d: (d["dow"].astype(int), (d["hour"] * 4).round().astype(int))
    g = train.groupby(list(slot(train)))[TARGET].mean()
    keys = list(zip(*slot(test)))
    return np.array([g.get(k, train[TARGET].mean()) for k in keys], dtype=float)


def run(d, label):
    bounds, unused = folds(len(d))
    rows, info = [], []
    MODELS.mkdir(parents=True, exist_ok=True)
    for k, (a, b) in enumerate(bounds, start=1):
        tr, te = d.iloc[:a], d.iloc[a:b]
        assert tr.index.max() < te.index.min()                    # training strictly before the test block
        cut = int(len(tr) * (1 - INNER))
        itr, iva = tr.iloc[:cut], tr.iloc[cut:]
        scores = []
        for g in GRID:                                            # chosen on inner validation only
            m = HistGradientBoostingRegressor(random_state=SEED, early_stopping=False, **g).fit(itr[FEATURES], itr[TARGET])
            scores.append(mean_absolute_error(iva[TARGET], m.predict(iva[FEATURES])))
        best = GRID[int(np.argmin(scores))]
        inner_mae = float(min(scores))
        model = HistGradientBoostingRegressor(random_state=SEED, early_stopping=False, **best).fit(tr[FEATURES], tr[TARGET])
        path = MODELS / f"{label}_fold{k}.joblib"
        joblib.dump(model, path)
        y = te[TARGET].to_numpy()
        preds = {"HistGradientBoosting": model.predict(te[FEATURES]),
                 "persistence (lag1)": te["lag1"].to_numpy(),
                 "seasonal naive (lag96)": te["lag96"].to_numpy(),
                 "linear regression": LinearRegression().fit(tr[FEATURES], tr[TARGET]).predict(te[FEATURES]),
                 "calendar-only": calendar_mean(tr, te)}
        flags = np.abs(y - preds["HistGradientBoosting"]) > DEV_X * inner_mae
        for name, p in preds.items():
            rows.append({"ordering": label, "fold": k, "model": name, **metrics(y, p), "n_test": len(te)})
        info.append({"ordering": label, "fold": k, "train_rows": int(a), "test_rows": int(b - a),
                     "train_period": f"{d['date'].iloc[0]} .. {d['date'].iloc[a - 1]}",
                     "test_period": f"{d['date'].iloc[a]} .. {d['date'].iloc[b - 1]}",
                     "chosen": best, "inner_val_mae": {json.dumps(g): float(s) for g, s in zip(GRID, scores)},
                     "threshold_kwh": DEV_X * inner_mae, "flag_rate": float(flags.mean()), "flags": int(flags.sum()),
                     "model_file": str(path.relative_to(ROOT)).replace("\\", "/"),
                     "model_sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    return rows, info, unused


def summary(rows):
    df = pd.DataFrame(rows)
    return df.groupby(["ordering", "model"]).agg(mae_mean=("mae", "mean"), mae_sd=("mae", "std"), mae_min=("mae", "min"),
                                                 mae_max=("mae", "max"), rmse_mean=("rmse", "mean"), r2_mean=("r2", "mean"),
                                                 r2_min=("r2", "min"), r2_max=("r2", "max")).reset_index()


def main():
    t0 = datetime.now()
    da = load_a()
    db, moved = load_b()
    ra, ia, ua = run(da, "A")
    rb, ib, ub = run(db, "B")
    rows, info = ra + rb, ia + ib
    pd.DataFrame(rows).to_csv(OUT / "energy_walkforward.csv", index=False)
    (OUT / "energy_walkforward_folds.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    s = summary(rows)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    f = lambda x, n=3: f"{x:.{n}f}"
    L = ["# Energy forecast: walk-forward evaluation (UCI DAEWOO Steel data)", "",
         f"Generated {t0:%Y-%m-%d %H:%M} by `scripts/energy_walkforward.py` at commit `{commit}`. Rules fixed before the run "
         "(RESEARCH_NOTES Phase 7 part 5, B1). Data: UCI Steel Industry Energy Consumption (DAEWOO Steel, Korea, CC BY 4.0) "
         "- a different plant from the Tata slag data. Seed 42. Test blocks chose nothing.", "",
         f"- Ordering A: `app.prep.load()` ({len(da):,} rows). Ordering B: each 00:00 row moved to the next day "
         f"({moved} rows moved; {len(db):,} rows). Unused tail rows: A {ua}, B {ub}.",
         f"- Grid ({len(GRID)} points, chosen per fold on the last 20 % of the fold's training rows): {GRID}", "",
         "## Fold table (MAE / RMSE in kWh per 15 min; R2)", "",
         "| Ordering | Fold | Train rows | Test period | Chosen (lr, iter, leaves) | Model | MAE | RMSE | R2 |", "|---|---|---|---|---|---|---|---|---|"]
    by = {(i["ordering"], i["fold"]): i for i in info}
    for r in rows:
        i = by[(r["ordering"], r["fold"])]
        ch = i["chosen"]
        L.append(f"| {r['ordering']} | {r['fold']} | {i['train_rows']:,} | {i['test_period']} | "
                 f"{ch['learning_rate']}, {ch['max_iter']}, {ch['max_leaf_nodes']} | {r['model']} | {f(r['mae'])} | {f(r['rmse'])} | {f(r['r2'])} |")
    L += ["", "## Mean and spread across the 5 folds", "",
          "| Ordering | Model | MAE mean | MAE s.d. | MAE min | MAE max | RMSE mean | R2 mean | R2 min | R2 max |", "|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in s.iterrows():
        L.append(f"| {r['ordering']} | {r['model']} | {f(r['mae_mean'])} | {f(r['mae_sd'])} | {f(r['mae_min'])} | {f(r['mae_max'])} | "
                 f"{f(r['rmse_mean'])} | {f(r['r2_mean'])} | {f(r['r2_min'])} | {f(r['r2_max'])} |")
    L += ["", "## Anomaly flag rate (|error| > 2 x the fold model's inner-validation MAE)", "",
          "| Ordering | Fold | Threshold (kWh) | Flags | Flag rate |", "|---|---|---|---|---|"]
    for i in info:
        L.append(f"| {i['ordering']} | {i['fold']} | {f(i['threshold_kwh'], 2)} | {i['flags']} | {100 * i['flag_rate']:.2f} % |")
    L += ["", "No labelled anomalies exist in this dataset, so no detection rate can be claimed; the flag rate only says how "
          "often the rule fires."]
    # reading the results, generated from the numbers
    def mae(o, m):
        return float(s[(s.ordering == o) & (s.model == m)]["mae_mean"].iloc[0])
    L += ["", "## Reading the results", ""]
    for o in ("A", "B"):
        hgb = mae(o, "HistGradientBoosting")
        others = {m: mae(o, m) for m in s[s.ordering == o]["model"] if m != "HistGradientBoosting"}
        best_b = min(others, key=others.get)
        worse = [m for m, v in others.items() if v < hgb]
        L.append(f"- Ordering {o}: HistGradientBoosting mean MAE {hgb:.3f}; best baseline {best_b} {others[best_b]:.3f}. "
                 + (f"**The model is worse than: {', '.join(worse)}.**" if worse else
                    f"The model beats every baseline on mean MAE, by {100 * (1 - hgb / others[best_b]):.1f} % against the best one."))
        sd = float(s[(s.ordering == o) & (s.model == "HistGradientBoosting")]["mae_sd"].iloc[0])
        lo = float(s[(s.ordering == o) & (s.model == "HistGradientBoosting")]["mae_min"].iloc[0])
        hi = float(s[(s.ordering == o) & (s.model == "HistGradientBoosting")]["mae_max"].iloc[0])
        L.append(f"  - Fold-to-fold spread of the model's MAE: {lo:.3f} to {hi:.3f} kWh (s.d. {sd:.3f}).")
    da_, db_ = mae("A", "HistGradientBoosting"), mae("B", "HistGradientBoosting")
    L.append(f"- 00:00 sensitivity: model mean MAE A {da_:.3f} vs B {db_:.3f} ({100 * (db_ - da_) / da_:+.1f} %). The ranking of "
             "models is " + ("the same" if list(s[s.ordering == 'A'].sort_values('mae_mean')['model']) ==
                              list(s[s.ordering == 'B'].sort_values('mae_mean')['model']) else "**different**") + " under A and B.")
    L.append("- These numbers describe one year of one plant's data replayed offline; nothing here is validated at a live plant.")
    (OUT / "energy_walkforward.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    for p in ("energy_walkforward.md", "energy_walkforward.csv", "energy_walkforward_folds.json"):
        print(p, hashlib.sha256((OUT / p).read_bytes()).hexdigest())
    print("runtime", datetime.now() - t0)


if __name__ == "__main__":
    main()
