"""Coverage report for the public water samples (W3). Uploads each CSV through POST /api/upload, applies the suggested
mapping (no unit override), builds the network and prints: the quality report (accepted / rejected rows and reasons),
names the catalogue did not recognise, coverage per family, and what the process_water family still lacks.
The test uploads are deleted at the end. Nothing in the catalogue or the engine is changed.

Run: venv\\Scripts\\python.exe scripts\\report_water_coverage.py
"""
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
from ingest import store  # noqa: E402

SAMPLES = ["tata_formv_water", "tata_company_esg"]


def main_():
    c = TestClient(main.app)
    made = []
    try:
        for name in SAMPLES:
            data = (ROOT / "data" / "samples" / f"{name}.csv").read_bytes()
            up = c.post("/api/upload", files={"file": (f"{name}.csv", data, "text/csv")}).json()
            made.append(up["id"])
            fields = {k: {"column": v["column"], "constant": v["constant"]} for k, v in up["suggested_mapping"]["fields"].items()}
            r = c.post(f"/api/upload/{up['id']}/mapping", json={"fields": fields})
            rep = r.json()["report"] if r.status_code == 200 else {"error": r.text}
            print(f"\n=== {name}.csv: {up['rows']} rows")
            print(f"accepted {rep.get('facts_accepted')}, rejected {rep.get('rows_rejected')}; basis counts {rep.get('basis_counts')}")
            reasons = Counter(v["message"].split(":")[0] if v["validator"] in ("unit", "parse") else v["validator"] for v in rep.get("violations", []))
            for v in rep.get("violations", [])[:4]:
                print(f"  [{v['validator']}] {v['message'][:170]}")
            print(f"  findings by validator: {rep.get('violations_by_validator')}")
            net = c.get(f"/api/network/{up['id']}")
            if net.status_code != 200:
                print(f"network: {net.status_code} {net.text[:200]}"); continue
            n = net.json()
            print(f"unmatched materials: {n['unmatched']['materials']}")
            print(f"unmatched process ids: {n['unmatched']['process_ids']}")
            cov = c.get(f"/api/network/{up['id']}/coverage").json()["families"]
            for f in cov:
                print(f"  {f['family']:16s} {f['status']:8s} present={[(x['material'], x['direction']) for x in f['fields_present']]} "
                      f"missing={[(x['material'], x['direction']) for x in f['fields_missing']]}")
            pw = next(f for f in cov if f["family"] == "process_water")
            print(f"process_water: status {pw['status']}; missing fields {[(x['material'], x['direction'], x.get('unit')) for x in pw['fields_missing']]}; "
                  "the recycle route (water_recycle) needs a figure for effluent sent to recycling, which no row gives")
    finally:
        for u in made:
            shutil.rmtree(store.UPLOADS / u, ignore_errors=True)


if __name__ == "__main__":
    main_()
