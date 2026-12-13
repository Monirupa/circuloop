"""Forecasting tests (Phase 7 part 5). Run: venv\\Scripts\\python.exe -m unittest discover -s tests
The SHAP tests need the fold models made by scripts/energy_walkforward.py (models/walkforward/, git-ignored); they are
skipped, with the reason, when those files are absent."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "scripts"))

import energy_walkforward as W  # noqa: E402
from forecast.generic import _predict_simple, _series, forecast, list_series, method_class  # noqa: E402
from graph.builder import build_network, load_canonical_csv  # noqa: E402

# tracked text files are hashed with LF line endings (git may convert them on checkout); data files and models as they are
sha = lambda p: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n") if p.suffix in (".py", ".html", ".css", ".yaml", ".md")
                               else p.read_bytes()).hexdigest()
FOLD5 = ROOT / "models/walkforward/A_fold5.joblib"


sys.path.insert(0, str(Path(__file__).resolve().parent))
from model_check import model_unchanged  # noqa: E402

class TestWalkForwardSplit(unittest.TestCase):
    def test_folds_never_use_test_rows_to_choose(self):
        n = 34944
        bounds, unused = W.folds(n)
        self.assertEqual(len(bounds), 5)
        self.assertEqual(bounds[0][0], int(n * 0.40))                       # first training block = 40 %
        self.assertEqual(len({b - a for a, b in bounds}), 1)                # equal test blocks
        for a, b in bounds:
            cut = int(a * (1 - W.INNER))
            self.assertLess(cut, a)                                         # inner validation lies inside training rows
        self.assertLess(unused, 5)
        info = json.loads((ROOT / "results/energy_walkforward_folds.json").read_text(encoding="utf-8"))
        for i in info:                                                      # the chosen point is the inner-validation minimum
            scores = {k: v for k, v in i["inner_val_mae"].items()}
            self.assertEqual(json.loads(min(scores, key=scores.get)), i["chosen"])


class TestMethodRule(unittest.TestCase):
    def test_rule_by_length(self):
        self.assertEqual(method_class(7), "simple")
        self.assertEqual(method_class(29), "simple")
        self.assertEqual(method_class(30), "simple + linear with calendar terms")
        self.assertEqual(method_class(200), "simple + linear with calendar terms")
        self.assertIn("HistGradientBoosting", method_class(201))

    def test_annual_slag_never_boosting_and_phase5_last_share(self):
        G = build_network(load_canonical_csv(ROOT / "data/samples/tata_formv_as_upload.csv"))
        for s in list_series(G):
            r = forecast(G, s["series"])
            self.assertNotIn("Boosting", r["method"] or "")
            self.assertEqual(r["evidence"], "ASSUMED")
        G2 = build_network([f for f in load_canonical_csv(ROOT / "data/samples/tata_formv_as_upload.csv") if f["period"] <= "2021-22"])
        key = next(s["series"] for s in list_series(G2) if s["series"].startswith("bof_slag:ld_slag|Use:Sold|share"))
        last = _predict_simple("last-period share", [v for _, v in _series(G2)[key]["points"]])[0]
        self.assertEqual(round(100 * last, 3), 95.020)                     # FY2021-22 share in results/simulation_validation.md

    def test_no_negative_forecasts(self):
        for path in ("tata_formv_as_upload.csv", "synthetic_factory.csv"):
            G = build_network(load_canonical_csv(ROOT / "data/samples" / path))
            for s in list_series(G):
                r = forecast(G, s["series"])
                if r["forecast"] is not None:
                    self.assertGreaterEqual(r["forecast"], 0)
                if r["interval_90"]:
                    self.assertGreaterEqual(r["interval_90"][0], 0)

    def test_short_series_flag(self):
        G = build_network([{"period": f"P{i}", "process_id": "Main Steel Works", "material": "Mill Scale", "direction": "out",
                            "quantity": q, "unit": "t", "basis": "OBSERVED", "source_doc": "d", "page": "1", "note": None}
                           for i, q in ((1, 10.0), (2, 12.0), (3, 11.0))])
        r = forecast(G, "mill_scale:mill_scale|generated")
        self.assertEqual((r["length"], r["too_short_to_trust"], r["evidence"]), (3, True, "ASSUMED"))
        S = build_network(load_canonical_csv(ROOT / "data/samples/synthetic_factory.csv"))
        self.assertFalse(forecast(S, "bf_slag:bf_slag|generated")["too_short_to_trust"])     # 5 points: not < 5


class TestExplainAndFiles(unittest.TestCase):
    @unittest.skipUnless(FOLD5.exists(), "fold models absent: run scripts/energy_walkforward.py")
    def test_explain_endpoint_shape(self):
        from fastapi import HTTPException
        from forecast.explain import flagged_indices
        from forecast.routes import forecast_explain
        i = flagged_indices()[0]
        r = forecast_explain(i)
        self.assertEqual({c["feature"] for c in r["contributions"]}, set(W.FEATURES))
        self.assertAlmostEqual(r["base_value_kwh"] + sum(c["shap_kwh"] for c in r["contributions"]), r["prediction_kwh"], places=6)
        self.assertTrue(r["flagged"])
        for bad in (None, 0):
            with self.assertRaises(HTTPException):
                forecast_explain(bad)

    def test_saved_model_and_prep_unchanged(self):
        self.assertTrue(model_unchanged())   # tests/model_check.py
        self.assertTrue(sha(ROOT / "app/prep.py").startswith("927f2ff4"))


if __name__ == "__main__":
    unittest.main()
