"""Regression tests found in step A5 (Phase 7 part 4). Run: venv\\Scripts\\python.exe -m unittest discover -s tests"""
import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from ingest.mapping import apply_mapping, suggest_mapping  # noqa: E402
from ingest.quality import quality_report  # noqa: E402


def rows_of(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


class TestQualityReportZeros(unittest.TestCase):
    def test_series_of_printed_zeros_does_not_crash(self):
        """A material with >= 3 periods whose totals are all 0 crashed the unit-plausibility check (median of [])."""
        rows = [{"period": f"P{i}", "process_id": "Use:Sold", "material": "x", "direction": "in", "quantity": "0",
                 "unit": "t", "basis": "OBSERVED", "source_doc": "doc", "page": "1", "note": ""} for i in range(1, 4)]
        facts, rejected, assumed = apply_mapping(rows, suggest_mapping(list(rows[0])))
        rep = quality_report(facts, rejected, assumed, len(rows))
        self.assertFalse([v for v in rep["violations"] if v["validator"] == "unit_plausibility"])

    def test_extended_sample_ingests_and_tons_rows_are_rejected(self):
        rows = rows_of(ROOT / "data/samples/tata_formv_extended.csv")
        facts, rejected, assumed = apply_mapping(rows, suggest_mapping(list(rows[0])))
        tons = sum(1 for r in rows if r["unit"] == "Tons")
        self.assertEqual(len(rejected), tons)                 # 'Tons' is ambiguous and is never guessed
        self.assertEqual(len(facts), len(rows) - tons)
        self.assertTrue(all(f.basis == "OBSERVED" for f in facts))
        quality_report(facts, rejected, assumed, len(rows))   # must not raise


if __name__ == "__main__":
    unittest.main()
