"""Validation of the production-driven slag model (rules: RESEARCH_NOTES Phase 5 step 5.9, written before this code).

Production (EC compliance reports) -> slag generated (k fitted on FY2019-20..FY2021-22) -> recycled / sold.
Validated on FY2022-23 and FY2023-24 (both FY2023-24 slag versions); FY2024-25 and FY2025-26 have no
production and are not validated. FY2019-20 hot metal is printed as 10.8 and 10.77 Mt: both run as variants.

Run from the project folder:   .\\venv\\Scripts\\python.exe -I scripts\\simulation_validation_production.py
Writes results/simulation_validation_production.md and .csv.
"""
import csv
import subprocess
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import consistency as C  # noqa: E402
import simulation as SIM  # noqa: E402

CALIBRATION = ["2019-20", "2020-21", "2021-22"]
VALIDATION = ["2022-23", "2023-24"]            # the only validation years with production
NOT_VALIDATED = ["2024-25", "2025-26"]
REPORT_ORDER = ["Apr-Sep 2021", "Apr-Sep 2022", "Oct 2022-Mar 2023", "Apr-Sep 2023", "Oct 2023-Mar 2024"]
ITEM = {"BF": "Hot metal production", "LD": "Crude steel production"}


def production_options():
    """{(stream, fy): [(value_t, label)]}: most recent full-year printing first; extra distinct values as variants."""
    rows = [r for r in csv.DictReader(open(ROOT / "data" / "eccr_production_extracted.csv", encoding="utf-8"))
            if r["status"] == "AVAILABLE"]
    out = {}
    for s, item in ITEM.items():
        by = defaultdict(list)
        for r in rows:
            if r["item"] == item:
                by[r["fy"]].append(r)
        for fy, rs in by.items():
            rs.sort(key=lambda r: REPORT_ORDER.index(r["report_period"]), reverse=True)
            vals, seen = [], set()
            for r in rs:
                v = float(r["quantity_mt"])
                if v not in seen:
                    seen.add(v)
                    vals.append((round(v * 1_000_000), f"{r['raw_text']} Mt ({r['report_period']} report, PDF p{r['pdf_page']})"))
            out[(s, fy)] = vals
    return out


def slag_rows():
    res = C.balance(C.load_graph(ROOT / "data" / "kg.json"))["results"]
    return [dict(stream=r["stream"], period=r["fy"], generated_t=r["generated_t"], recycled_t=r["recycled_t"], sold_t=r["sold_t"],
                 version=f"FY{r['statement_fy']} statement ({r['column']}-year column)", source=f"Form V FY{r['statement_fy']} ({r['evidence']})")
            for r in res if r["fy"] in CALIBRATION + VALIDATION]


if __name__ == "__main__":
    prod, slag = production_options(), slag_rows()
    # variants: every combination of distinct calibration-year values (here only BF FY2019-20 has two)
    variant_keys = [k for k in prod if k[1] in CALIBRATION and len(prod[k]) > 1]
    variants = [{}]
    for k in variant_keys:
        variants = [{**v, k: i} for v in variants for i in range(len(prod[k]))]
    all_rows, summaries, fits = [], [], []
    for vi, var in enumerate(variants):
        vname = "; ".join(f"{k[0]} FY{k[1]} production = {prod[k][i][1]}" for k, i in var.items()) or "single"
        pick = lambda s, fy: prod[(s, fy)][var.get((s, fy), 0)]
        cal = [dict(r, production_t=pick(r["stream"], r["period"])[0]) for r in slag if r["period"] in CALIBRATION]
        val = [dict(r, production_t=pick(r["stream"], r["period"])[0], variant=vname) for r in slag if r["period"] in VALIDATION]
        assert not ({r["period"] for r in val} & set(CALIBRATION))
        res = SIM.validate_full(cal, val)
        all_rows += res["rows"]
        fits.append((vname, res["intensity"], {(r["stream"], r["period"]): pick(r["stream"], r["period"])[1] for r in cal + val}))
        sets = {"FY2023-24 from the FY2023-24 statement": lambda r: not (r["period"] == "2023-24" and "FY2024-25" in r["version"]),
                "FY2023-24 from the FY2024-25 statement": lambda r: not (r["period"] == "2023-24" and "FY2023-24 statement" in r["version"])}
        for sname, keep in sets.items():
            for s in ("BF", "LD"):
                sel = [r for r in res["rows"] if r["stream"] == s and keep(r)]
                line = {"variant": vname, "set": sname, "stream": s}
                for key in ("normal", "lognormal", "naive", "naive_intensity"):
                    line[f"{key}_mape_generated"] = SIM.mape(sel, f"{key}_pct_error", s, measures=("generated",))["mape"]
                    line[f"{key}_mape_all3"] = SIM.mape(sel, f"{key}_pct_error", s, measures=("generated", "recycled", "sold"))["mape"]
                gen_rows = [r for r in sel if r["measure"] == "generated"]
                line["normal_coverage_generated"] = f"{sum(r['normal_inside'] for r in gen_rows)}/{len(gen_rows)}"
                summaries.append(line)

    f, commit = SIM._f, subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    L = ["# Simulation validation: production-driven slag model", "",
         "**Simulation-based digital model prototype. No live plant link. Results reported as they came out.**", "",
         f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} by `scripts/simulation_validation_production.py` at commit `{commit}`. "
         "Rules: RESEARCH_NOTES Phase 5 step 5.9 (written before the code).", "",
         "- BF slag generated = hot metal x k_BF; LD slag generated = crude steel x k_LD; k fitted on FY2019-20, FY2020-21, FY2021-22 only; "
         "routing shares as in `results/simulation_validation.md`.",
         "- Production: EC compliance reports (`data/eccr_production_extracted.csv`), text extraction only. Slag: Form V (`data/kg.json`).",
         f"- Validated: FY{', FY'.join(VALIDATION)}. **Not validated (no production printed): FY{', FY'.join(NOT_VALIDATED)}.**",
         f"- {SIM.N_DRAWS:,} draws, seed {SIM.SEED}, 90 % interval; normal primary, lognormal secondary. "
         "Baselines: naive = FY2021-22 tonnes; naive intensity = FY2021-22 k x production with FY2021-22 shares.", ""]
    for vname, kp, used in fits:
        L += [f"## Variant: {vname}", "", "| Stream | k per calibration year (t slag / t product) | mean | s.d. |", "|---|---|---|---|"]
        for s, p in kp.items():
            L.append(f"| {s} | " + ", ".join(f"{per}: {v:.4f}" for per, v in zip(p["periods"], p["values"])) + f" | {p['mean']:.4f} | {p['sd']:.4f} |")
        L += ["", "Production used: " + "; ".join(f"{s} FY{fy}: {lab}" for (s, fy), lab in sorted(used.items())), ""]
    L += ["## Validation rows (tonnes)", "",
          "| Variant | Stream | Period | Version | Measure | Printed | Normal median [90 % interval] | % err | inside | Lognormal median | % err | Naive | % err | Naive intensity | % err |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    short = {v[0]: f"V{i + 1}" for i, v in enumerate(fits)}
    for r in all_rows:
        L.append(f"| {short[r['variant']]} | {r['stream']} | {r['period']} | {r['version']} | {r['measure']} | {f(r['printed_t'])} | "
                 f"{f(r['normal_median_t'])} [{f(r['normal_lo_t'])}, {f(r['normal_hi_t'])}] | {f(r['normal_pct_error'], 1)} | {f(r['normal_inside'])} | "
                 f"{f(r['lognormal_median_t'])} | {f(r['lognormal_pct_error'], 1)} | {f(r['naive_t'])} | {f(r['naive_pct_error'], 1)} | "
                 f"{f(r['naive_intensity_t'])} | {f(r['naive_intensity_pct_error'], 1)} |")
    L += ["", "Variants: " + "; ".join(f"{v} = {k}" for k, v in short.items()), "",
          "## MAPE (generated alone; and generated + recycled + sold, printed zeros excluded)", "",
          "| Variant | Row set | Stream | Normal: generated | Normal: all 3 | Lognormal: generated | Naive: generated | Naive: all 3 | Naive intensity: generated | Naive intensity: all 3 | Generated inside 90 % (normal) |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in summaries:
        L.append(f"| {short[s['variant']]} | {s['set']} | {s['stream']} | {f(s['normal_mape_generated'], 1)} % | {f(s['normal_mape_all3'], 1)} % | "
                 f"{f(s['lognormal_mape_generated'], 1)} % | {f(s['naive_mape_generated'], 1)} % | {f(s['naive_mape_all3'], 1)} % | "
                 f"{f(s['naive_intensity_mape_generated'], 1)} % | {f(s['naive_intensity_mape_all3'], 1)} % | {s['normal_coverage_generated']} |")
    (ROOT / "results" / "simulation_validation_production.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    cols = ["variant", "stream", "period", "version", "source", "measure", "production_t", "printed_t", "normal_median_t", "normal_lo_t",
            "normal_hi_t", "normal_pct_error", "normal_inside", "lognormal_median_t", "lognormal_lo_t", "lognormal_hi_t", "lognormal_pct_error",
            "lognormal_inside", "naive_t", "naive_pct_error", "naive_intensity_t", "naive_intensity_pct_error"]
    with open(ROOT / "results" / "simulation_validation_production.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(all_rows)
    for vname, kp, used in fits:
        print(vname, {s: [round(x, 4) for x in p["values"]] for s, p in kp.items()})
    for s in summaries:
        print({k: (round(v, 1) if isinstance(v, float) else v) for k, v in s.items() if k != "variant"}, "|", short[s["variant"]])
