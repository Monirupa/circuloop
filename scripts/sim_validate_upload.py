"""Held-out validation report of the simulation-based digital model prototype for any upload (Phase 7 step 3d).

Usage (from the project folder):
  venv\\Scripts\\python.exe -I scripts\\sim_validate_upload.py data\\samples\\synthetic_factory.csv
  venv\\Scripts\\python.exe -I scripts\\sim_validate_upload.py --upload <16-hex upload id>
Writes results/sim_validation_<name>.md and .csv (<name> = CSV file stem, or upload_<id>).
Rules: RESEARCH_NOTES Phase 7 step 3a. Not a digital twin: no live plant link.
"""
import argparse
import csv
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from graph.builder import build_network, load_canonical_csv  # noqa: E402
from sim.engine import DISTS, N_DRAWS, SEED, build_model  # noqa: E402
from sim.validate import reading_lines, summarise, validate_model  # noqa: E402

COLS = ["version_set", "stream", "period", "variant", "sources", "measure", "kind", "generated_t", "production_t", "printed_t",
        "reported", "normal_median_t", "normal_lo_t", "normal_hi_t", "normal_pct_error", "normal_inside",
        "lognormal_median_t", "lognormal_lo_t", "lognormal_hi_t", "lognormal_pct_error", "lognormal_inside",
        "b1_t", "b1_pct_error", "b2_t", "b2_pct_error", "b3_t", "b3_pct_error"]


def f(x, d=0):
    if x is None:
        return "n/a"
    if isinstance(x, bool):
        return "yes" if x else "no"
    return f"{x:,.{d}f}"


def report(facts, name, origin):
    synthetic = any("SYNTHETIC" in str(x["source_doc"]).upper() for x in facts)
    G = build_network(facts)
    M = build_model(G)
    res = validate_model(M)
    summ = summarise(res)
    sp = M["split"]
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    tag = "SYNTHETIC — " if synthetic else ""
    L = [f"# {tag}Held-out validation: {name}", "",
         "**Simulation-based digital model prototype (not a digital twin: no live plant link). Results reported as they came out.**", ""]
    if synthetic:
        L += ["**SYNTHETIC: every number below comes from invented data. No conclusion about model skill may be drawn from it.**", ""]
    L += [f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} by `scripts/sim_validate_upload.py` at commit `{commit}` from {origin}.", "",
          f"- **Split rule (fixed in step 3a):** {sp['rule']}. n = {sp['n']}: calibration {', '.join(sp['calibration'])}; "
          f"validation {', '.join(sp['validation']) or 'none'}. Status: **{sp['status']}**.",
          "- Validation periods were not used to fit or choose anything (assertion in `app/sim/engine.py`).",
          f"- Monte Carlo: {N_DRAWS:,} draws, seed {SEED}; shares normal truncated at 0 (primary) and lognormal (secondary), "
          "both reported, neither chosen. Point = median; interval = 5th-95th percentile (90 %).",
          "- Baselines: (1) last calibration tonnes carried forward; (2) last calibration shares x printed generated; "
          "(3) previous period's printed share x printed generated. Baseline (3) was suggested by the post-hoc Tata results "
          "(Phase 5 step 5.12), so on the Tata data it is not an independent baseline.",
          "- Version sets: " + "; ".join(f"`{v['label']}`" for v in M["version_sets"]) + ". Every set is reported; none is chosen.",
          "- % error = (simulated - printed) / printed. Printed zeros and routes with no fact (not reported) are excluded "
          "from MAPE and coverage and counted. All simulated values are DERIVED from the inputs and an ASSUMED model form.", ""]
    L += ["## Coverage of the catalogue process families", "", "| Family | Status | Missing fields |", "|---|---|---|"]
    for c in M["coverage"]:
        L.append(f"| {c['family']} | {c['status']} | {', '.join(x['material'] for x in c['fields_missing']) or '-'} |")
    L += ["", "## Not modelled", ""] + [f"- {x.get('stream') or x['family']}: {x['reason']}" for x in M["not_modelled"]] + [""]
    if res["status"] != "validated":
        L += ["## Result", "", f"**Not validated:** fewer than 2 validation periods ({len(sp['validation'])}). "
              "Scenario runs are allowed and marked UNVALIDATED.", ""]
    else:
        L += ["## MAPE per stream and measure", "",
              "| Version set | Variant | Stream | Measure | Periods | MAPE normal | MAPE lognormal | Baseline 1 | Baseline 2 | Baseline 3 | Coverage normal | Coverage lognormal | Printed zeros excl. | Not reported excl. |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for s in summ:
            L.append(f"| {s['version_set']} | {s['variant']} | {s['stream']} | {s['measure']} | {s['periods']} | {f(s['normal_mape'], 1)} % | "
                     f"{f(s['lognormal_mape'], 1)} % | {f(s['b1_mape'], 1)} % | {f(s['b2_mape'], 1)} % | {f(s['b3_mape'], 1)} % | "
                     f"{s['normal_coverage']} | {s['lognormal_coverage']} | {s['printed_zero_excluded']} | {s['not_reported_excluded']} |")
        L += ["", "## Validation rows (tonnes)", "",
              "| Version set | Variant | Stream | Period | Measure | Printed | Normal median [90 %] | % err | inside | Lognormal median [90 %] | % err | inside | B1 % err | B2 % err | B3 % err |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in res["rows"]:
            L.append(f"| {r['version_set']} | {r['variant']} | {r['stream']} | {r['period']} | {r['measure']} | "
                     f"{f(r['printed_t']) if r['reported'] else 'not reported'} | {f(r['normal_median_t'])} [{f(r['normal_lo_t'])}, {f(r['normal_hi_t'])}] | "
                     f"{f(r['normal_pct_error'], 1)} | {f(r['normal_inside'])} | {f(r['lognormal_median_t'])} [{f(r['lognormal_lo_t'])}, {f(r['lognormal_hi_t'])}] | "
                     f"{f(r['lognormal_pct_error'], 1)} | {f(r['lognormal_inside'])} | {f(r.get('b1_pct_error'), 1)} | {f(r.get('b2_pct_error'), 1)} | {f(r.get('b3_pct_error'), 1)} |")
        L += ["", "Unaccounted rows (generated - routes) are listed but not in the MAPE: they can be 0 or change sign."]
    L += ["", "## Reading the results", ""] + reading_lines(summ, synthetic) + [
        "", "A model that is worse than a naive baseline has failed on that measure, whatever its interval coverage."]
    return "\n".join(L) + "\n", res, synthetic


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--upload")
    a = ap.parse_args()
    if a.upload:
        from ingest.store import _dir
        path = _dir(a.upload) / "canonical.csv"
        name, origin = f"upload_{a.upload}", f"upload `{a.upload}` (uploads/, git-ignored)"
    else:
        path = Path(a.csv)
        name, origin = path.stem, f"`{path.as_posix()}`"
    md, res, synthetic = report(load_canonical_csv(path), name, origin)
    (ROOT / "results" / f"sim_validation_{name}.md").write_text(md, encoding="utf-8")
    with open(ROOT / "results" / f"sim_validation_{name}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["label"] + COLS, extrasaction="ignore")
        w.writeheader()
        for r in res["rows"]:
            w.writerow({"label": "SYNTHETIC" if synthetic else "", **r})
    print(f"wrote results/sim_validation_{name}.md and .csv ({len(res['rows'])} rows, status {res['status']})")


if __name__ == "__main__":
    main()
