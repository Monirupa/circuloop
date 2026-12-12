"""Held-out validation of the simulation-based digital model prototype on any upload (Phase 7 step 3d).

Rules: RESEARCH_NOTES Phase 7 step 3a. Calibration periods fit; validation periods are only compared against.
For every version set, stream, validation period and measure:
  routing variant      generated = printed input; measures = each route + unaccounted (generated - routes)
  production variant   (only where the catalogue names a production driver and the upload has it in every period)
                       generated = production x intensity; measures = generated, each route, unaccounted
Baselines (routing variant): (1) last calibration tonnes carried forward, (2) last calibration shares x printed
generated, (3) previous period's printed share x printed generated (suggested by the post-hoc Tata results, so not
independent on the Tata data). Production variant: baseline (1) only.
Metrics: % error, inside the 90 % interval, MAPE per stream and measure; printed zeros and not-reported routes excluded
and counted.
"""
import numpy as np

from .engine import DISTS, natural_key, pick, production_for, simulate_production, simulate_routing, SIM

ROUTE_MEASURE = "route"


def _pe(sim, printed):
    return None if printed is None else SIM.pct_error(sim, printed)


def validate_model(model):
    split = model["split"]
    rows = []
    if split["status"] != "validated":
        return {"status": split["status"], "rows": [], "split": split}
    for vset in model["version_sets"]:
        for s, m in sorted(model["streams"].items()):
            par = m["fits"][vset["label"]]
            if not par["routes"]:
                continue
            routes = sorted(par["routes"])
            prev = pick(m, split["calibration"][-1], vset)
            for p in split["validation"]:
                v = pick(m, p, vset)
                if v is None:
                    continue
                g = v["generated"]
                printed = {r: v["routes"].get(r) for r in routes}            # None = not reported
                printed["unaccounted"] = g - sum(x for x in printed.values() if x is not None)
                b1 = {r: par["last"]["routes"].get(r, 0.0) for r in routes}
                b1["unaccounted"] = par["last"]["generated"] - sum(b1.values())
                b2 = {r: g * par["last"]["shares"][r] for r in routes}
                b2["unaccounted"] = g - sum(b2.values())
                if prev is not None and prev["generated"] > 0:
                    b3 = {r: g * prev["routes"].get(r, 0.0) / prev["generated"] for r in routes}
                    b3["unaccounted"] = g - sum(b3.values())
                else:
                    b3 = {r: None for r in routes + ["unaccounted"]}
                sims = {d: simulate_routing(g, par, d) for d in DISTS}
                for meas in routes + ["unaccounted"]:
                    pr = printed[meas]
                    row = {"version_set": vset["label"], "stream": s, "period": p, "variant": "routing",
                           "sources": "; ".join(v["sources"]), "measure": meas, "kind": ROUTE_MEASURE if meas in routes else "unaccounted",
                           "generated_t": g, "printed_t": pr, "reported": pr is not None,
                           "b1_t": b1[meas], "b1_pct_error": _pe(b1[meas], pr) if pr else None,
                           "b2_t": b2[meas], "b2_pct_error": _pe(b2[meas], pr) if pr else None,
                           "b3_t": b3[meas], "b3_pct_error": _pe(b3[meas], pr) if (pr and b3[meas] is not None) else None}
                    for d in DISTS:
                        x = sims[d][meas]
                        row.update({f"{d}_median_t": x["median"], f"{d}_lo_t": x["lo"], f"{d}_hi_t": x["hi"],
                                    f"{d}_pct_error": _pe(x["median"], pr) if pr else None,
                                    f"{d}_inside": (x["lo"] <= pr <= x["hi"]) if pr is not None else None})
                    rows.append(row)
                if par["intensity"]:
                    prod = production_for(m, p, v)
                    if prod:
                        ps = {d: simulate_production(prod, par, d) for d in DISTS}
                        n1 = {"generated": par["last"]["generated"], **{r: par["last"]["routes"].get(r, 0.0) for r in routes}}
                        n1["unaccounted"] = n1["generated"] - sum(n1[r] for r in routes)
                        pp = {"generated": g, **printed}
                        for meas in ["generated"] + routes + ["unaccounted"]:
                            pr = pp[meas]
                            row = {"version_set": vset["label"], "stream": s, "period": p, "variant": "production",
                                   "sources": "; ".join(v["sources"]), "measure": meas,
                                   "kind": "generated" if meas == "generated" else (ROUTE_MEASURE if meas in routes else "unaccounted"),
                                   "generated_t": g, "production_t": prod, "printed_t": pr, "reported": pr is not None,
                                   "b1_t": n1[meas], "b1_pct_error": _pe(n1[meas], pr) if pr else None}
                            for d in DISTS:
                                x = ps[d][meas]
                                row.update({f"{d}_median_t": x["median"], f"{d}_lo_t": x["lo"], f"{d}_hi_t": x["hi"],
                                            f"{d}_pct_error": _pe(x["median"], pr) if pr else None,
                                            f"{d}_inside": (x["lo"] <= pr <= x["hi"]) if pr is not None else None})
                            rows.append(row)
                prev = v
    return {"status": "validated", "rows": rows, "split": split}


def _mape(sel, key):
    errs = [abs(r[key]) for r in sel if r.get(key) is not None]
    return (sum(errs) / len(errs)) if errs else None


def summarise(result):
    """MAPE per version set, variant, stream and measure (and over all routes), coverage, exclusions."""
    out = []
    rows = result["rows"]
    keys = sorted({(r["version_set"], r["variant"], r["stream"]) for r in rows})
    for vs, var, s in keys:
        sel = [r for r in rows if (r["version_set"], r["variant"], r["stream"]) == (vs, var, s)]
        groups = [("all routes", [r for r in sel if r["kind"] == ROUTE_MEASURE])] + \
                 [(m, [r for r in sel if r["measure"] == m]) for m in sorted({r["measure"] for r in sel if r["kind"] != "unaccounted"},
                                                                          key=lambda x: (x != "generated", x))]
        for name, g in groups:
            line = {"version_set": vs, "variant": var, "stream": s, "measure": name, "periods": len({r["period"] for r in g}),
                    "printed_zero_excluded": sum(1 for r in g if r["printed_t"] == 0),
                    "not_reported_excluded": sum(1 for r in g if r["printed_t"] is None)}
            for d in DISTS:
                line[f"{d}_mape"] = _mape(g, f"{d}_pct_error")
                rep = [r for r in g if r["printed_t"] is not None]
                line[f"{d}_coverage"] = f"{sum(bool(r[f'{d}_inside']) for r in rep)}/{len(rep)}"
            for b in ("b1", "b2", "b3"):
                line[f"{b}_mape"] = _mape(g, f"{b}_pct_error") if any(f"{b}_t" in r for r in g) else None
            out.append(line)
    return out


def reading_lines(summary, synthetic):
    """Plain statements of failures and successes, generated from the numbers only."""
    if synthetic:
        return ["These results are SYNTHETIC (invented data from scripts/make_sample_synthetic.py). They test the code path "
                "only; no conclusion about model skill may be drawn from them."]
    L = []
    for s in summary:
        nm, best = s["normal_mape"], [(b, s[f"{b}_mape"]) for b in ("b1", "b2", "b3") if s.get(f"{b}_mape") is not None]
        if nm is None:
            L.append(f"- {s['stream']} / {s['measure']} ({s['variant']}, {s['version_set']}): no MAPE (no reported non-zero rows).")
            continue
        beaten = [b for b, v in best if v < nm]
        verdict = (f"**worse than baseline(s) {', '.join(beaten)}**" if beaten else "not worse than any baseline")
        L.append(f"- {s['stream']} / {s['measure']} ({s['variant']}, {s['version_set']}): MAPE normal {nm:.1f} %, "
                 f"lognormal {s['lognormal_mape']:.1f} %; {verdict}; coverage {s['normal_coverage']} (normal), "
                 f"{s['lognormal_coverage']} (lognormal).")
    return L
