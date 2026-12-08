"""Plausibility check (not accuracy) with production from the EC compliance reports.

BF slag per tonne of HOT METAL vs the Indian Minerals Yearbook 2018 band 300-540 kg per tonne of "pig or crude
iron" (hot metal treated as pig iron: ASSUMED equivalence); LD slag per tonne of CRUDE STEEL vs 150-200 kg per
tonne of liquid steel (crude steel as a proxy for liquid steel: ASSUMED). Reference: IMYB 2018 (Part- II),
57th Edition, 'Slag - Iron and Steel' (Advanced Release), printed p. 16-2 (PDF text, not visually checked).

Every year with production (FY2019-20 to FY2023-24), every printed slag version, every distinct production
printing. Printed values only; nothing is fitted.

Run from the project folder:   .\\venv\\Scripts\\python.exe -I scripts\\slag_plausibility_production.py
Writes results/slag_plausibility_production.md and .csv.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "scripts"))
import consistency as C  # noqa: E402
import simulation as SIM  # noqa: E402
from simulation_validation_production import production_options  # noqa: E402

BANDS = {"BF": (300, 540, "hot metal", "kg per t pig or crude iron (hot metal as pig iron, ASSUMED)"),
         "LD": (150, 200, "crude steel", "kg per t liquid steel (crude steel as proxy, ASSUMED)")}
prod = production_options()
res = C.balance(C.load_graph(ROOT / "data" / "kg.json"))["results"]
rows = []
for r in res:
    for t, label in prod.get((r["stream"], r["fy"]), []):
        k = SIM.slag_per_tonne(r["generated_t"], t)
        lo, hi, base, unit = BANDS[r["stream"]]
        rows.append({"fy": r["fy"], "stream": r["stream"], "slag_version": f"FY{r['statement_fy']} statement ({r['column']})",
                     "slag_generated_t": r["generated_t"], "production_basis": base, "production_t": t, "production_source": label,
                     "kg_per_t": round(k, 1), "band": f"{lo}-{hi} {unit}", "within_band": lo <= k <= hi,
                     "slag_evidence": r["evidence"], "production_evidence": "text-extraction only"})
rows.sort(key=lambda x: (x["fy"], x["stream"], x["slag_version"], x["production_source"]))
with open(ROOT / "results" / "slag_plausibility_production.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
L = ["# Slag per tonne with hot metal and crude steel: plausibility check (not accuracy)", "",
     "**Plausibility only. Printed slag / printed production; nothing fitted.** Reference: Indian Minerals Yearbook 2018 (Part- II : "
     "Metals and Alloys), 57th Edition, 'Slag - Iron and Steel' (Advanced Release), IBM, printed p. 16-2 (read from PDF text).", "",
     "Production: EC compliance reports (`data/eccr_production_extracted.csv`), text extraction only. FY2024-25 and FY2025-26: no production printed.", "",
     "| FY | Stream | Slag version | Slag generated (t) | Per | Production (t) | Production source | kg/t | Band | Within? |",
     "|---|---|---|---|---|---|---|---|---|---|"]
for x in rows:
    L.append(f"| {x['fy']} | {x['stream']} | {x['slag_version']} | {x['slag_generated_t']:,} | {x['production_basis']} | {x['production_t']:,} | "
             f"{x['production_source']} | {x['kg_per_t']} | {x['band']} | {'yes' if x['within_band'] else 'no'} |")
(ROOT / "results" / "slag_plausibility_production.md").write_text("\n".join(L) + "\n", encoding="utf-8")
for x in rows:
    print(x["fy"], x["stream"], x["slag_version"][:22].ljust(22), x["production_t"], x["kg_per_t"], "in band" if x["within_band"] else "OUT")
