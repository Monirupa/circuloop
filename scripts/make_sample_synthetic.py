"""Generate a SYNTHETIC factory dataset in the canonical schema, covering every process family of the catalogue.

NOT PLANT DATA. Every row has basis ASSUMED and a source_doc containing "SYNTHETIC". Process and material names
are taken from app/catalog/processes.yaml (nothing plant-specific here). Seeded, so it is reproducible.

For each catalogue process and each of its data fields, one fact per period (5 periods). The first "out" field of
each process (its by-product) is also routed: received quantities at each reuse route (process_id = route id),
with shares drawn at random and a small unrouted remainder, so the balance check has something to check.
All magnitudes are ASSUMED synthetic parameters (below), not estimates of any plant.

Run from the project folder:   .\\venv\\Scripts\\python.exe -I scripts\\make_sample_synthetic.py
Writes data/samples/synthetic_factory.csv.
"""
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from catalog import UNIT_OF_KIND, coverage, load_catalog  # noqa: E402
from ingest.mapping import apply_mapping, suggest_mapping  # noqa: E402
from ingest.schema import COLUMNS  # noqa: E402

SEED = 20261212
PERIODS = [f"SYN-Y{i}" for i in range(1, 6)]
SOURCE = f"SYNTHETIC test dataset (scripts/make_sample_synthetic.py, seed {SEED}); not plant data"
# ASSUMED synthetic magnitude ranges per unit kind (log-uniform base level), year-to-year factor, unrouted remainder
BASE_RANGE = {"mass": (1e4, 1e6), "heat": (1e5, 1e7), "electricity": (1e4, 1e6), "volume": (1e5, 1e7)}
YEAR_FACTOR = (0.9, 1.1)
UNROUTED = (0.0, 0.04)
OUT = ROOT / "data" / "samples" / "synthetic_factory.csv"


def generate():
    rng = np.random.default_rng(SEED)
    cat = load_catalog()
    rows = []
    for p in cat.processes:
        routed = next(f for f in p.data_fields_needed if f.direction == "out")
        for fld in p.data_fields_needed:
            lo, hi = BASE_RANGE[fld.unit_kind]
            base = float(np.exp(rng.uniform(np.log(lo), np.log(hi))))
            material = p.match[fld.material][0]
            for per in PERIODS:
                q = round(base * rng.uniform(*YEAR_FACTOR), 1)
                rows.append(dict(period=per, process_id=p.id, material=material, direction=fld.direction, quantity=q,
                                 unit=UNIT_OF_KIND[fld.unit_kind], basis="ASSUMED", source_doc=SOURCE, page="",
                                 note="SYNTHETIC"))
                if fld is routed:
                    shares = rng.dirichlet(np.ones(len(p.reuse_routes))) * (1 - rng.uniform(*UNROUTED))
                    for r, s in zip(p.reuse_routes, shares):
                        rows.append(dict(period=per, process_id=r.id, material=material, direction="in",
                                         quantity=round(q * float(s), 1), unit=UNIT_OF_KIND[fld.unit_kind], basis="ASSUMED",
                                         source_doc=SOURCE, page="", note=f"SYNTHETIC; routed via {r.id}"))
    return cat, rows


if __name__ == "__main__":
    cat, rows = generate()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    # checks: labels, round trip through the ingest mapping, catalogue coverage
    with open(OUT, newline="", encoding="utf-8") as f:
        back = list(csv.DictReader(f))
    assert all("SYNTHETIC" in r["source_doc"] and r["basis"] == "ASSUMED" for r in back)
    facts, rejected, assumed = apply_mapping(back, suggest_mapping(list(back[0].keys())))
    assert not rejected and not assumed and len(facts) == len(rows), (len(rejected), len(assumed), len(facts))
    for r, fct in zip(rows, facts):
        assert (r["period"], r["process_id"], r["material"], r["direction"], float(r["quantity"]), r["unit"]) == \
               (fct.period, fct.process_id, fct.material, fct.direction, fct.quantity, fct.unit)
    cov = coverage(cat, facts)
    missing = [c["process_id"] for c in cov if not c["data_available"] or any(len(f["periods"]) != len(PERIODS) for f in c["fields"])]
    assert not missing, missing
    print(f"wrote {OUT.relative_to(ROOT)}: {len(rows)} rows, {len(cat.processes)} process families x {len(PERIODS)} periods; "
          f"all SYNTHETIC / ASSUMED; round trip OK; every catalogue field covered in every period")
