"""Tests for the simulation-based digital model prototype on uploads (Phase 7 part 3).
Run: venv\\Scripts\\python.exe -m unittest discover -s tests"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from catalog import load_catalog  # noqa: E402
from graph.builder import build_network, load_canonical_csv  # noqa: E402
from sim.engine import ValidationLeak, build_model, fit_stream, split_periods  # noqa: E402
from sim.scenarios import BASELINE, LeverDisabled, couplings_fired, conservation_error, forward, run_scenario  # noqa: E402
from sim.state import build_state, parts_manifest  # noqa: E402
from sim.state_schema import SimState  # noqa: E402
from sim.validate import summarise, validate_model  # noqa: E402

KG = ROOT / "data/kg.json"
FIXTURE = ROOT / "data/samples/sim_state_example.json"
# SHA-256 of GET /api/sim/state (no parameters) rendered before step 3e (old schema; 3,506 bytes)
STATE_BEFORE_SHA = "2008ca6bf29cca76e57bbbe505ec8d9fd9ca1ecdf0f8efcc5119732ea84158d7"
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


class TestSim(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kg_before = sha(KG)
        cls.cat = load_catalog()
        cls.Gt = build_network(load_canonical_csv(ROOT / "data/samples/tata_formv_as_upload.csv"), cls.cat)
        cls.Mt = build_model(cls.Gt, cls.cat)
        cls.Gs = build_network(load_canonical_csv(ROOT / "data/samples/synthetic_factory.csv"), cls.cat)
        cls.Ms = build_model(cls.Gs, cls.cat)

    def test_split_rule(self):
        s7 = split_periods([f"20{y}-{y + 1}" for y in range(19, 26)])
        self.assertEqual((len(s7["calibration"]), len(s7["validation"]), s7["status"]), (3, 4, "validated"))
        self.assertEqual(s7["calibration"], ["2019-20", "2020-21", "2021-22"])
        s5 = split_periods([f"SYN-Y{i}" for i in range(1, 6)])
        self.assertEqual((len(s5["calibration"]), len(s5["validation"]), s5["status"]), (3, 2, "validated"))
        s4 = split_periods(["P1", "P2", "P3", "P4"])
        self.assertEqual(s4["status"], "not validated")
        self.assertEqual(split_periods(["P2", "P10", "P1"])["periods"], ["P1", "P2", "P10"])   # natural sort

    def test_validation_periods_cannot_reach_the_fit(self):
        info = self.Mt["streams"]["bof_slag:ld_slag"]
        with self.assertRaises(ValidationLeak):
            fit_stream(info, self.Mt["version_sets"][0], self.Mt["split"], periods=["2021-22", "2022-23"])

    def test_tata_reproduces_published_validation(self):
        summ = summarise(validate_model(self.Mt))
        get = lambda vs, s, m: next(x for x in summ if vs in x["version_set"] and x["stream"] == s and x["measure"] == m
                                    and x["variant"] == "routing")
        own, fy25 = "Form V FY2023-24", "Form V FY2024-25"
        self.assertEqual(round(get(own, "bf_slag:bf_slag", "Use:Sold")["normal_mape"], 1), 3.2)
        self.assertEqual(round(get(fy25, "bf_slag:bf_slag", "Use:Sold")["normal_mape"], 1), 1.0)
        self.assertEqual(round(get(own, "bof_slag:ld_slag", "all routes")["normal_mape"], 1), 148.0)
        self.assertEqual(round(get(fy25, "bof_slag:ld_slag", "all routes")["normal_mape"], 1), 155.1)

    def test_conservation_after_each_lever(self):
        streams = self.Ms["streams"]
        levers = [{"lever": "production_change_pct", "value": 25},
                  {"lever": "route_shift_pp", "stream": "bf_slag:bf_slag", "from_route": "bf_slag_aggregate",
                   "to_route": "bf_slag_granulation", "value": 40},
                  {"lever": "water_recycle_rate_pct", "value": 80}, {"lever": "gas_use_share_pct", "value": 60},
                  {"lever": "scrap_return_share_pct", "value": 100}]
        self.assertTrue(all(s in streams for s in ("bf_slag:bf_slag", "process_water:effluent")))
        vl = self.Ms["version_sets"][0]["label"]
        for k in range(1, len(levers) + 1):
            for dist in ("normal", "lognormal"):
                run = forward(self.Ms, vl, dist, {"name": "t", "levers": levers[:k], "coefficients": {}}, self.cat)
                self.assertLess(conservation_error(run), 1e-9, (k, dist))

    def test_null_coefficients_never_produce_numbers_and_user_coefficient_is_assumed(self):
        sc = {"name": "t", "levers": [{"lever": "production_change_pct", "value": 10}], "coefficients": {"c_scrap_bof": 0.3}}
        res = run_scenario(self.Ms, sc, self.cat)
        for r in res["results"]:
            fired = [c for c in r["couplings"] if c["status"] == "fired"]
            self.assertTrue(fired)
            for c in fired:
                if c["coupling"] == "c_scrap_bof":
                    self.assertEqual((c["handling"], c["basis"], c["source"]), ("quantified", "ASSUMED", "user scenario"))
                else:
                    self.assertEqual(c["handling"], "direction only")
                    self.assertIsNone(c["value"])
                    self.assertNotIn("effect", c)
                    self.assertIn("not quantified", c["text"])
        self.assertEqual(res["user_coefficients"][0]["basis"], "ASSUMED")
        self.assertEqual(res["basis"], "ASSUMED")
        def keys(x):
            if isinstance(x, dict):
                for k, v in x.items():
                    yield str(k).lower()
                    yield from keys(v)
            elif isinstance(x, list):
                for v in x:
                    yield from keys(v)
        for k in keys(res):          # no headline field of any kind (the disclaimer text may name them)
            for word in ("saving", "saved", "rupee", "inr", "total", "rank"):
                self.assertNotIn(word, k)

    def test_lever_for_family_without_data_is_rejected(self):
        with self.assertRaises(LeverDisabled):
            run_scenario(self.Mt, {"name": "t", "levers": [{"lever": "water_recycle_rate_pct", "value": 50}]}, self.cat)

    def test_state_validates_and_old_fixture_still_validates(self):
        sc = {"name": "t", "levers": [{"lever": "water_recycle_rate_pct", "value": 90}], "coefficients": {}}
        st = build_state(self.Gs, self.Ms, "test", sc, catalog=self.cat)
        SimState.model_validate(st)
        self.assertTrue(st["synthetic"])
        self.assertIn("SYNTHETIC", st["data_label"])
        self.assertEqual(st["evidence"]["src:process_water:effluent->dst:water_recycle"], "ASSUMED")
        self.assertEqual([s["kind"] for s in st["timeline"]][-5:], ["forecast"] * 5)
        tt = build_state(self.Gt, self.Mt, "test", None, catalog=self.cat)
        self.assertEqual(tt["evidence"]["src:bof_slag:ld_slag->dst:Use:Sold"], "OBSERVED")
        self.assertIs(tt["validated"], True)
        SimState.model_validate(json.loads(FIXTURE.read_text(encoding="utf-8")))
        self.assertEqual(len(parts_manifest(self.cat)["parts"]), 18)
        on_disk = json.loads((ROOT / "app/static/twin/models/parts_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(on_disk, parts_manifest(self.cat))

    def test_state_for_stream_without_calibration_routes(self):
        """Regression (2026-12-13): tata_formv_extended has a stream with no destinations in its calibration periods, so
        forward() makes no run for it; the state used to fail the schema ('flows must give a value for every flow id')
        and GET /api/sim/model-parts returned 500."""
        import shutil
        from ingest import store
        import sim.routes as R
        up = store.save_upload("ext.csv", (ROOT / "data/samples/tata_formv_extended.csv").read_bytes())
        self.addCleanup(shutil.rmtree, store.UPLOADS / up["id"], True)
        store.apply_upload_mapping(up["id"], up["suggested_mapping"])
        _, G, M = R._model(up["id"])          # the same path as GET /api/sim/model-parts
        vlabel = M["version_sets"][0]["label"]
        base = forward(M, vlabel, "normal", BASELINE, self.cat)
        skipped = [s for s in M["streams"] if s not in base]
        self.assertTrue(skipped, "the upload should contain a stream without a forecast run")
        st = build_state(G, M, up["id"], None, catalog=self.cat)
        SimState.model_validate(st)
        fc = [s for s in st["timeline"] if s["kind"] == "forecast"]
        for s in skipped:
            for step in fc:
                self.assertTrue(any(a["node"] == f"src:{s}" and "not forecast" in a["message"] for a in step["alerts"]), s)
                self.assertTrue(all(step["flows"][f["id"]] == 0.0 for f in st["flows"] if f["from"] == f"src:{s}"), s)

    def test_state_without_parameters_is_byte_identical(self):
        from starlette.responses import JSONResponse
        from sim.api import sim_state
        body = JSONResponse(sim_state(None, None, None, "normal")).body
        self.assertEqual(hashlib.sha256(body).hexdigest(), STATE_BEFORE_SHA)

    def test_kg_json_unchanged(self):
        self.assertEqual(sha(KG), self.kg_before)

    @classmethod
    def tearDownClass(cls):
        assert sha(KG) == cls.kg_before, "data/kg.json changed during the simulation tests"


if __name__ == "__main__":
    unittest.main()
