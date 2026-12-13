"""Insight engine tests (Phase 7 part 6, 5f). Run: venv\\Scripts\\python.exe -m unittest discover -s tests"""
import hashlib
import re
import sys
import unittest
from pathlib import Path

import networkx as nx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "scripts"))

import insights_report as IR  # noqa: E402
from forecast.generic import forecast  # noqa: E402
from graph.builder import build_network, load_canonical_csv  # noqa: E402
from insights import engine as E  # noqa: E402
from sim.engine import build_model  # noqa: E402
from sim.scenarios import run_scenario  # noqa: E402

# tracked text files are hashed with LF line endings (git may convert them on checkout); data files and models as they are
sha = lambda p: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n") if p.suffix in (".py", ".html", ".css", ".yaml", ".md")
                               else p.read_bytes()).hexdigest()
NUM = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
MONEY = re.compile(r"saving|saved|rupee|₹|\bRs\.?\s|\bINR\b|\bcost\b|\$|\bprice\b", re.I)
G0, M0 = nx.MultiDiGraph(), {"all_streams": {}, "streams": {}}
BASE = {"thresholds": {"tolerance_pct": 2.0, "too_short": 5, "anomaly_n": 4, "interval_pct": 90}, "coverage": [], "stream_balance": [],
        "unclassified": [], "validation": [], "validation_doc": None, "stocks": [], "forecasts": [], "short_series": [],
        "scenarios": [], "unit_overrides": [], "anomaly_runs": []}


def out(**kw):
    o = {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v) for k, v in BASE.items()}
    o.update(kw)
    return o


def fired(fn, o, G=G0, M=M0):
    return list(fn(G, M, o))


sys.path.insert(0, str(Path(__file__).resolve().parent))
from model_check import model_unchanged  # noqa: E402

class TestOnSamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = {n: IR.run(n) for n in ("tata_formv_as_upload", "tata_formv_extended", "synthetic_factory")}
        cls.ins = {n: E.insights(*r) for n, r in cls.runs.items()}

    def test_every_number_traces_to_its_source(self):
        for n, I in self.ins.items():
            out = self.runs[n][2]
            for i in I:
                text = i["statement"]
                for lab in sorted(i["labels"], key=len, reverse=True):
                    text = text.replace(lab, " ")
                allowed = {s["text"] for s in i["source_values"]}
                for tok in NUM.findall(text):
                    self.assertIn(tok, allowed, f"{n} {i['id']}: number {tok!r} not traced in {i['statement']!r}")
                for s in i["source_values"]:
                    v = E.resolve(out, s["path"])
                    self.assertEqual(s["text"], s.get("text"))
                    self.assertAlmostEqual(float(v), float(s["value"]), places=9, msg=f"{n} {i['id']} {s['path']}")

    def test_no_money_or_savings_words(self):
        for n, I in self.ins.items():
            for i in I:
                for field in ("title", "statement", "assumptions", "what_would_change_this", "audience", "family"):
                    v = i[field]
                    for t in (v if isinstance(v, list) else [v or ""]):
                        self.assertIsNone(MONEY.search(t), f"{n} {i['id']} {field}: {t!r}")

    def test_severity_cap(self):
        for n, I in self.ins.items():
            for i in I:
                if i["weakest_basis"] == "ASSUMED" or any(e.get("unconfirmed") for e in i["evidence"]):
                    self.assertNotEqual(i["severity"], "action", f"{n} {i['id']}")

    def test_deterministic_order(self):
        again = E.insights(*IR.run("tata_formv_as_upload"))
        self.assertEqual([i["id"] for i in again], [i["id"] for i in self.ins["tata_formv_as_upload"]])
        sev = [E.SEVERITY_ORDER[i["severity"]] for i in again]
        self.assertEqual(sev, sorted(sev))


class TestRules(unittest.TestCase):
    def test_R1_data_gap(self):
        cov = {"family": "x", "name": "X", "fields_missing": [{"material": "m", "direction": "out", "unit": "t"}]}
        self.assertEqual(len(fired(E.family_data_gap, out(coverage=[{**cov, "status": "none"}]))), 1)
        self.assertEqual(fired(E.family_data_gap, out(coverage=[{**cov, "status": "complete", "fields_missing": []}])), [])

    def _row(self, **kw):
        r = {"source_doc": "d", "period": "P1", "material": "m", "two_readings": True, "gap_a_pct": -10.0, "gap_b_pct": 1.0,
             "status_a": "REVIEW", "status_b": "OK", "verdict": None, "interpretation": "B_only", "recycled_share_pct": 11.0,
             "reading_source": "both readings reported (no sold_includes_recycled in the upload)", "facts": {}}
        r.update(kw)
        return r

    def test_R2_balance_review(self):
        self.assertEqual(len(fired(E.balance_readings_conflict, out(stream_balance=[self._row()]))), 1)
        ok = self._row(gap_a_pct=0.5, status_a="OK", verdict="OK", interpretation="both")
        self.assertEqual(fired(E.balance_readings_conflict, out(stream_balance=[ok])), [])

    def test_R3_reading_question(self):
        self.assertEqual(len(fired(E.reading_question_open, out(stream_balance=[self._row()]))), 1)
        self.assertEqual(fired(E.reading_question_open, out(stream_balance=[self._row(recycled_share_pct=1.0)])), [])
        set_by_upload = self._row(reading_source="upload column sold_includes_recycled = true")
        self.assertEqual(fired(E.reading_question_open, out(stream_balance=[set_by_upload])), [])

    def test_R4_stock(self):
        s = lambda p, c: {"stream": "s", "family": "f", "version_set": "v", "period": p, "change": c, "level": 0}
        self.assertEqual(len(fired(E.stock_accumulating, out(stocks=[s("P1", 5.0), s("P2", 6.0)]))), 1)
        self.assertEqual(fired(E.stock_accumulating, out(stocks=[s("P1", 5.0), s("P2", -1.0)])), [])

    def test_R5_scenario_routing(self):
        G = build_network(load_canonical_csv(ROOT / "data/samples/synthetic_factory.csv"))
        M = build_model(G)
        yes = run_scenario(M, IR.SYN_SCENARIO)
        no = run_scenario(M, {"name": "prod", "levers": [{"lever": "production_change_pct", "value": 5}], "coefficients": {}})
        r = fired(E.scenario_routing_shift, out(scenarios=[yes]), G, M)
        self.assertEqual(len(r), 1)
        self.assertIn("not quantified", r[0]["statement"])
        self.assertEqual(fired(E.scenario_routing_shift, out(scenarios=[no]), G, M), [])

    def test_R6_forecast_outlook_and_R7_short(self):
        f = {"series": "s|generated", "interval_90": [10.0, 12.0], "last_value": 5.0, "too_short_to_trust": False, "unit": "t", "method": "m"}
        self.assertEqual(len(fired(E.forecast_outlook, out(forecasts=[f]))), 1)
        self.assertEqual(fired(E.forecast_outlook, out(forecasts=[{**f, "interval_90": [4.0, 6.0]}])), [])
        self.assertEqual(len(fired(E.series_too_short, out(short_series=[{"stream": "s", "count": 3}]))), 1)
        self.assertEqual(fired(E.series_too_short, out()), [])

    def test_R8_anomaly_needs_four_in_a_row(self):
        ts = [f"t{k}" for k in range(8)]
        single = {"series": "kWh", "timestamps": ts, "flags": [1, 0, 1, 0, 1, 0, 1, 0], "flag_rate_pct": 15.0, "threshold_kwh": 9.0}
        four = {**single, "flags": [0, 1, 1, 1, 1, 0, 0, 0]}
        self.assertEqual(fired(E.persistent_anomaly, out(anomaly_runs=E.anomaly_runs([single]))), [])
        r = fired(E.persistent_anomaly, out(anomaly_runs=E.anomaly_runs([four])))
        self.assertEqual(len(r), 1)
        self.assertIn("15.00 %", r[0]["statement"])                         # the fold flag rate is given as context

    def test_R9_model_weakness(self):
        v = {"variant": "routing", "measure": "all routes", "stream": "s", "version_set": "v", "normal_mape": 20.0,
             "b1_mape": 10.0, "b2_mape": None, "b3_mape": None}
        self.assertEqual(len(fired(E.model_worse_than_baseline, out(validation=[v]))), 1)
        self.assertEqual(fired(E.model_worse_than_baseline, out(validation=[{**v, "normal_mape": 5.0}])), [])

    def test_R10_R11(self):
        self.assertEqual(len(fired(E.unclassified_names, out(unclassified=["X"]))), 1)
        self.assertEqual(fired(E.unclassified_names, out()), [])
        o = {"printed": "Tons", "to": "t", "assumption": "a", "confirmed_by": "TEST", "rows_affected": 3, "short_ton_pct_lower": 9.28}
        r = fired(E.unit_override_used, out(unit_overrides=[o]))
        self.assertEqual(len(r), 1)
        self.assertIn("9.28 % lower", r[0]["statement"])
        self.assertEqual(fired(E.unit_override_used, out()), [])

    def test_R12_unconfirmed_evidence_note_and_cap(self):
        ev = lambda u: [{"type": "fact", "fact_id": "r1", "source_doc": "d", "page": "1", "basis": "OBSERVED", "unconfirmed": u}]
        a = E.make("R3", "k", [E.lab("m"), E.num(11.0, ["x"]), E.lab("P1"), E.num(2.0, ["y"], "{:.1f}")], ev(True))
        b = E.make("R3", "k", [E.lab("m"), E.num(11.0, ["x"]), E.lab("P1"), E.num(2.0, ["y"], "{:.1f}")], ev(False))
        self.assertIn(E.RULES["R12"]["assumption_text"], a["assumptions"])
        self.assertEqual(a["severity"], "review")
        self.assertNotIn(E.RULES["R12"]["assumption_text"], b["assumptions"])
        self.assertEqual(b["severity"], "action")


class TestDisplayAndFiles(unittest.TestCase):
    def test_negative_forecast_display_floor(self):
        facts = [{"period": f"P{k}", "process_id": "Main Steel Works", "material": "Mill Scale", "direction": "out",
                  "quantity": q, "unit": "t", "basis": "OBSERVED", "source_doc": "d", "page": "1", "note": None}
                 for k, q in enumerate((100.0, 75.0, 50.0, 26.0, 5.0), start=1)]
        r = forecast(build_network(facts), "mill_scale:mill_scale|generated")
        self.assertLess(r["forecast_raw"], 0)                                # stored value unchanged
        self.assertEqual(r["forecast"], 0.0)                                 # shown as 0
        self.assertEqual(r["display_note"], "forecast was negative; shown as 0")

    def test_protected_files_unchanged(self):
        self.assertTrue(sha(ROOT / "data/kg.json").startswith("e5a2a3cf"))
        self.assertTrue(model_unchanged())   # tests/model_check.py
        self.assertTrue(sha(ROOT / "app/consistency.py").startswith("d740ec32"))


if __name__ == "__main__":
    unittest.main()
