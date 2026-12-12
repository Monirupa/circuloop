"""Tests for the process catalogue, including couplings (Phase 7 step 2a). Built-in unittest.
    .\\venv\\Scripts\\python.exe -m unittest discover -s tests -v
"""
import copy
import sys
import unittest
from pathlib import Path

import yaml
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from catalog import CATALOG_PATH, Catalog, load_catalog  # noqa: E402

RAW = yaml.safe_load(open(CATALOG_PATH, encoding="utf-8"))


def broken(mutate):
    d = copy.deepcopy(RAW)
    mutate(d)
    return d


class TestCouplings(unittest.TestCase):
    def test_catalogue_loads_with_couplings(self):
        c = load_catalog()
        self.assertEqual(len(c.processes), 10)
        self.assertGreaterEqual(len(c.couplings), 10)

    def test_every_family_has_a_coupling(self):
        c = load_catalog()
        self.assertEqual({p.id for p in c.processes}, {k.from_process for k in c.couplings})

    def test_required_links_present(self):
        c = load_catalog()
        routes = {r.id: r for p in c.processes for r in p.reuse_routes}
        links = {(k.from_process, k.to_process) for k in c.couplings}
        for need in [("bf_slag", "bf_slag_granulation"), ("bf_slag", "bf_slag_aggregate"), ("bof_slag", "ld_slag_aggregate"),
                     ("bof_slag", "ld_slag_metal_recovery"), ("dust_sludge", "dust_to_sinter"), ("mill_scale", "scale_to_sinter"),
                     ("internal_scrap", "scrap_to_bof"), ("byproduct_gases", "gas_to_power"), ("byproduct_gases", "gas_to_reheating"),
                     ("waste_heat", "heat_to_power"), ("process_water", "water_recycle"), ("refractory", "refractory_reuse"),
                     ("spent_chemicals", "acid_regeneration")]:
            self.assertIn(need, links)
        for k in c.couplings:
            if k.to_process in routes:
                self.assertTrue(routes[k.to_process].id)

    def test_no_coefficient_without_source(self):
        for k in load_catalog().couplings:
            self.assertIsNone(k.coefficient)
            self.assertIsNone(k.source)
            self.assertEqual(k.basis, "ASSUMED")
        with self.assertRaises(ValidationError):
            Catalog.model_validate(broken(lambda d: d["couplings"][0].update(coefficient=0.3)))

    def test_bad_references_rejected(self):
        for mutate in [lambda d: d["couplings"][0].update(from_process="no_such_family"),
                       lambda d: d["couplings"][0].update(to_process="nowhere"),
                       lambda d: d["couplings"][0].update(to_process="boundary:"),
                       lambda d: d["couplings"][0].update(material="unobtainium"),
                       lambda d: d["couplings"][0].update(basis="OBSERVED"),
                       lambda d: d["couplings"][0].update(direction_of_effect="sideways"),
                       lambda d: d["couplings"].append(dict(d["couplings"][0]))]:
            with self.assertRaises(ValidationError):
                Catalog.model_validate(broken(mutate))

    def test_boundary_target_allowed(self):
        Catalog.model_validate(broken(lambda d: d["couplings"][0].update(to_process="boundary:cement_plant")))


if __name__ == "__main__":
    unittest.main()
