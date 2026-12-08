"""Plausibility check (not an accuracy test): slag per tonne of production vs the Indian Minerals Yearbook bands.

Reference: Indian Bureau of Mines, Indian Minerals Yearbook 2018 (Part- II : Metals and Alloys), 57th Edition,
chapter "Slag - Iron and Steel" (Advanced Release), printed page 16-2: BF slag "about 300 to 540 kg per tonne
of pig or crude iron produced"; steel making "150 to 200 kg per tonne of slag ... per tonne of liquid steel".
Read from the PDF text (pdftotext), not visually checked.

Only FY2020-21 and FY2021-22 print crude steel production (data/form_v_production_extracted.csv), and the model
takes printed generation as an input, so the check uses printed generation / printed crude steel.
Hot metal / pig iron is never printed, so the BF band (per tonne of pig iron) cannot be applied like for like.

Run from the project folder:   .\\venv\\Scripts\\python.exe -I scripts\\slag_plausibility.py
Writes results/slag_plausibility.md and results/slag_plausibility.csv.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import consistency as C  # noqa: E402
import simulation as SIM  # noqa: E402

BANDS = {"BF": (300, 540, "kg per tonne of pig or crude iron"), "LD": (150, 200, "kg per tonne of liquid steel")}
REF = ("Indian Minerals Yearbook 2018 (Part- II : Metals and Alloys), 57th Edition, 'Slag - Iron and Steel' "
       "(Advanced Release), IBM, printed p. 16-2 (PDF p. 2); read from PDF text, not visually checked")

prod = [r for r in csv.DictReader(open(ROOT / "data" / "form_v_production_extracted.csv", encoding="utf-8"))
        if r["item"] == "Crude steel production"]
res = C.balance(C.load_graph(ROOT / "data" / "kg.json"))["results"]
rows = []
for p in prod:
    if p["status"] != "AVAILABLE":
        for s in ("BF", "LD"):
            rows.append({"fy": p["fy"], "stream": s, "status": "MISSING (no crude steel production printed)"})
        continue
    t = float(p["quantity_t"])
    for s in ("BF", "LD"):
        r = next(x for x in res if x["stream"] == s and x["fy"] == p["fy"] and x["statement_fy"] == p["fy"] and x["column"] == "current")
        k = SIM.slag_per_tonne(r["generated_t"], t)
        lo_t, hi_t = t + 5000, t - 5000                     # printed to 2 decimals of a million: +/-0.005 Mt
        lo, hi, unit = BANDS[s]
        rows.append({"fy": p["fy"], "stream": s, "status": "computed", "slag_generated_t": r["generated_t"],
                     "crude_steel_t": int(t), "kg_per_t_crude_steel": round(k, 1),
                     "kg_per_t_range_for_rounding": f"{SIM.slag_per_tonne(r['generated_t'], lo_t):.1f}-{SIM.slag_per_tonne(r['generated_t'], hi_t):.1f}",
                     "band": f"{lo}-{hi} {unit}",
                     "within_band": (lo <= k <= hi) if s == "LD" else "not comparable (band is per tonne of pig iron; pig iron not printed)",
                     "denominator_note": ("crude steel used as a proxy for liquid steel (ASSUMED equivalence)" if s == "LD"
                                          else "per tonne of crude steel, not pig iron"),
                     "production_source": f"{p['source_file']} PDF p{p['pdf_page']} / printed p{p['printed_page']}",
                     "evidence": f"slag: {r['evidence']}; production: "
                                 + ("text-extraction only" if p["human_checked"] == "NO" else p["human_checked"])})
cols = ["fy", "stream", "status", "slag_generated_t", "crude_steel_t", "kg_per_t_crude_steel", "kg_per_t_range_for_rounding",
        "band", "within_band", "denominator_note", "production_source", "evidence"]
(ROOT / "results").mkdir(exist_ok=True)
with open(ROOT / "results" / "slag_plausibility.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols, restval="")
    w.writeheader()
    w.writerows(rows)
L = ["# Slag per tonne: plausibility check (not accuracy)", "",
     "**Plausibility check only. It does not validate the model; it asks whether the printed figures are in a plausible range.**", "",
     f"Reference bands: {REF}.", "",
     "Slag generated is the printed Form V figure; crude steel production is printed only for FY2020-21 and FY2021-22 "
     "(both calibration years). All other years: MISSING. Values are DERIVED (slag / production).", "",
     "| FY | Stream | Slag generated (t) | Crude steel (t) | kg per t crude steel | Range for ±0.005 Mt rounding | Band | Within band? | Note |",
     "|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    if r["status"] != "computed":
        L.append(f"| {r['fy']} | {r['stream']} | - | - | - | - | - | - | {r['status']} |")
    else:
        wb = r["within_band"] if isinstance(r["within_band"], str) else ("yes" if r["within_band"] else "no")
        L.append(f"| {r['fy']} | {r['stream']} | {r['slag_generated_t']:,} | {r['crude_steel_t']:,} | {r['kg_per_t_crude_steel']} | "
                 f"{r['kg_per_t_range_for_rounding']} | {r['band']} | {wb} | {r['denominator_note']}; {r['evidence']} |")
(ROOT / "results" / "slag_plausibility.md").write_text("\n".join(L) + "\n", encoding="utf-8")
for r in rows:
    print(r)
