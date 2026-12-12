"""Tests for upload ingestion (Phase 7).

Runs with the standard library (no pytest needed); also collectable by pytest.
    .\\venv\\Scripts\\python.exe -m unittest discover -s tests -v
"""
import csv
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "scripts"))

from pydantic import ValidationError  # noqa: E402

from ingest import store  # noqa: E402
from ingest.mapping import USER_UPLOAD, apply_mapping, suggest_mapping  # noqa: E402
from ingest.schema import COLUMNS, RawFact, UnitError, normalise  # noqa: E402

SAMPLES = ROOT / "data" / "samples"


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def base_row(**kw):
    r = dict(period="P1", process_id="proc", material="mat", direction="out", quantity="10", unit="t",
             basis="OBSERVED", source_doc="TEST doc", page="1", note="TEST")
    r.update(kw)
    return r


IDENTITY = {"fields": {c: {"column": c, "constant": None} for c in COLUMNS}}


class TestRoundTrip(unittest.TestCase):
    def test_tata_sample_round_trip(self):
        """The committed Tata sample equals a fresh export of data/kg.json, and survives ingestion unchanged."""
        import make_sample_tata_upload as tata
        fresh = tata.export()
        rows = read_csv(SAMPLES / "tata_formv_as_upload.csv")
        self.assertEqual(len(rows), len(fresh))
        facts, rejected, assumed = apply_mapping(rows, IDENTITY)
        self.assertEqual((len(facts), rejected, assumed), (len(fresh), [], []))
        for r, f in zip(fresh, facts):
            self.assertEqual((r["period"], r["process_id"], r["material"], r["direction"], float(r["quantity"]), r["unit"],
                              r["basis"], r["source_doc"], str(r["page"]), r["note"]),
                             (f.period, f.process_id, f.material, f.direction, f.quantity, f.unit, f.basis, f.source_doc, f.page, f.note))

    def test_synthetic_sample_round_trip(self):
        """The committed synthetic sample equals a fresh seeded generation, is all SYNTHETIC / ASSUMED, and ingests unchanged."""
        import make_sample_synthetic as syn
        _, fresh = syn.generate()
        rows = read_csv(SAMPLES / "synthetic_factory.csv")
        self.assertEqual(len(rows), len(fresh))
        for r in rows:
            self.assertIn("SYNTHETIC", r["source_doc"])
            self.assertEqual(r["basis"], "ASSUMED")
        facts, rejected, assumed = apply_mapping(rows, IDENTITY)
        self.assertEqual((len(facts), rejected, assumed), (len(fresh), [], []))
        for r, f in zip(fresh, facts):
            self.assertEqual((r["period"], r["process_id"], r["material"], r["direction"], r["quantity"], r["unit"]),
                             (f.period, f.process_id, f.material, f.direction, f.quantity, f.unit))


class TestRejections(unittest.TestCase):
    def test_unknown_unit_rejected(self):
        for u in ["furlongs", "parsecs", "bbl", ""]:
            with self.assertRaises((UnitError, ValidationError)):
                RawFact(**{**base_row(unit=u), "quantity": 1}).to_fact()
        _, rejected, _ = apply_mapping([base_row(unit="parsecs")], IDENTITY)
        self.assertEqual(len(rejected), 1)
        self.assertIn("not in the conversion table", rejected[0]["reason"])

    def test_ambiguous_unit_rejected_not_guessed(self):
        for u in ["ton", "tons", "MT", "Nm3", "ML", "%", "Mtonnes"]:
            with self.assertRaises(UnitError):
                normalise(1, u)

    def test_known_units_convert(self):
        self.assertEqual(normalise(2.5, "kt")[:2], (2500.0, "t"))
        self.assertEqual(normalise(500, "kWh")[:2], (0.5, "MWh"))
        self.assertEqual(normalise(3, "TJ")[:2], (3000.0, "GJ"))
        self.assertEqual(normalise(1200, "litres")[:2], (1.2, "m3"))

    def test_negative_quantity_rejected(self):
        with self.assertRaises(ValidationError):
            RawFact(**{**base_row(), "quantity": -5})
        facts, rejected, _ = apply_mapping([base_row(quantity="-5"), base_row(quantity="7")], IDENTITY)
        self.assertEqual(len(facts), 1)
        self.assertEqual(rejected[0]["line"], 2)
        self.assertIn("greater than or equal to 0", rejected[0]["reason"])

    def test_missing_provenance_becomes_assumed_and_is_listed(self):
        facts, _, assumed = apply_mapping([base_row(source_doc="", basis="OBSERVED")], IDENTITY)
        self.assertEqual((facts[0].basis, facts[0].source_doc), ("ASSUMED", USER_UPLOAD))
        self.assertEqual(len(assumed), 1)


class TestMappingSuggestion(unittest.TestCase):
    def test_messy_headers(self):
        cols = ["  FY ", "Plant Unit", "Name of Waste", "In/Out", "Total Quantity (kt)", "Reference", "Pg.", "Remarks", "Extra column 7"]
        m = suggest_mapping(cols)["fields"]
        expect = {"period": "  FY ", "process_id": "Plant Unit", "material": "Name of Waste", "direction": "In/Out",
                  "quantity": "Total Quantity (kt)", "source_doc": "Reference", "page": "Pg.", "note": "Remarks"}
        for field, col in expect.items():
            self.assertEqual(m[field]["column"], col, field)
        self.assertEqual((m["unit"]["column"], m["unit"]["constant"], m["unit"]["confidence"]), (None, "kt", "unit-in-header"))
        self.assertEqual(m["basis"]["confidence"], "none")
        self.assertIn("Extra column 7", suggest_mapping(cols)["unmapped_columns"])

    def test_incomplete_mapping_refused(self):
        with self.assertRaises(ValueError):
            apply_mapping([base_row()], {"fields": {"period": {"column": "period"}}})


class TestStorage(unittest.TestCase):
    def test_uploads_folder_ignored_by_git(self):
        r = subprocess.run(["git", "check-ignore", "-q", "uploads/any_file.csv"], cwd=ROOT)
        self.assertEqual(r.returncode, 0, "uploads/ must be git-ignored")

    def test_save_and_apply_csv_upload(self):
        data = (",".join(COLUMNS) + "\n" + ",".join(base_row().values()) + "\n").encode()
        out = store.save_upload("TEST.csv", data)
        try:
            self.assertEqual(out["rows"], 1)
            res = store.apply_upload_mapping(out["id"], out["suggested_mapping"])
            self.assertEqual(res["facts"], 1)
            self.assertTrue((store.UPLOADS / out["id"] / "canonical.csv").exists())
        finally:
            shutil.rmtree(store.UPLOADS / out["id"])

    def test_bad_upload_rejected(self):
        with self.assertRaises(store.UploadError):
            store.save_upload("TEST.txt", b"a,b\n1,2\n")
        with self.assertRaises(store.UploadError):
            store.apply_upload_mapping("../data", IDENTITY)


if __name__ == "__main__":
    unittest.main()
