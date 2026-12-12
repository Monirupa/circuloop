"""Tests for the process flow network (Phase 7 part 2). Run: venv\\Scripts\\python.exe -m unittest discover -s tests"""
import hashlib
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from graph.balance import process_balance, stream_balance  # noqa: E402
from graph.builder import build_network, load_canonical_csv, save_network  # noqa: E402
from graph.coverage import network_coverage  # noqa: E402
from graph.lineage import flow_lineage  # noqa: E402

KG = ROOT / "data/kg.json"
TATA = ROOT / "data/samples/tata_formv_as_upload.csv"
SYN = ROOT / "data/samples/synthetic_factory.csv"
TATA_2122 = "Tata Steel Jamshedpur Form V FY2021-22"


def fact(pid, material, direction, q, period="P1", basis="OBSERVED", src="test doc"):
    return {"period": period, "process_id": pid, "material": material, "direction": direction, "quantity": q,
            "unit": "t", "basis": basis, "source_doc": src, "page": None, "note": None}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


class TestNetwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kg_before = sha(KG)
        cls.tata = build_network(load_canonical_csv(TATA))
        cls.syn = build_network(load_canonical_csv(SYN))

    def test_both_samples_build(self):
        for G, n in ((self.tata, 77), (self.syn, 155)):
            printed = [e for *_, e in G.edges(data=True) if e.get("printed")]
            self.assertEqual(len(printed), n)                      # one edge per fact
            self.assertTrue(all(e["row"] and e["source_doc"] and e["basis"] for e in printed))
            self.assertTrue(all(e["basis"] == "DERIVED" and e["derived_from"]
                                for *_, e in G.edges(data=True) if e["relation"] in ("UNACCOUNTED", "UNEXPLAINED_EXCESS")))

    def test_unmatched_names_are_listed_not_guessed(self):
        G = build_network([fact("Furnace 7", "mystery residue", "out", 10), fact("bf_slag", "slagg", "out", 5)])
        self.assertEqual(G.graph["unmatched"]["materials"], ["mystery residue", "slagg"])   # near-miss not matched
        self.assertEqual(G.graph["unmatched"]["process_ids"], ["Furnace 7"])
        self.assertIsNone(G.nodes["mat:slagg"]["family"])
        self.assertIn("Unit:BF", self.tata.graph["unmatched"]["process_ids"])

    def test_boundary_flows_balance(self):
        # declared boundary (catalogue make-up water): supplied from the boundary node, never "unexplained"
        self.assertEqual(self.syn.graph["unexplained_inputs"], [])
        sup = [(u, e["material"]) for u, v, e in self.syn.edges(data=True) if e["relation"] == "SUPPLIES"]
        self.assertEqual(len(sup), 5)
        self.assertTrue(all(u == "boundary:make_up_water" for u, _ in sup))
        # upload-declared boundary + a process that balances against it
        G = build_network([fact("boundary:grid", "purchased lime", "out", 100), fact("kiln", "purchased lime", "in", 100),
                           fact("kiln", "calcined lime", "out", 98), fact("kiln", "calcination losses", "out", 2)])
        self.assertEqual(G.graph["unexplained_inputs"], [])
        kiln = [r for r in process_balance(G) if r["process"] == "kiln"][0]
        self.assertEqual((kiln["status"], kiln["gap"], kiln["declared_losses"]), ("OK", 0, 2))
        # an input with no producer and no declaration is reported, not assigned
        H = build_network([fact("kiln", "purchased lime", "in", 100)])
        self.assertEqual(len(H.graph["unexplained_inputs"]), 1)

    def test_family_with_no_data_is_none(self):
        cov = {c["family"]: c for c in network_coverage(self.tata)}
        self.assertEqual(cov["process_water"]["status"], "none")
        self.assertEqual(cov["bf_slag"]["status"], "partial")
        self.assertEqual(self.tata.nodes["family:process_water"]["label_status"], "data needed")
        self.assertTrue(all(c["status"] == "complete" for c in network_coverage(self.syn)))

    def test_lineage_returns_weakest_basis(self):
        G = build_network([fact("u", "bf slag", "out", 100, basis="OBSERVED"),
                           fact("Use: Recycled", "bf slag", "in", 30, basis="ASSUMED"),
                           fact("Use: Sold", "bf slag", "in", 60, basis="OBSERVED")])
        sold = next(e["fact_id"] for *_, e in G.edges(data=True) if e.get("process_id") == "Use: Sold")
        self.assertEqual(flow_lineage(G, sold)["weakest_basis_path"], "OBSERVED")
        gap = next(e["fact_id"] for *_, e in G.edges(data=True) if e["relation"] == "UNACCOUNTED")
        L = flow_lineage(G, gap)
        self.assertEqual(L["weakest_basis_source_facts"], "ASSUMED")
        self.assertEqual(sorted(L["source_facts"]), ["r1", "r2", "r3"])
        with self.assertRaises(KeyError):
            flow_lineage(G, "r99")

    def test_tata_fy2021_22_slag_balance_reproduces(self):
        rows = {r["material"]: r for r in stream_balance(self.tata)
                if r["source_doc"] == TATA_2122 and r["period"] == "2021-22"}
        self.assertEqual((rows["BF slag"]["gap_a_pct"], rows["BF slag"]["gap_b_pct"]), (0.74, 1.06))
        self.assertEqual((rows["LD (steel) slag"]["gap_a_pct"], rows["LD (steel) slag"]["gap_b_pct"]), (-16.04, 4.98))
        self.assertEqual((rows["BF slag"]["verdict"], rows["LD (steel) slag"]["verdict"]), ("OK", "REVIEW"))
        flagged = stream_balance(self.tata, {(TATA_2122, "2021-22", "LD (steel) slag"): False})
        ld = next(r for r in flagged if r["source_doc"] == TATA_2122 and r["period"] == "2021-22" and r["material"] == "LD (steel) slag")
        self.assertEqual((ld["reading_used"], ld["verdict"]), ("A", "REVIEW"))
        self.assertIn("sold_includes_recycled", ld["reading_source"])

    def test_readings_disagree_gives_no_verdict(self):
        G = build_network([fact("u", "bf slag", "out", 100), fact("x recycled", "bf slag", "in", 10),
                           fact("y sold", "bf slag", "in", 90)])
        r = stream_balance(G)[0]
        self.assertEqual((r["status_a"], r["status_b"], r["verdict"]), ("OK", "REVIEW", None))

    def test_kg_json_unchanged(self):
        tmp = ROOT / "uploads" / "_test_network_tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        try:
            save_network(self.tata, tmp / "network.json")
            self.assertTrue((tmp / "network.json").exists())
        finally:
            shutil.rmtree(tmp)
        self.assertEqual(sha(KG), self.kg_before)

    @classmethod
    def tearDownClass(cls):
        assert sha(KG) == cls.kg_before, "data/kg.json changed during the network tests"


if __name__ == "__main__":
    unittest.main()
