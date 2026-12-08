"""Validation report for the simulation-based digital model prototype (Form V data).

Calibration years FY2019-20, FY2020-21, FY2021-22; validation years FY2022-23 to FY2025-26 (never used to
fit or choose anything). FY2023-24 is reported in both printed versions. Writes
results/simulation_validation.md and results/simulation_validation.csv.

Run from the project folder:   .\\venv\\Scripts\\python.exe -I scripts\\simulation_validation.py
"""
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import consistency as C  # noqa: E402
import simulation as SIM  # noqa: E402

CALIBRATION = ["2019-20", "2020-21", "2021-22"]
VALIDATION = ["2022-23", "2023-24", "2024-25", "2025-26"]


def rows_from_graph():
    res = C.balance(C.load_graph(ROOT / "data" / "kg.json"))["results"]
    cal, val = [], []
    for r in res:
        base = dict(stream=r["stream"], period=r["fy"], generated_t=r["generated_t"], recycled_t=r["recycled_t"],
                    sold_t=r["sold_t"], version=f"FY{r['statement_fy']} statement ({r['column']}-year column)",
                    source=f"Form V FY{r['statement_fy']} ({r['evidence']})")
        if r["fy"] in CALIBRATION:
            cal.append(base)
        elif r["fy"] in VALIDATION:
            val.append(base)
    assert {r["period"] for r in cal} <= set(CALIBRATION) and not ({r["period"] for r in val} & set(CALIBRATION))
    return cal, val


if __name__ == "__main__":
    cal, val = rows_from_graph()
    result = SIM.validate(cal, val)
    fy24_own = lambda r: not (r["period"] == "2023-24" and "FY2024-25" in r["version"])
    fy24_fy25 = lambda r: not (r["period"] == "2023-24" and "FY2023-24 statement" in r["version"])
    summ = SIM.summary(result, {"FY2023-24 from the FY2023-24 statement": fy24_own,
                                "FY2023-24 from the FY2024-25 statement": fy24_fy25})
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    ctx = [f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} by `scripts/simulation_validation.py` at commit `{commit}`.",
           "",
           "- **Model:** simulation-based digital model prototype (no live plant link). Recycled and sold shares are "
           "simulated from the printed tonnes generated; generated itself is an input, not a prediction.",
           f"- **Calibration years:** {', '.join('FY' + y for y in CALIBRATION)}. **Validation years:** "
           f"{', '.join('FY' + y for y in VALIDATION)} (not used to fit or choose anything).",
           "- **Data:** Tata Steel Jamshedpur Main Works Form V statements, via `data/kg.json` (each year's own statement; "
           "FY2019-20 from the FY2020-21 statement's previous-year column). FY2023-24 appears in both printed versions; "
           "neither is chosen.",
           f"- **Monte Carlo:** {SIM.N_DRAWS:,} draws, seed {SIM.SEED}, normal (primary) and lognormal (secondary) share "
           "distributions, R and Q independent. Baselines: naive = FY2021-22 printed tonnes carried forward; "
           "naive (shares) = FY2021-22 shares x printed generated.",
           "- **Evidence:** the 'source' column of the CSV says whether each year's figures were visually checked or are "
           "text-extraction only.",
           "- All simulated values are DERIVED from the inputs and an ASSUMED model form."]
    md = SIM.render_markdown(result, summ, "Simulation validation: slag routing (Form V)",
                             "Simulation-based digital model prototype. No live plant link. Results reported as they came out.", ctx)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "simulation_validation.md").write_text(md, encoding="utf-8")
    SIM.write_csv(result, ROOT / "results" / "simulation_validation.csv")
    for s in summ:
        print(s)
    print("wrote results/simulation_validation.md and results/simulation_validation.csv")
