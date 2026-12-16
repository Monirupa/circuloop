"""Tests for the /platform dashboard (Phase 7A-7): page and assets load, no external URLs (CDN check), every API the
UI calls exists, the helper endpoints, untrusted text stays text, the number/unit helper (node), and the old
dashboard's index.html and style.css are unchanged. Built-in unittest with the FastAPI test client."""
import hashlib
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
from ingest import store as S  # noqa: E402

PLATFORM = ROOT / "app" / "static" / "platform"
XSS = '<script>alert("x")</script><b>bold</b> slag'
# XML namespace identifier passed to createElementNS; it is never fetched
ALLOWED_URLS = {"http://www.w3.org/2000/svg"}
OLD = {"app/static/index.html": "aaf69ac38bdfbd639fbb2cf1306685d1d5d11d67526c0ce3d5914aa6fbc7e62b",
       "app/static/style.css": "08cf4bdfee9a75fcb7b803bd71b92423ebd86763c02fe742eb81f659cfbdc049"}


def ui_files(*exts):
    return [p for p in PLATFORM.rglob("*") if p.suffix in exts]


class PlatformUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = TestClient(main.app)
        cls.made = []

    @classmethod
    def tearDownClass(cls):
        for u in cls.made:
            shutil.rmtree(S.UPLOADS / u, ignore_errors=True)

    def test_platform_page_and_assets_load(self):
        r = self.c.get("/platform")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Advisory decision support. Not connected to plant control.", r.text)
        refs = re.findall(r'(?:src|href)="(/static/platform/[^"]+)"', r.text)
        self.assertTrue(refs)
        # follow ES module imports from app.js
        seen, todo = set(), list(refs)
        while todo:
            u = todo.pop()
            if u in seen:
                continue
            seen.add(u)
            a = self.c.get(u)
            self.assertEqual(a.status_code, 200, u)
            if u.endswith(".js"):
                base = u.rsplit("/", 1)[0]
                for imp in re.findall(r'from\s+"(\.{1,2}/[^"]+)"', a.text):
                    parts = (base + "/" + imp).split("/")
                    out = []
                    for p in parts:
                        if p == "..":
                            out.pop()
                        elif p != ".":
                            out.append(p)
                    todo.append("/".join(out))
        self.assertGreaterEqual(len(seen), 10)
        self.assertEqual(seen, {"/static/platform/" + str(p.relative_to(PLATFORM)).replace("\\", "/")
                                for p in ui_files(".js", ".css")}, "every asset is reachable from the page")

    def test_no_external_urls(self):
        pat = re.compile(r"""(?:https?:)?//[A-Za-z0-9.-]+\.[A-Za-z]{2,}[^\s"'`)]*""")
        for p in ui_files(".html", ".js", ".css"):
            text = p.read_text(encoding="utf-8")
            found = {u for u in pat.findall(text)} - ALLOWED_URLS
            self.assertFalse(found, f"external URL in {p.name}: {found}")
            self.assertNotRegex(text, r"@import\s+url|fonts\.googleapis|cdn", p.name)

    def test_every_api_the_ui_calls_exists(self):
        paths = [p for p in main.app.openapi()["paths"] if p.startswith("/api/")]
        rx = [(re.compile("^" + re.sub(r"\{[^}]+\}", "[^/]+", path) + "$"), path) for path in paths]
        calls = set()
        for p in ui_files(".js"):
            for m in re.findall(r"[`\"](/api/[^`\"]*)[`\"]", p.read_text(encoding="utf-8")):
                calls.add(re.sub(r"\$\{[^}]*\}", "X", m).split("?")[0])
        self.assertGreaterEqual(len(calls), 12, calls)
        for u in sorted(calls):
            self.assertTrue(any(r.match(u) for r, _ in rx), f"UI calls {u}, which no route serves")

    def test_no_raw_html_sinks(self):
        for p in ui_files(".js"):
            text = p.read_text(encoding="utf-8")
            for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
                self.assertNotIn(sink, text, f"{p.name} uses {sink}")

    def test_untrusted_material_name_is_data(self):
        csv = ("period,process_id,material,direction,quantity,unit,basis,source_doc,page,note\n"
               f'T1,ui_test_proc,"{XSS.replace(chr(34), chr(34) * 2)}",out,5,t,ASSUMED,"UI test file; not plant data",,SYNTHETIC\n').encode()
        m = self.c.post("/api/upload", files={"file": ("xss.csv", csv, "text/csv")}).json()
        self.made.append(m["id"])
        fields = {k: {"column": v["column"], "constant": v["constant"]} for k, v in m["suggested_mapping"]["fields"].items()}
        self.assertEqual(self.c.post(f"/api/upload/{m['id']}/mapping", json={"fields": fields}).status_code, 200)
        facts = self.c.get(f"/api/platform/uploads/{m['id']}/facts").json()["facts"]
        self.assertEqual(facts[0]["material"], XSS, "the name is passed through unchanged as data")
        self.assertEqual(facts[0]["fact_id"], "r1")
        net = self.c.get(f"/api/network/{m['id']}").json()
        self.assertIn(XSS, str(net["unmatched"]) + str(net["unclassified"]) + str([n.get("label") for n in net["nodes"]]))
        ups = self.c.get("/api/platform/uploads").json()
        self.assertTrue(next(u for u in ups["uploads"] if u["id"] == m["id"])["synthetic"])
        # the escaping helper (used where text is built as a string) and the textContent-only builder are tested in node
        # (tests/format.test.mjs) and in the browser smoke test (scripts/ui_smoke.py)

    def test_helper_endpoints(self):
        ups = self.c.get("/api/platform/uploads").json()
        self.assertEqual(set(ups["samples"]), {p.stem for p in (ROOT / "data" / "samples").glob("*.csv")})
        self.assertEqual(self.c.post("/api/platform/samples/not_a_sample").status_code, 404)
        r = self.c.post("/api/platform/samples/synthetic_factory").json()
        self.made.append(r["id"])
        self.assertTrue(r["mapped"])
        self.assertTrue(r["synthetic"])
        d = self.c.get(f"/api/platform/uploads/{r['id']}").json()
        self.assertEqual(d["report"]["facts_accepted"], r["facts"])
        self.assertEqual(self.c.get("/api/platform/uploads/0123456789abcdef").status_code, 404)
        self.assertEqual(self.c.get("/api/platform/uploads/0123456789abcdef/facts").status_code, 404)
        cat = self.c.get("/api/platform/catalogue").json()
        self.assertTrue(cat["families"])
        for c in cat["couplings"]:
            if c["coefficient"] is None:
                self.assertEqual(c["text"], f"effect: {c['direction_of_effect']} {c['affects']}, not quantified")
        u = self.c.get("/api/platform/units").json()
        self.assertIn("tons", u["ambiguous"])
        self.assertIn("roughly 10 percent", u["short_ton_statement"])
        self.assertEqual(u["canonical_units"], ["t", "MWh", "GJ", "m3"])

    def test_old_dashboard_files_unchanged(self):
        for rel, sha in OLD.items():
            # line endings normalised: git may convert them on checkout, which is not a change to the file
            self.assertEqual(hashlib.sha256((ROOT / rel).read_bytes().replace(b"\r\n", b"\n")).hexdigest(), sha, rel)
        self.assertIn('href="/platform"', (ROOT / "app/static/app.js").read_text(encoding="utf-8"))

    def test_twin_view_reads_the_state_and_forwards_old_links(self):
        twin = (PLATFORM / "js" / "pages" / "twin.js").read_text(encoding="utf-8")
        self.assertIn("/api/sim/state", twin)
        self.assertIn("no live plant link", twin)
        old = self.c.get("/static/twin/index.html")
        self.assertEqual(old.status_code, 200)
        self.assertIn("/platform#/twin", old.text)
        self.assertNotRegex(old.text, r"https?://")
        self.assertEqual(self.c.get("/api/sim/state").status_code, 200)
        self.assertEqual(old.headers.get("cache-control"), "no-cache", "the old address must never serve a cached placeholder")
        self.assertIn('href="/platform#/twin"', (ROOT / "app/static/app.js").read_text(encoding="utf-8"))

    def test_no_hard_coded_plant_or_company_names(self):
        names = re.compile(r"\b(Tata|JSW|Nuvoco|Dalmia|UltraTech|ACC|SAIL)\b")
        for p in ui_files(".html", ".js", ".css"):
            found = names.findall(p.read_text(encoding="utf-8"))
            self.assertFalse(found, f"{p.name} hard-codes {sorted(set(found))}; such names may only arrive in API data")

    def test_new_pages_are_routed_and_load(self):
        app_js = (PLATFORM / "js" / "app.js").read_text(encoding="utf-8")
        for page in ("scenarios", "forecast", "pathways", "buyers", "assistant", "validation", "twin"):
            self.assertIn(f"{page}: render", app_js.replace("scenarios: renderScenarios", "scenarios: render"), page)
            self.assertTrue((PLATFORM / "js" / "pages" / f"{page if page != 'scenarios' else 'scenarios'}.js").exists())
        self.assertNotIn("next release", app_js)

    def test_7b_helper_endpoints(self):
        w = self.c.get("/api/platform/energy-walkforward").json()
        self.assertIn("different plant", w["data"])
        self.assertTrue(w["rows"] and w["folds"])
        lo, hi = w["flag_rate_pct_range_A"]
        self.assertLessEqual(lo, hi)
        self.assertNotIn("flags", w["rows"][0])
        v = self.c.get("/api/platform/validation-summary").json()
        self.assertIn("by_error_type", v["consistency"]["summary"])
        self.assertTrue(v["limitations"])
        q = self.c.get("/api/platform/eval-questions").json()["questions"]
        self.assertTrue(all(set(x) == {"id", "kind", "q"} for x in q))
        r = self.c.post("/api/platform/samples/synthetic_factory").json()
        self.made.append(r["id"])
        ser = self.c.get(f"/api/forecast/{r['id']}/series").json()["series"][0]["series"]
        hist = self.c.get(f"/api/platform/uploads/{r['id']}/series-history", params={"series": ser}).json()
        self.assertEqual(len(hist["points"]), self.c.get(f"/api/forecast/{r['id']}", params={"series": ser}).json()["length"])
        self.assertEqual(self.c.get(f"/api/platform/uploads/{r['id']}/series-history").status_code, 400)
        self.assertEqual(self.c.get(f"/api/platform/uploads/{r['id']}/series-history", params={"series": "nope"}).status_code, 404)

    def test_scenario_notes_are_data_and_do_not_break_insights(self):
        r = self.c.post("/api/platform/samples/synthetic_factory").json()
        self.made.append(r["id"])
        self.assertEqual(self.c.post("/api/sim/run", json={"upload_id": r["id"], "scenario": {"name": XSS, "levers": [], "coefficients": {}}}).status_code, 400)
        run = self.c.post("/api/sim/run", json={"upload_id": r["id"], "scenario": {"name": "t_notes", "levers": [], "coefficients": {"c_bf_slag_cement": 0.5}}})
        self.assertEqual(run.status_code, 200)
        self.assertEqual(self.c.post(f"/api/platform/uploads/{r['id']}/scenario-notes", json={"scenario": "t_notes", "note": "x"}).status_code, 400)
        n = self.c.post(f"/api/platform/uploads/{r['id']}/scenario-notes", json={"scenario": "t_notes", "by": "Tester", "note": XSS,
                                                                              "coefficients": {"c_bf_slag_cement": 0.5}}).json()
        self.assertEqual(n["note"], XSS)
        self.assertEqual(n["label"], "user-entered, ASSUMED")
        d = S.UPLOADS / r["id"]
        self.assertTrue((d / "scenario_notes" / "t_notes.json").exists())
        self.assertEqual(sorted(p.name for p in (d / "scenarios").glob("*.json")), ["t_notes.json"])
        self.assertEqual(self.c.get(f"/api/insights/{r['id']}").status_code, 200, "a saved note must not break the insight engine")

    def test_untrusted_text_on_new_inputs_stays_data(self):
        r = self.c.post("/api/platform/samples/synthetic_factory").json()
        self.made.append(r["id"])
        # property fields: a non-number is refused by the API (the page shows the 400 as a plain message)
        self.assertEqual(self.c.get(f"/api/matching/{r['id']}", params={"stream": "bf_slag", "iron": XSS}).status_code, 400)
        a = self.c.post("/api/assistant/chat", json={"upload_id": r["id"], "session_id": "t-ui-xss", "message": XSS})
        self.assertIn(a.status_code, (200, 429))
        # the page renders answers, questions, notes and names with textContent only (test_no_raw_html_sinks) and the
        # browser smoke test checks that these strings show as text with no element created and no script run

    def test_number_and_unit_helper(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed; run tests/format.test.mjs where node is available")
        for t in ("format.test.mjs", "banner.test.mjs"):   # banner rule: SYNTHETIC only where upload figures appear
            r = subprocess.run([node, str(ROOT / "tests" / t)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, t + ": " + r.stdout + r.stderr)
        app_js = (PLATFORM / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("bannersFor(page", app_js, "the shell must use the tested banner rule")


if __name__ == "__main__":
    unittest.main()
