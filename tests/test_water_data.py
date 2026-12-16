"""Tests for the public water data (Phase 10): extraction round trip, scope labels on company-level rows, no
company-level row in a Main Works sample, units kept as printed, and the DERIVED conversion rows."""
import csv
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "data" / "samples"
SCOPE = "Tata Steel Limited, company level (not Main Works)"
MAIN_WORKS = ["tata_formv_as_upload", "tata_formv_extended", "tata_formv_water"]


def rows(name):
    with open(SAMPLES / f"{name}.csv", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


class TestWaterData(unittest.TestCase):
    def test_extraction_round_trip(self):
        """Re-running both extractions reproduces the committed CSVs byte for byte (needs the source PDFs)."""
        need = [ROOT / "data/sources/form_v/es_fy25_tsj-main-works_s.pdf",
                ROOT / "data/sources/tata_ir_2024_25_esg/Tata-Steel-IR-2024-25-ESG-Factsheet-140725.pdf"]
        if not all(p.exists() for p in need) or not shutil.which("pdftotext"):
            self.skipTest("source PDFs (git-ignored) or pdftotext not available")
        files = ["data/samples/tata_formv_water.csv", "data/form_v_visual_checks_water.csv",
                 "data/samples/tata_company_esg.csv", "data/esg_visual_checks.csv"]
        tmp = Path(tempfile.mkdtemp())
        try:
            for f in files:
                shutil.copy(ROOT / f, tmp / Path(f).name)
            for script in ("scripts/extract_form_v_water.py", "scripts/extract_tata_esg.py"):
                r = subprocess.run([sys.executable, "-I", str(ROOT / script)], capture_output=True, text=True, timeout=300)
                self.assertEqual(r.returncode, 0, r.stderr)
            for f in files:
                self.assertEqual((ROOT / f).read_bytes(), (tmp / Path(f).name).read_bytes(), f)
        finally:
            for f in files:                                    # restore exactly what was committed
                shutil.copy(tmp / Path(f).name, ROOT / f)
            shutil.rmtree(tmp, ignore_errors=True)

    def test_scope_label_on_every_company_row(self):
        R = rows("tata_company_esg")
        self.assertEqual(len(R), 35)
        for r in R:
            self.assertTrue(r["note"].startswith(SCOPE), r["note"][:80])
            self.assertIn("company level", r["process_id"])
            self.assertNotIn("Main Works", r["source_doc"])

    def test_no_company_row_in_a_main_works_sample(self):
        for name in MAIN_WORKS:
            for r in rows(name):
                self.assertNotIn("company level", (r["note"] + r["process_id"]).lower(), name)
                self.assertNotIn("ESG Factsheet", r["source_doc"], name)

    def test_water_rows_keep_printed_units_and_are_marked(self):
        R = rows("tata_formv_water")
        self.assertEqual(len(R), 30)
        self.assertEqual({r["unit"] for r in R}, {"m3/day", "m3/tcs"})
        for r in R:
            self.assertEqual(r["basis"], "OBSERVED")
            self.assertIn("TEXT EXTRACTION ONLY", r["note"])
            self.assertIn(f"value as printed '", r["note"])
            self.assertEqual(r["process_id"], "Main Steel Works")
        self.assertEqual({r["source_doc"] for r in R}, {f"Tata Steel Jamshedpur Form V FY{y}" for y in
                                                       ("2019-20", "2020-21", "2021-22", "2022-23", "2023-24", "2024-25")})

    def test_derived_rows_are_exact_conversions(self):
        R = rows("tata_company_esg")
        obs = {(r["period"], r["material"]): r for r in R if r["unit"] == "Million m3"}
        der = [r for r in R if r["basis"] == "DERIVED"]
        self.assertEqual(len(der), len(obs))
        for d in der:
            o = obs[(d["period"], d["material"])]
            self.assertEqual(d["unit"], "m3")
            self.assertEqual(int(d["quantity"]), round(float(o["quantity"]) * 1_000_000))
            self.assertIn("x 1,000,000", d["note"])

    def test_new_items_in_the_verification_pack(self):
        pack = list(csv.DictReader(open(ROOT / "docs/verification/pack.csv", encoding="utf-8")))
        kinds = {}
        for r in pack:
            kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
        self.assertEqual(kinds.get("water fact"), 30)
        self.assertEqual(kinds.get("company ESG fact"), 25)


if __name__ == "__main__":
    unittest.main()
