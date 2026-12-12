"""Unit overrides in the mapping step (user decision 2026-12-12: "Tons" is never read as tonnes by default).
Run: venv\\Scripts\\python.exe -m unittest discover -s tests"""
import csv
import io
import json
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from ingest import store  # noqa: E402
from ingest.mapping import apply_mapping, suggest_mapping  # noqa: E402
from ingest.quality import SHORT_TON_T, quality_report  # noqa: E402

ROW = {"period": "2024-25", "process_id": "Main Steel Works", "material": "APCE Dust", "direction": "out",
       "quantity": "76534", "unit": "Tons", "basis": "OBSERVED", "source_doc": "test statement", "page": "4", "note": "printed"}
OV = {"Tons": {"to": "t", "assumption": "metric tonnes, Indian filing convention", "confirmed_by": "Test Reviewer"}}


def mapping(overrides=None):
    m = suggest_mapping(list(ROW))
    m = dict(m)
    if overrides is not None:
        m["unit_overrides"] = overrides
    return m


class TestUnitOverride(unittest.TestCase):
    def test_rejected_without_override(self):
        facts, rejected, _ = apply_mapping([dict(ROW)], mapping())
        self.assertEqual(facts, [])
        self.assertEqual(len(rejected), 1)
        self.assertIn("ambiguous", rejected[0]["reason"])

    def test_accepted_with_override_basis_kept_and_note_present(self):
        log = []
        facts, rejected, _ = apply_mapping([dict(ROW)], mapping(OV), override_log=log)
        self.assertEqual((len(facts), len(rejected), len(log)), (1, 0, 1))
        f = facts[0]
        self.assertEqual((f.quantity, f.unit, f.basis), (76534.0, "t", "OBSERVED"))
        self.assertIn("unit assumed (UNVERIFIED)", f.note)
        self.assertIn("printed 'Tons'", f.note)
        self.assertIn("confirmed by Test Reviewer", f.note)

    def test_confirmed_by_required(self):
        for bad in ({"Tons": {"to": "t", "assumption": "x"}}, {"Tons": {"to": "t", "assumption": "x", "confirmed_by": "  "}}):
            with self.assertRaises(ValueError):
                apply_mapping([dict(ROW)], mapping(bad))
        with self.assertRaises(ValueError):          # the target itself must be an accepted unit
            apply_mapping([dict(ROW)], mapping({"Tons": {"to": "short tons", "assumption": "x", "confirmed_by": "y"}}))

    def test_report_shows_override_and_short_ton_effect(self):
        log = []
        m = mapping(OV)
        facts, rejected, assumed = apply_mapping([dict(ROW)], m, override_log=log)
        from ingest.mapping import check_unit_overrides
        rep = quality_report(facts, rejected, assumed, 1, unit_overrides=check_unit_overrides(OV), override_log=log)
        o = rep["unit_overrides"][0]
        self.assertEqual((o["rows_affected"], o["confirmed_by"], o["status"]), (1, "Test Reviewer", "unit assumed (UNVERIFIED)"))
        self.assertAlmostEqual(100 * (1 - SHORT_TON_T), 9.281526, places=6)          # about 10 % lower as short tons
        self.assertIn("9.28 % lower (about 10 %)", o["if_short_tons"])
        self.assertEqual(rep["violations_by_validator"]["unit_assumed"], 1)

    def test_override_stored_with_upload(self):
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=list(ROW))
        w.writeheader()
        w.writerow(ROW)
        meta = store.save_upload("override_test.csv", buf.getvalue().encode("utf-8"))
        try:
            with self.assertRaises(ValueError):
                store.apply_upload_mapping(meta["id"], mapping({"Tons": {"to": "t", "assumption": "x"}}))
            res = store.apply_upload_mapping(meta["id"], mapping(OV))
            self.assertEqual(res["facts"], 1)
            saved = json.loads((store.UPLOADS / meta["id"] / "mapping.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["unit_overrides"]["Tons"]["confirmed_by"], "Test Reviewer")
            self.assertEqual(res["report"]["unit_overrides"][0]["rows_affected"], 1)
        finally:
            shutil.rmtree(store.UPLOADS / meta["id"], ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
