"""Insight fixes A1-A3 (Phase 7 part 7). Run: venv\\Scripts\\python.exe -m unittest discover -s tests"""
import csv
import io
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "scripts"))

import insights_report as IR  # noqa: E402
from ingest import store  # noqa: E402
from insights import engine as E  # noqa: E402
from insights import routes as R  # noqa: E402
from starlette.responses import JSONResponse  # noqa: E402


class TestA1Confirmation(unittest.TestCase):
    def test_visual_match_without_team_is_unconfirmed(self):
        self.assertTrue(E.unconfirmed("printed text '1'; visual check VISUAL_MATCH"))
        self.assertTrue(E.unconfirmed("TEXT EXTRACTION ONLY (pdftotext -table), visual check pending"))
        self.assertFalse(E.unconfirmed("visual check VISUAL_MATCH; team confirmed 2027-01-05"))
        self.assertFalse(E.unconfirmed("no check information"))

    def test_tata_r3_capped_at_review(self):
        I = E.insights(*IR.run("tata_formv_as_upload"))
        r3 = [i for i in I if i["rule_id"] == "R3"]
        self.assertTrue(r3 and all(i["severity"] == "review" for i in r3))
        self.assertEqual(sum(i["severity"] == "action" for i in I), 10)       # the 10 R1 data gaps (no facts cited)
        self.assertTrue(all(i["rule_id"] == "R1" and not any(e.get("type") == "fact" for e in i["evidence"])
                            for i in I if i["severity"] == "action"))


class TestA3Grouping(unittest.TestCase):
    def test_identical_copies_grouped_versions_kept_apart(self):
        G, M, out = IR.run("tata_formv_as_upload")
        r2 = [i for i in E.insights(G, M, out) if i["rule_id"] == "R2"]
        grouped = [i for i in r2 if "same stream-year, also printed in" in i["statement"]]
        self.assertTrue(grouped)
        for i in grouped:                                                   # figures unchanged: they resolve to a balance row
            for s in i["source_values"]:
                self.assertEqual(E.resolve(out, s["path"]), s["value"])
        ld24 = [i for i in r2 if i["period"] == "2023-24" and i["labels"][0].startswith("LD")]
        self.assertEqual(len(ld24), 2)                                     # two printed versions: two insights, none chosen


class TestA2Cache(unittest.TestCase):
    def test_cached_equals_uncached_and_invalidates(self):
        data = (ROOT / "data/samples/tata_formv_as_upload.csv").read_bytes()
        meta = store.save_upload("cache_test.csv", data)
        uid = meta["id"]
        try:
            m = meta["suggested_mapping"]
            store.apply_upload_mapping(uid, m)
            _, first, hit1 = R._cached_insights(uid)
            _, second, hit2 = R._cached_insights(uid)
            self.assertEqual((hit1, hit2), (False, True))
            self.assertEqual(JSONResponse(first).body, JSONResponse(second).body)
            _, G, M, out = R._run(uid)
            import json
            self.assertEqual(JSONResponse(json.loads(E.as_json(E.insights(G, M, out)))).body, JSONResponse(second).body)
            store.apply_upload_mapping(uid, {**m, "unit_overrides": {"Tons": {"to": "t", "assumption": "x", "confirmed_by": "TEST"}}})
            _, _, hit3 = R._cached_insights(uid)
            self.assertFalse(hit3)                                         # mapping changed: recomputed
        finally:
            shutil.rmtree(store.UPLOADS / uid, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
