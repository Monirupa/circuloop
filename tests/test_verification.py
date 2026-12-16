"""Tests for team verification (Phase 8B): the confirmation rule, the three states in the insight engine
(no file / CONFIRMED / DISPUTED), the pack builder and the import script. Never touches data/kg.json."""
import csv
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

import verification as V  # noqa: E402
from graph.builder import load_canonical_csv  # noqa: E402
from insights.engine import as_json, compute_outputs, insights  # noqa: E402

KG_SHA = hashlib.sha256((ROOT / "data/kg.json").read_bytes()).hexdigest()


def write(path, cols, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(rows)


class TestVerification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.orig = (V.PACK, V.CONFIRMATIONS)
        cls.facts = load_canonical_csv(ROOT / "data/samples/tata_formv_as_upload.csv")

    @classmethod
    def tearDownClass(cls):
        V.PACK, V.CONFIRMATIONS = cls.orig
        V._cache.clear()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_engine(self, pack=None, conf=None):
        V.PACK = pack or self.tmp / "no_pack.csv"
        V.CONFIRMATIONS = conf or self.tmp / "no_confirmations.csv"
        V._cache.clear()
        G, M, out = compute_outputs(self.facts)
        return G, insights(G, M, out)

    def target(self):
        """An insight capped from action to review only because its fact evidence is unconfirmed."""
        G, ins = self.run_engine()
        t = next(i for i in ins if i["severity_before_cap"] == "action" and i["severity"] == "review" and i["weakest_basis"] != "ASSUMED"
                 and i["evidence"] and all(e["type"] == "fact" and e["unconfirmed"] for e in i["evidence"]))
        idx = {e.get("fact_id"): e for _, _, e in G.edges(data=True) if e.get("fact_id")}
        keys = [V.key_from_note(idx[e["fact_id"]].get("note"), idx[e["fact_id"]].get("page")) for e in t["evidence"]]
        self.assertTrue(all(keys), "every evidence fact must carry a file, page and printed value in its note")
        return ins, t, keys

    def pack_with(self, keys, results):
        pack, conf = self.tmp / "pack.csv", self.tmp / "conf.csv"
        write(pack, ["item_id", "kind", "pdf_page", "match_key_file", "match_key_column", "match_key_value", "match_key_pathway"],
              [{"item_id": f"T{i}", "kind": "extended fact", "pdf_page": k[1], "match_key_file": k[0], "match_key_column": k[2],
                "match_key_value": k[3], "match_key_pathway": ""} for i, k in enumerate(keys)])
        write(conf, ["item_id", "checker", "date", "result", "comment"],
              [{"item_id": f"T{i}", "checker": "Tester", "date": "2026-12-13", "result": r, "comment": ""} for i, r in enumerate(results)])
        return pack, conf

    def test_rule(self):
        a = V.aggregate([{"item_id": "x", "checker": "A", "date": "d1", "result": "match"},
                         {"item_id": "x", "checker": "B", "date": "d2", "result": "mismatch"},
                         {"item_id": "y", "checker": "A", "date": "d1", "result": "match"},
                         {"item_id": "z", "checker": "A", "date": "d1", "result": "unreadable"}])
        self.assertEqual((a["x"]["status"], a["y"]["status"], a["z"]["status"]), ("DISPUTED", "CONFIRMED", "UNCONFIRMED"))
        self.assertEqual(a["x"]["by"], "B")

    def test_state_1_no_file_and_empty_file_are_identical(self):
        _, ins_none = self.run_engine()
        empty = self.tmp / "empty.csv"
        write(empty, ["item_id", "checker", "date", "result", "comment"], [])
        _, ins_empty = self.run_engine(pack=ROOT / "docs/verification/pack.csv", conf=empty)
        self.assertEqual(as_json(ins_none), as_json(ins_empty))
        self.assertFalse(any("confirmation" in e or "disputed" in e for i in ins_none for e in i["evidence"]))

    def test_state_2_confirmed_lifts_unconfirmed_and_cap(self):
        _, t, keys = self.target()
        pack, conf = self.pack_with(keys, ["match"] * len(keys))
        _, ins = self.run_engine(pack, conf)
        t2 = next(i for i in ins if i["id"] == t["id"])
        self.assertEqual(t2["severity"], "action")
        self.assertTrue(all(e["unconfirmed"] is False and e["confirmation"]["status"] == "CONFIRMED" for e in t2["evidence"]))

    def test_state_3_disputed_badge_and_cap(self):
        _, t, keys = self.target()
        pack, conf = self.pack_with(keys, ["mismatch"] + ["match"] * (len(keys) - 1))
        _, ins = self.run_engine(pack, conf)
        t3 = next(i for i in ins if i["id"] == t["id"])
        self.assertEqual(t3["severity"], "review")
        self.assertTrue(t3["evidence"][0]["disputed"])
        self.assertTrue(any("DISPUTED" in a for a in t3["assumptions"]))

    def test_pack_and_import(self):
        out = subprocess.run([sys.executable, "-I", str(ROOT / "scripts/build_verification_pack.py")], capture_output=True, text=True, timeout=300)
        self.assertEqual(out.returncode, 0, out.stderr)
        pack = list(csv.DictReader(open(ROOT / "docs/verification/pack.csv", encoding="utf-8")))
        self.assertEqual(len(pack), len({r["item_id"] for r in pack}))
        rows = [r for c in range(1, 5) for r in csv.DictReader(open(ROOT / f"docs/verification/checker_{c}.csv", encoding="utf-8"))]
        own = [r for r in rows if not r["overlap"].startswith("second")]
        self.assertEqual(sorted(r["item_id"] for r in own), sorted(r["item_id"] for r in pack), "every item exactly once as own work")
        second = [r for r in rows if r["overlap"].startswith("second")]
        self.assertLessEqual(abs(len(second) - 0.10 * len(pack)), 1, "about a 10 % agreement sample")
        first_checker = {}
        for c in range(1, 5):
            for r in csv.DictReader(open(ROOT / f"docs/verification/checker_{c}.csv", encoding="utf-8")):
                if not r["overlap"].startswith("second"):
                    first_checker[r["item_id"]] = c
        for c in range(1, 5):
            for r in csv.DictReader(open(ROOT / f"docs/verification/checker_{c}.csv", encoding="utf-8")):
                if r["overlap"].startswith("second"):
                    self.assertNotEqual(first_checker[r["item_id"]], c, "the second check goes to another person")
        # each (document, page) of own items belongs to one person
        owner = {}
        for c in range(1, 5):
            for r in csv.DictReader(open(ROOT / f"docs/verification/checker_{c}.csv", encoding="utf-8")):
                if not r["overlap"].startswith("second"):
                    self.assertEqual(owner.setdefault((r["document"], r["pdf_page"]), c), c)
        first = csv.DictReader(open(ROOT / "docs/verification/checker_1.csv", encoding="utf-8")).__next__()
        self.assertTrue(any(r["priority"] for r in pack) and (first["priority"] or not any(r["priority"] for r in own if first_checker[r["item_id"]] == 1)))
        # import into a temporary confirmations file
        ret = self.tmp / "returned.csv"
        write(ret, ["item_id", "checker", "date", "result", "comment", "overlap"],
              [{"item_id": pack[0]["item_id"], "checker": "A", "date": "2026-12-13", "result": "match", "comment": "", "overlap": ""},
               {"item_id": pack[1]["item_id"], "checker": "A", "date": "2026-12-13", "result": "", "comment": "", "overlap": ""}])
        conf = self.tmp / "conf_import.csv"
        code = ("import sys; sys.path.insert(0, r'%s'); import verification as V; from pathlib import Path; V.CONFIRMATIONS = Path(r'%s');"
                "import importlib.util as u; s = u.spec_from_file_location('ic', r'%s'); m = u.module_from_spec(s); s.loader.exec_module(m);"
                "m.CONFIRMATIONS = V.CONFIRMATIONS; sys.exit(m.main([r'%s']))") % (ROOT / "app", conf, ROOT / "scripts/import_confirmations.py", ret)
        r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=120, cwd=ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        got = list(csv.DictReader(open(conf, encoding="utf-8")))
        self.assertEqual([(g["item_id"], g["result"]) for g in got], [(pack[0]["item_id"], "match")])
        self.assertIn("agreement on the overlap sample", r.stdout)

    def test_kg_untouched(self):
        self.assertEqual(hashlib.sha256((ROOT / "data/kg.json").read_bytes()).hexdigest(), KG_SHA)


if __name__ == "__main__":
    unittest.main()
