"""Family-only catalogue aliases (user decision 2026-12-12): a printed name gets a family, never a merged series.
Run: venv\\Scripts\\python.exe -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

import yaml  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from catalog import Catalog, load_catalog  # noqa: E402
from graph.builder import build_network  # noqa: E402
from graph.coverage import network_coverage  # noqa: E402
from sim.engine import collect_streams  # noqa: E402


def fact(material, q, period="P1"):
    return {"period": period, "process_id": "Main Steel Works", "material": material, "direction": "out", "quantity": q,
            "unit": "t", "basis": "OBSERVED", "source_doc": "test", "page": "1", "note": None}


class TestFamilyAliases(unittest.TestCase):
    def test_alias_gives_family_only_and_stays_its_own_series(self):
        G = build_network([fact("Kiln Dust", 10), fact("Dolo & Kiln Dust", 20)])
        for m in ("Kiln Dust", "Dolo & Kiln Dust"):
            a = G.nodes[f"mat:{m}"]
            self.assertEqual((a["family"], a["material_key"], a["family_only_alias"]), ("dust_sludge", None, True))
        self.assertEqual(G.graph["unmatched"]["materials"], [])
        S = collect_streams(G)
        self.assertIn("dust_sludge:Kiln Dust", S)
        self.assertIn("dust_sludge:Dolo & Kiln Dust", S)
        self.assertNotEqual(S["dust_sludge:Kiln Dust"]["materials"], S["dust_sludge:Dolo & Kiln Dust"]["materials"])

    def test_alias_does_not_satisfy_a_data_field(self):
        cov = {c["family"]: c for c in network_coverage(build_network([fact("Kiln Dust", 10)]))}
        self.assertEqual(cov["dust_sludge"]["status"], "none")              # a family alias is not the dust_sludge field
        self.assertEqual(cov["dust_sludge"]["family_only_materials"], ["Kiln Dust"])

    def test_unclear_names_stay_unmatched(self):
        names = ["Mill Sludge", "BOD Sludge", "BOT Sludge", "Chrome Sludge", "Iron Hydroxide Sludge", "Iron Oxide",
                 "Mill Scale & Mill Sludge", "Zinc dust Ash"]
        G = build_network([fact(n, 1) for n in names])
        self.assertEqual(sorted(G.graph["unmatched"]["materials"]), sorted(names))

    def test_alias_cannot_collide(self):
        raw = yaml.safe_load((ROOT / "app/catalog/processes.yaml").read_text(encoding="utf-8"))
        fam = next(p for p in raw["processes"] if p["id"] == "dust_sludge")
        fam["family_aliases"] = fam.get("family_aliases", []) + ["GCP Sludge"]        # already a match name
        with self.assertRaises(ValidationError):
            Catalog.model_validate(raw)
        raw = yaml.safe_load((ROOT / "app/catalog/processes.yaml").read_text(encoding="utf-8"))
        other = next(p for p in raw["processes"] if p["id"] == "spent_chemicals")
        other["family_aliases"] = other.get("family_aliases", []) + ["Kiln Dust"]       # already dust_sludge's alias
        with self.assertRaises(ValidationError):
            Catalog.model_validate(raw)
        self.assertTrue(load_catalog())


if __name__ == "__main__":
    unittest.main()
