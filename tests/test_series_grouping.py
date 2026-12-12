"""Series grouping only through a declared catalogue part_of (user decision 2026-12-12).
Run: venv\\Scripts\\python.exe -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from graph.builder import build_network, load_canonical_csv  # noqa: E402
from sim.engine import collect_streams  # noqa: E402


def fact(material, q, period="P1", src="doc"):
    return {"period": period, "process_id": "Main Steel Works", "material": material, "direction": "out", "quantity": q,
            "unit": "t", "basis": "OBSERVED", "source_doc": src, "page": "1", "note": None}


class TestSeriesGrouping(unittest.TestCase):
    def test_bf_slag_split_still_sums(self):
        S = collect_streams(build_network(load_canonical_csv(ROOT / "data/samples/tata_formv_as_upload.csv")))
        self.assertEqual(S["bf_slag:bf_slag"]["materials"], ["Air-cooled BF slag", "BF slag", "Granulated BF slag"])
        v = S["bf_slag:bf_slag"]["versions"]["2024-25"][0]
        self.assertEqual(v["generated"], 4046649.0 + 270519.0)        # the two printed parts, summed (declared part_of)

    def test_dusts_are_three_series_and_oils_three(self):
        S = collect_streams(build_network([fact("GCP Sludge", 1), fact("APCE Dust", 2), fact("Flue Dust", 3),
                                           fact("Waste Oil", 4), fact("Used Oil", 5), fact("Tar Sludge", 6)]))
        dust = sorted(s for s in S if s.startswith("dust_sludge"))
        oil = sorted(s for s in S if s.startswith("spent_chemicals"))
        self.assertEqual(len(dust), 3)
        self.assertEqual(len(oil), 3)
        self.assertTrue(all(len(S[s]["materials"]) == 1 for s in dust + oil))

    def test_single_series_keeps_its_id(self):
        S = collect_streams(build_network([fact("GCP Sludge", 1)]))
        self.assertIn("dust_sludge:dust_sludge", S)


if __name__ == "__main__":
    unittest.main()
