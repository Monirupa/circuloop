"""Checks of the scenario interaction logic (Phase 7 step 3g). SYNTHETIC data only.

1. Conservation: for 200 random scenarios on the SYNTHETIC sample, after each lever is added (levers[:1], levers[:2],
   ...), every stream, forecast period and draw satisfies generated = sum(route flows) + stock change within 1e-9
   relative, and so does the total over all streams (total in = total out + total stock change), for both distributions.
   Also recorded: any negative route flow.
2. Null coefficients never produce numbers: in every run, every coupling that fired without a sourced or user
   coefficient has handling "direction only", value None and no "effect" numbers; every quantified coupling has a user
   (or sourced) coefficient.
3. Levers for families with no data are rejected: on the Tata sample (only slag) and on the SYNTHETIC sample with one
   family's facts removed.
The random scenarios are drawn with numpy default_rng(20261208), the project seed (a choice for reproducibility only).

Run:  venv\\Scripts\\python.exe -I scripts\\evaluate_sim_scenarios.py   -> results/sim_scenario_checks.md (+ .json)
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from catalog import load_catalog  # noqa: E402
from graph.builder import build_network, load_canonical_csv  # noqa: E402
from sim.engine import DISTS, SEED, build_model  # noqa: E402
from sim.scenarios import (BASELINE, LEVERS, LeverDisabled, available_levers, check_scenario,  # noqa: E402
                           couplings_fired, forward)

SYN = ROOT / "data/samples/synthetic_factory.csv"
TATA = ROOT / "data/samples/tata_formv_as_upload.csv"
N_SCEN = 200
TOL = 1e-9
CAT = load_catalog()


def random_scenario(rng, model, i):
    avail = {x["lever"]: x for x in available_levers(model, CAT) if x["enabled"]}
    names = list(avail)
    k = int(rng.integers(1, len(names) + 1))
    levers = []
    for name in rng.choice(names, size=k, replace=False):
        lo, hi = LEVERS[name]["range"]
        lv = {"lever": str(name), "value": float(np.round(rng.uniform(lo, hi), 3))}
        if name == "route_shift_pp":
            st = sorted(avail[name]["streams"])
            s = st[int(rng.integers(len(st)))]
            a, b = rng.choice(avail[name]["streams"][s], size=2, replace=False)
            lv.update(stream=s, from_route=str(a), to_route=str(b))
        levers.append(lv)
    ids = [c.id for c in CAT.couplings]
    coefs = {str(c): float(np.round(rng.uniform(0, 2), 3)) for c in rng.choice(ids, size=int(rng.integers(0, 4)), replace=False)}
    return {"name": f"rand_{i:03d}", "levers": levers, "coefficients": coefs}


def conservation(run):
    worst_stream, worst_total, neg = 0.0, 0.0, 0
    for i in range(len(next(iter(run.values()))["steps"])):
        tot_in = tot_out = tot_ch = 0.0
        for st in run.values():
            s = st["steps"][i]
            out = sum(s["flows"].values())
            err = np.abs(s["generated"] - (out + s["stock_change"])) / np.maximum(np.abs(s["generated"]), 1.0)
            worst_stream = max(worst_stream, float(err.max()))
            neg += int(sum((f < 0).sum() for f in s["flows"].values()))
            tot_in, tot_out, tot_ch = tot_in + s["generated"], tot_out + out, tot_ch + s["stock_change"]
        err = np.abs(tot_in - (tot_out + tot_ch)) / np.maximum(np.abs(tot_in), 1.0)
        worst_total = max(worst_total, float(err.max()))
    return worst_stream, worst_total, neg


def main():
    t0 = time.time()
    model = build_model(build_network(load_canonical_csv(SYN), CAT), CAT)
    vlabel = model["version_sets"][0]["label"]
    rng = np.random.default_rng(SEED)
    scen = [check_scenario(random_scenario(rng, model, i), model, CAT) for i in range(N_SCEN)]
    cons_fail, neg_total, worst_s, worst_t, prefix_runs = [], 0, 0.0, 0.0, 0
    null_violations, quant_without_coef, fired_direction, fired_quant = [], [], 0, 0
    for sc in scen:
        for dist in DISTS:
            base = forward(model, vlabel, dist, BASELINE, CAT)
            for k in range(1, len(sc["levers"]) + 1):
                part = {**sc, "levers": sc["levers"][:k]}
                run = forward(model, vlabel, dist, part, CAT)
                prefix_runs += 1
                ws, wt, neg = conservation(run)
                worst_s, worst_t, neg_total = max(worst_s, ws), max(worst_t, wt), neg_total + neg
                if ws > TOL or wt > TOL:
                    cons_fail.append({"scenario": sc["name"], "levers": k, "dist": dist, "stream_err": ws, "total_err": wt})
                if k == len(sc["levers"]):
                    for c in couplings_fired(model, base, run, sc, CAT):
                        if c["status"] != "fired":
                            continue
                        sourced = next(x for x in CAT.couplings if x.id == c["coupling"]).source is not None
                        if c["handling"] == "direction only":
                            fired_direction += 1
                            if c.get("value") is not None or "effect" in c or "coefficient" in c or "not quantified" not in c["text"]:
                                null_violations.append({"scenario": sc["name"], "coupling": c["coupling"]})
                        else:
                            fired_quant += 1
                            if not (c["coupling"] in sc["coefficients"] or sourced):
                                quant_without_coef.append({"scenario": sc["name"], "coupling": c["coupling"]})
                            if c["coupling"] in sc["coefficients"] and (c["basis"], c["source"]) != ("ASSUMED", "user scenario"):
                                quant_without_coef.append({"scenario": sc["name"], "coupling": c["coupling"], "problem": "not recorded as ASSUMED / user scenario"})
    # 3. rejection of levers for families with no data
    rej = []
    tata = build_model(build_network(load_canonical_csv(TATA), CAT), CAT)
    for lv in ("water_recycle_rate_pct", "gas_use_share_pct", "scrap_return_share_pct"):
        try:
            check_scenario({"name": "x", "levers": [{"lever": lv, "value": 50}]}, tata, CAT)
            rej.append({"sample": "Tata", "lever": lv, "rejected": False})
        except LeverDisabled as e:
            rej.append({"sample": "Tata", "lever": lv, "rejected": True, "reason": str(e)})
    for fam, lv in (("process_water", "water_recycle_rate_pct"), ("byproduct_gases", "gas_use_share_pct"), ("internal_scrap", "scrap_return_share_pct")):
        G = build_network(load_canonical_csv(SYN), CAT)
        keep = [f for f in load_canonical_csv(SYN)
                if not (G.nodes[f"mat:{f['material']}"].get("family") == fam)]
        m2 = build_model(build_network(keep, CAT), CAT)
        try:
            check_scenario({"name": "x", "levers": [{"lever": lv, "value": 50}]}, m2, CAT)
            rej.append({"sample": f"SYNTHETIC without {fam}", "lever": lv, "rejected": False})
        except LeverDisabled as e:
            rej.append({"sample": f"SYNTHETIC without {fam}", "lever": lv, "rejected": True, "reason": str(e)})
    res = {"label": "SYNTHETIC: checks of the scenario logic on invented data (data/samples/synthetic_factory.csv); not plant data",
           "scenarios": N_SCEN, "distributions": list(DISTS), "prefix_runs": prefix_runs, "tolerance_relative": TOL,
           "conservation": {"failures": len(cons_fail), "worst_stream_rel_error": worst_s, "worst_total_rel_error": worst_t,
                            "negative_route_flows": neg_total, "failure_list": cons_fail[:20]},
           "null_coefficients": {"fired_direction_only": fired_direction, "violations": null_violations,
                                 "fired_quantified": fired_quant, "quantified_without_coefficient_or_bad_record": quant_without_coef},
           "lever_rejection": rej, "runtime_s": round(time.time() - t0, 1)}
    (ROOT / "results/sim_scenario_checks.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    ok = lambda b: "PASS" if b else "FAIL"
    L = ["# SYNTHETIC — Checks of the scenario interaction logic (Phase 7 step 3g)", "",
         "**SYNTHETIC: invented data (`data/samples/synthetic_factory.csv`). These checks test the code's logic, not the plant or the model's skill.**", "",
         f"Generated by `scripts/evaluate_sim_scenarios.py`; {N_SCEN} random scenarios (numpy default_rng({SEED})), both share "
         f"distributions, conservation checked after each added lever ({prefix_runs} runs of 100,000 draws x 5 forecast periods).", "",
         "| Check | Result | Detail |", "|---|---|---|",
         f"| Conservation per stream (generated = routes + stock change, rel. {TOL:g}) | {ok(not cons_fail and worst_s <= TOL)} | worst relative error {worst_s:.3g} |",
         f"| Conservation in total (total in = total out + stock change) | {ok(not cons_fail and worst_t <= TOL)} | worst relative error {worst_t:.3g} |",
         f"| Negative route flows (recorded, not a conservation failure) | {'none' if neg_total == 0 else neg_total} | |",
         f"| Null-coefficient couplings never produce a number | {ok(not null_violations)} | {fired_direction} direction-only firings, {len(null_violations)} with a number |",
         f"| Quantified only with a user (or sourced) coefficient, recorded ASSUMED / user scenario | {ok(not quant_without_coef)} | {fired_quant} quantified firings, {len(quant_without_coef)} problems |",
         f"| Levers for families with no data are rejected | {ok(all(r['rejected'] for r in rej))} | {sum(r['rejected'] for r in rej)}/{len(rej)} rejected |", "",
         "## Lever rejections", ""] + [f"- {r['sample']}: `{r['lever']}` -> {'rejected' if r['rejected'] else '**NOT rejected**'}"
                                       + (f" ({r['reason']})" if r.get("reason") else "") for r in rej]
    if cons_fail:
        L += ["", "## Conservation failures", ""] + [f"- {x}" for x in cons_fail[:20]]
    L += ["", f"Runtime {res['runtime_s']} s. Results are reported as they came out."]
    (ROOT / "results/sim_scenario_checks.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
