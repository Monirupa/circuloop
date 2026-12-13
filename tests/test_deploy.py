"""Tests for deployment safety (Phase 8E): hosted-mode upload guard, health endpoints, secrets scan."""
import importlib.util
import os
import shutil
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from fastapi.testclient import TestClient  # noqa: E402

import hosting  # noqa: E402
import main  # noqa: E402

spec = importlib.util.spec_from_file_location("scan_secrets", ROOT / "scripts" / "scan_secrets.py")
scan = importlib.util.module_from_spec(spec); spec.loader.exec_module(scan)
ENV = ("RENDER", "CIRCULOOP_HOSTED", "CIRCULOOP_ALLOW_UPLOAD")
CSV = b"period,process_id,material,direction,quantity,unit,basis,source_doc,page,note\nT1,p,bf slag,out,5,t,ASSUMED,test,,SYNTHETIC\n"


class TestDeploy(unittest.TestCase):
    def setUp(self):
        self.saved = {k: os.environ.get(k) for k in ENV}
        for k in ENV:
            os.environ.pop(k, None)
        hosting._hits.clear()
        self.c = TestClient(main.app)
        self.made = []

    def tearDown(self):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        for u in self.made:
            shutil.rmtree(hosting.UPLOADS / u, ignore_errors=True)

    def up(self, data=CSV, name="t.csv"):
        r = self.c.post("/api/upload", files={"file": (name, data, "text/csv")})
        if r.status_code == 200:
            self.made.append(r.json()["id"])
        return r

    def test_local_unchanged(self):
        self.assertEqual(set(self.c.get("/api/health").json()), {"status", "test_rows"})
        self.assertEqual(self.up().status_code, 200)
        self.assertEqual(self.c.get("/api/platform/health").json()["mode"], "local")

    def test_hosted_uploads_disabled_but_samples_load(self):
        os.environ["CIRCULOOP_HOSTED"] = "1"
        self.assertEqual(self.up().status_code, 403)
        self.assertEqual(self.c.post("/api/upload/0123456789abcdef/mapping", json={"fields": {}}).status_code, 403)
        r = self.c.post("/api/platform/samples/synthetic_factory")
        self.assertEqual(r.status_code, 200); self.made.append(r.json()["id"])
        os.environ.pop("CIRCULOOP_HOSTED")
        os.environ["RENDER"] = "true"
        self.assertEqual(self.up().status_code, 403, "the RENDER variable alone means hosted")

    def test_hosted_uploads_enabled_limits(self):
        os.environ["CIRCULOOP_HOSTED"] = "1"; os.environ["CIRCULOOP_ALLOW_UPLOAD"] = "1"
        self.assertEqual(self.up(b"x" * (hosting.MAX_HOSTED_BYTES + 10)).status_code, 413)
        self.assertEqual(self.up(name="t.exe").status_code, 400)          # type check of app/ingest/store.py
        hosting._hits.clear()
        codes = [self.up().status_code for _ in range(hosting.UPLOADS_PER_HOUR + 1)]
        self.assertEqual(codes[:-1], [200] * hosting.UPLOADS_PER_HOUR)
        self.assertEqual(codes[-1], 429)

    def test_cleanup_deletes_only_old_uploads_when_hosted(self):
        old = self.up().json()["id"]; new = self.up().json()["id"]
        t = time.time() - hosting.MAX_AGE_S - 60
        os.utime(hosting.UPLOADS / old, (t, t))
        os.environ["CIRCULOOP_HOSTED"] = "1"
        self.c.post("/api/platform/samples/not_a_sample")              # any sample or upload request triggers the cleanup
        self.assertFalse((hosting.UPLOADS / old).exists())
        self.assertTrue((hosting.UPLOADS / new).exists())

    def test_health_reveals_no_secret_or_path(self):
        os.environ["CIRCULOOP_HOSTED"] = "1"
        h = self.c.get("/api/platform/health").json()
        self.assertEqual(set(h), {"status", "version", "mode", "uploads", "assistant"})
        self.assertEqual(h["mode"], "hosted")
        text = str(h)
        for bad in ("sk-ant", "\\", str(ROOT), "Users", "ANTHROPIC_API_KEY"):
            self.assertNotIn(bad, text)

    def test_secret_scanner(self):
        # fake keys are assembled at run time so that this file itself never contains a key-like string
        fake_ant, fake_aws = "sk-" + "ant-" + "abcdefghijklmnop", "AK" + "IA" + "ABCDEFGHIJKLMNOP"
        hits = scan.scan_text(f"x = '{fake_ant}' and {fake_aws} and sk-ant-CANARY-9999-test")
        kinds = sorted(k for k, _ in hits)
        self.assertIn("anthropic key", kinds); self.assertIn("aws access key", kinds); self.assertIn("canary (test fixture)", kinds)
        self.assertEqual(scan.scan_text("nothing secret here; token = short"), [])
        self.assertEqual(scan.main(), 0, "the repository history must contain no key-like strings")


if __name__ == "__main__":
    unittest.main()
