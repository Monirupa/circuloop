"""Potential buyers page tests. Run: venv\\Scripts\\python.exe -m unittest discover -s tests
Quotes are checked against the source files that are on this computer (data/sources/ is git-ignored)."""
import csv
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
from graph.builder import build_network, load_canonical_csv  # noqa: E402
from ingest import store as S  # noqa: E402
from matching import buyers as B  # noqa: E402
from matching import engine as E  # noqa: E402

M = ROOT / "data" / "matching"
MONEY = re.compile(r"\bprice|\bcost|\bpay(s|ing)?\b|will buy|\bbuys\b|purchas|rupee|₹|\bINR\b|saving|\bcheapest|best offer", re.I)
NO_EVIDENCE = {"L&T", "IRB Infrastructure"}


def rows(name):
    with open(M / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def net(sample):
    return build_network(load_canonical_csv(ROOT / f"data/samples/{sample}.csv"))


class TestBuyers(unittest.TestCase):
    def test_records_are_complete_and_sourced(self):
        src, ids = B.sources(), set()
        for r in rows("buyer_records.csv"):
            self.assertNotIn(r["record_id"], ids)
            ids.add(r["record_id"])
            self.assertIn(r["source_id"], src)
            self.assertIn(r["evidence_class"], ("CONFIRMED_PATHWAY", "PROCESSING_PARTNER"), r["record_id"])
            self.assertIn(r["role"], B.ROLES)
            self.assertIn(r["group"], [g["id"] for g in B.GROUPS])
            self.assertTrue(r["quote"] and r["evidence_period"] and r["industry"] and r["use"], r["record_id"])
            self.assertLessEqual(len(r["quote"].split()), 25)
            if not src[r["source_id"]]["file"].endswith(".html"):
                self.assertTrue(r["pdf_page"] and r["printed_page"], r["record_id"])
        for s in src.values():
            self.assertRegex(s["sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(s["url"].startswith("https://") and s["retrieved_on"])

    def test_every_earlier_record_has_a_role_and_leads_have_none(self):
        roles = {r["pathway_id"] for r in rows("buyer_roles.csv")}
        self.assertEqual(roles, {r["pathway_id"] for r in E.records() if r["evidence_class"] != "UNVERIFIED_LEAD"})

    def test_quotes_verify_against_the_files_on_this_computer(self):
        r = subprocess.run([sys.executable, "-I", str(ROOT / "scripts/verify_buyer_quotes.py")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_leads_stay_names(self):
        R = B.buyers(net("tata_formv_as_upload"))
        self.assertEqual(set(R["leads"]), NO_EVIDENCE)
        shown = {c["company"] for g in R["groups"] for c in g["companies"]}
        self.assertFalse(shown & NO_EVIDENCE)

    def test_order_is_evidence_then_alphabet_and_there_is_no_score(self):
        R = B.buyers(net("tata_formv_as_upload"))
        self.assertIsNone(R["score"])
        for g in R["groups"]:
            keys = [(B.ROLES.index(c["role"]), E.TIERS.index(c["evidence_class"]), c["company"].lower()) for c in g["companies"]]
            self.assertEqual(keys, sorted(keys))
            self.assertEqual(len({(c["role"], c["company"]) for c in g["companies"]}), len(keys), "one row per company and role")

    def test_stronger_evidence_replaces_possible(self):
        bf = B.buyers()["groups"][0]
        u = next(c for c in bf["companies"] if c["company"] == "UltraTech Cement")
        self.assertEqual(u["evidence_class"], "CONFIRMED_PATHWAY")
        self.assertTrue(all(r["evidence_class"] != "POTENTIAL_RECIPIENT" for r in u["records"]))

    def test_slag_types_are_not_mixed(self):
        for g in B.buyers()["groups"]:
            for c in g["companies"]:
                for r in c["records"]:
                    m = r["material_class"]
                    if g["id"] == "bf_slag":
                        self.assertTrue("BF slag" in m or "type not stated" in m, m)
                    elif g["id"] == "ld_slag":
                        self.assertTrue("LD" in m or "type not stated" in m, m)
                    else:
                        self.assertIn(m, ("mill_scale", "dust_sludge"))

    def test_no_price_or_deal_words(self):
        R = B.buyers(net("synthetic_factory"))
        texts = [R["disclaimer"], R["order"]] + [g["gap"] for g in R["groups"]]
        texts += [r["requirement"] + " " + r["note"] for g in R["groups"] for r in g["requirements"]]
        texts += [x for g in R["groups"] for c in g["companies"] for x in
                  [c["why"], *c["uses"], *(r["quote"] + " " + r["note"] for r in c["records"])]]
        for t in texts:
            self.assertIsNone(MONEY.search(t), t)

    def test_quantities_are_the_uploads_own(self):
        G = net("synthetic_factory")
        g = {x["id"]: x for x in B.buyers(G)["groups"]}
        self.assertEqual([(q["period"], q["quantity"], q["unit"]) for q in g["bf_slag"]["generated"]], [("SYN-Y5", 44895.6, "t")])
        self.assertTrue(all(q["basis"] == "ASSUMED" for x in g.values() for q in x["generated"]))
        self.assertEqual(B.buyers(G, "SYN-Y1")["groups"][0]["generated"][0]["quantity"], 46158.4)
        self.assertEqual(B.buyers(G, "no such period")["groups"][0]["generated"], [])
        names = {q["name"] for x in g.values() for q in x["generated"]}
        self.assertFalse(names & {"hot metal", "crude steel"}, "products are not by-products")

    def test_endpoint(self):
        c = TestClient(main.app)
        self.assertEqual(c.get("/api/matching/buyers").status_code, 200)
        self.assertEqual(c.get("/api/matching/buyers", params={"upload_id": "0123456789abcdef"}).status_code, 404)
        up = c.post("/api/platform/samples/tata_formv_as_upload").json()["id"]
        try:
            R = c.get("/api/matching/buyers", params={"upload_id": up}).json()
            self.assertEqual([g["id"] for g in R["groups"]], ["bf_slag", "ld_slag", "iron_bearing"])
            self.assertTrue(R["groups"][0]["generated"])
            self.assertEqual(R["groups"][2]["generated"], [])
            self.assertIn("describes the period shown, not today", R["disclaimer"])
            json.dumps(R)
            self.assertEqual(c.get(f"/api/matching/{up}", params={"stream": "bf_slag"}).status_code, 200, "the older endpoint still answers")
        finally:
            shutil.rmtree(S.UPLOADS / up, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
