"""Simulation-based digital model prototype on the process flow network of ANY upload (Phase 7 part 3).

Not a digital twin: there is no live plant link. Rules fixed before this code: RESEARCH_NOTES Phase 7 step 3a.

  split       first max(3, ceil(0.4 n)) periods = calibration, the rest = validation (time order, natural sort);
              fewer than 2 validation periods -> "not validated" (scenario runs allowed, marked UNVALIDATED)
  streams     one stream per printed name, except names joined by a declared catalogue part_of (e.g. the BF slag
              split); the id is <family>:<key> when the key has one series in the upload, else <family>:<key>:<name>;
              generated = printed PRODUCES tonnes; routes = receiving process_ids (RECEIVES / EXPORTS)
  versions    a stream-period printed differently in two source documents has two versions; every version is run,
              none is chosen; results are grouped into version sets (one consistent time series each)
  fit         routing share per route from CALIBRATION periods only (assertion); normal truncated at 0 (primary) and
              lognormal (secondary) via app/simulation.py (_par, _draw), never chosen between
  production  where the catalogue names a production_driver and the upload has it: generated = production x k,
              k fitted on calibration only (as Phase 5 step 5.9)
  stocks      unrouted material accumulates: stock change = generated - routed

Reuses app/simulation.py by import (constants, _par, _draw, pct_error); that file is not edited.
"""
import math
import re
from collections import defaultdict
from itertools import product

import numpy as np

import simulation as SIM
from catalog import load_catalog
from graph.coverage import network_coverage

N_DRAWS, SEED, INTERVAL = SIM.N_DRAWS, SIM.SEED, SIM.INTERVAL
DISTS = ("normal", "lognormal")
HORIZON = 5
MIN_VALIDATION = 2


class ValidationLeak(AssertionError):
    """Raised when a validation-period value reaches a fitting function (rule 3a)."""


# ----------------------------------------------------------------------------- periods
def natural_key(p):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", str(p))]


def split_periods(periods):
    ps = sorted(set(periods), key=natural_key)
    n = len(ps)
    k = min(n, max(3, math.ceil(0.4 * n)))
    cal, val = ps[:k], ps[k:]
    return {"periods": ps, "n": n, "calibration": cal, "validation": val,
            "status": "validated" if len(val) >= MIN_VALIDATION else "not validated",
            "rule": "calibration = first max(3, ceil(0.4 n)) periods; validation = the rest; < 2 validation periods -> not validated"}


def forecast_labels(periods, horizon=HORIZON):
    last = periods[-1] if periods else "P"
    return [f"{last}+{i}" for i in range(1, horizon + 1)]


def assert_calibration_only(periods_used, split):
    leak = sorted(set(periods_used) - set(split["calibration"]), key=natural_key)
    if leak:
        raise ValidationLeak(f"validation or unknown periods reached the fit: {leak}")


# ----------------------------------------------------------------------------- streams from the network
def _series_roots(G, cat):
    """A material's series root: its declared part_of parent, else itself (user decision 2026-12-12: no grouping
    without a declared part_of). Returns {material: (root norm, root label)} and {(family, key): set of root norms}."""
    from graph.builder import norm
    part = {(p.id, norm(c)): par for p in cat.processes for c, par in p.part_of.items()}
    roots, per_key = {}, defaultdict(set)
    for _, a in G.nodes(data=True):
        if a.get("kind") == "stream" and a.get("family") and a.get("material_key"):
            m = a["label"]
            parent = part.get((a["family"], norm(m)))
            r = norm(parent) if parent else norm(m)
            roots[m] = (r, m if norm(m) == r else parent)
            per_key[(a["family"], a["material_key"])].add(r)
    return roots, per_key


def _stream_base(G, material, roots=None, per_key=None):
    a = G.nodes[f"mat:{material}"]
    if a.get("family") and a.get("material_key"):
        base = f"{a['family']}:{a['material_key']}"
        if roots is None or len(per_key[(a["family"], a["material_key"])]) <= 1:
            return base, a["family"], a["material_key"]     # one series for this key in the upload: id unchanged
        r = roots[material][0]
        label = next((m for m, (rr, _) in roots.items() if rr == r and G.nodes[f"mat:{m}"].get("material_key") == a["material_key"]
                      and G.nodes[f"mat:{m}"].get("family") == a["family"] and m == roots[m][1]), roots[material][1])
        return f"{base}:{label}", a["family"], a["material_key"]
    if a.get("family"):                  # family-only alias: its own series, never merged with another printed name
        return f"{a['family']}:{material}", a["family"], None
    return f"unmatched:{material}", None, None


def collect_streams(G, catalog=None):
    """Per stream: family, key, unit, materials, producers, routes, and the printed versions per period."""
    cat = catalog or load_catalog()
    drivers = {p.id: p.production_driver for p in cat.processes if p.production_driver}
    roots, per_key = _series_roots(G, cat)
    units = defaultdict(set)
    rows = []
    for u, v, e in G.edges(data=True):
        if e.get("printed") and e["relation"] in ("PRODUCES", "RECEIVES", "EXPORTS"):
            base, fam, key = _stream_base(G, e["material"], roots, per_key)
            units[base].add(e["unit"])
            rows.append((base, fam, key, e))
    sid = lambda base, unit: base if len(units[base]) == 1 else f"{base}|{unit}"
    S = {}
    gen = defaultdict(float)
    gen_facts = defaultdict(list)
    rte = defaultdict(float)
    rte_facts = defaultdict(list)
    for base, fam, key, e in rows:
        s = sid(base, e["unit"])
        info = S.setdefault(s, {"id": s, "family": fam, "key": key, "unit": e["unit"], "materials": set(),
                                "producers": set(), "routes": set()})
        info["materials"].add(e["material"])
        k = (s, e["period"], e["source_doc"])
        if e["relation"] == "PRODUCES":
            info["producers"].add(e["process_id"])
            gen[k] += e["quantity"]
            gen_facts[k].append(e["fact_id"])
        else:
            info["routes"].add(e["process_id"])
            rte[k + (e["process_id"],)] += e["quantity"]
            rte_facts[k + (e["process_id"],)].append(e["fact_id"])
    for s, info in S.items():
        per_src = defaultdict(dict)
        incomplete = []
        for (s2, p, src), q in gen.items():
            if s2 == s:
                per_src[p][src] = {"generated": q, "routes": {}, "facts": list(gen_facts[(s2, p, src)])}
        for (s2, p, src, r), q in rte.items():
            if s2 != s:
                continue
            if src not in per_src.get(p, {}):
                incomplete.append({"period": p, "source_doc": src, "reason": "destinations reported but no generation in this source"})
                continue
            per_src[p][src]["routes"][r] = q
            per_src[p][src]["facts"] += rte_facts[(s2, p, src, r)]
        versions = {}
        for p, srcs in per_src.items():
            groups = []
            for src in sorted(srcs):
                d = srcs[src]
                sig = (d["generated"], tuple(sorted(d["routes"].items())))
                for g in groups:
                    if g["sig"] == sig:
                        g["sources"].append(src)
                        g["facts"] += d["facts"]
                        break
                else:
                    groups.append({"sig": sig, "sources": [src], "generated": d["generated"], "routes": dict(d["routes"]),
                                   "facts": list(d["facts"])})
            versions[p] = [{k: g[k] for k in ("sources", "generated", "routes", "facts")} for g in groups]
        info.update(materials=sorted(info["materials"]), producers=sorted(info["producers"]), routes=sorted(info["routes"]),
                    versions=versions, incomplete=incomplete, driver=drivers.get(info["family"]))
    # production driver series: printed production of the family's driver key, per period and source
    for s, info in S.items():
        info["production"] = {}
        if not info["driver"]:
            continue
        dsid = f"{info['family']}:{info['driver']}"
        if dsid in S:
            info["production"] = {p: {src: v["generated"] for v in vs for src in v["sources"]}
                                  for p, vs in S[dsid]["versions"].items()}
            info["production_stream"] = dsid
    return S


def version_sets(S):
    """One version set per combination of choices in periods printed differently by two or more documents."""
    multi = defaultdict(set)
    for info in S.values():
        for p, vs in info["versions"].items():
            if len(vs) > 1:
                for v in vs:
                    multi[p].add(v["sources"][0])
    periods = sorted(multi, key=natural_key)
    sets = []
    for combo in product(*[sorted(multi[p]) for p in periods]):
        choice = dict(zip(periods, combo))
        label = "; ".join(f"{p} from {src}" for p, src in choice.items()) or "single version"
        sets.append({"label": label, "choice": choice})
    return sets


def pick(info, period, vset):
    """The version of a stream-period inside a version set (None if the stream has no data in that period)."""
    vs = info["versions"].get(period, [])
    if len(vs) <= 1:
        return vs[0] if vs else None
    src = vset["choice"].get(period)
    return next((v for v in vs if src in v["sources"]), None)


def production_for(info, period, version):
    prod = info["production"].get(period)
    if not prod or version is None:
        return None
    for src in version["sources"]:
        if src in prod:
            return prod[src]
    vals = set(prod.values())
    return vals.pop() if len(vals) == 1 else None


# ----------------------------------------------------------------------------- fitting (calibration only)
def fit_stream(info, vset, split, periods=None):
    """Routing shares per route, and the production intensity where available, from calibration periods only."""
    periods = list(periods if periods is not None else split["calibration"])
    assert_calibration_only(periods, split)
    obs = [(p, pick(info, p, vset)) for p in periods]
    obs = [(p, v) for p, v in obs if v is not None and v["generated"] > 0]
    assert_calibration_only([p for p, _ in obs], split)
    routes = sorted({r for _, v in obs for r in v["routes"]})
    par = {"periods": [p for p, _ in obs], "routes": {}, "intensity": None}
    for r in routes:
        pts = [(p, v["routes"][r] / v["generated"]) for p, v in obs if r in v["routes"]]
        x = SIM._par([s for _, s in pts])
        x.update(periods=[p for p, _ in pts], shares=[s for _, s in pts])
        par["routes"][r] = x
    if obs:
        p_last, v_last = obs[-1]
        par["last"] = {"period": p_last, "generated": v_last["generated"], "routes": dict(v_last["routes"]),
                       "shares": {r: v_last["routes"].get(r, 0.0) / v_last["generated"] for r in routes}}
    ks = [(p, v["generated"] / production_for(info, p, v)) for p, v in obs if production_for(info, p, v)]
    if info["driver"] and len(ks) == len(obs) and obs:
        par["intensity"] = SIM._par([k for _, k in ks])
        par["intensity"].update(periods=[p for p, _ in ks], last_k=ks[-1][1])
    return par


# ----------------------------------------------------------------------------- Monte Carlo
def draw_routes(generated, route_pars, dist, rng):
    """Shares drawn independently in alphabetical route order (Phase 5 order on the Tata sample)."""
    return {r: generated * SIM._draw(route_pars[r], dist, rng) for r in sorted(route_pars)}


def remainder(generated, routed):
    """generated minus each route in turn (the same operation order as app/simulation.py)."""
    out = generated
    for r in sorted(routed):
        out = out - routed[r]
    return out


def q(x):
    x = np.asarray(x, dtype=float)
    return {"median": float(np.median(x)), "lo": float(np.percentile(x, INTERVAL[0])), "hi": float(np.percentile(x, INTERVAL[1]))}


def simulate_routing(generated, par, dist, seed=SEED):
    rng = np.random.default_rng(seed)
    d = draw_routes(generated, par["routes"], dist, rng)
    out = {r: q(a) for r, a in d.items()}
    out["unaccounted"] = q(remainder(generated, d)) if d else q(np.full(N_DRAWS, generated))
    return out


def simulate_production(production, par, dist, seed=SEED):
    rng = np.random.default_rng(seed)
    g = production * SIM._draw(par["intensity"], dist, rng)
    d = draw_routes(g, par["routes"], dist, rng)
    out = {"generated": q(g), **{r: q(a) for r, a in d.items()}}
    out["unaccounted"] = q(remainder(g, d))
    return out


# ----------------------------------------------------------------------------- model
def build_model(G, catalog=None):
    """Everything the validation, scenarios and viewer state need; computed at runtime from the upload only."""
    cat = catalog or load_catalog()
    S = collect_streams(G, cat)
    periods = sorted({p for info in S.values() for p in info["versions"]}, key=natural_key)
    split = split_periods(periods)
    vsets = version_sets(S)
    cov = network_coverage(G, cat, mark_nodes=False)
    modelled, not_modelled = {}, []
    for c in cov:
        if c["status"] == "none":
            not_modelled.append({"family": c["family"], "reason": "not modelled: data needed",
                                 "missing_fields": c["fields_missing"]})
    for s, info in sorted(S.items()):
        cal_obs = [p for p in split["calibration"] if info["versions"].get(p)]
        if not info["routes"]:
            not_modelled.append({"stream": s, "family": info["family"], "reason": "no destinations reported: routing not modelled "
                                 "(generation only)", "missing_fields": []})
            continue
        if not cal_obs:
            not_modelled.append({"stream": s, "family": info["family"], "reason": "no data in the calibration periods",
                                 "missing_fields": []})
            continue
        fits = {v["label"]: fit_stream(info, v, split) for v in vsets}
        if not any(f["routes"] for f in fits.values()):
            not_modelled.append({"stream": s, "family": info["family"], "reason": "no destination in the calibration periods",
                                 "missing_fields": []})
            continue
        modelled[s] = {**info, "fits": fits}
    partial = [{"family": c["family"], "missing_fields": c["fields_missing"],
                "effect": "modelled with generation as input; production-driven variant not possible" if c["fields_missing"] else ""}
               for c in cov if c["status"] == "partial"]
    return {"split": split, "version_sets": vsets, "streams": modelled, "all_streams": S, "not_modelled": not_modelled,
            "partial_families": partial, "coverage": cov, "forecast_periods": forecast_labels(split["periods"]),
            "label_validated": split["status"] == "validated"}


# ----------------------------------------------------------------------------- stocks (observed periods)
def opening_stock(G, info, split):
    """Opening stock of a stream: a stock fact of a producing process in the last calibration period, else 0 ASSUMED.
    The canonical schema does not say whether a stock fact is a level or a change (interpretation UNVERIFIED)."""
    last = split["calibration"][-1] if split["calibration"] else None
    hits = [e for _, _, e in G.edges(data=True) if e.get("printed") and e["relation"] == "STOCK_CHANGE"
            and e["process_id"] in info["producers"] and e["period"] == last and e["unit"] == info["unit"]]
    if hits:
        return {"value": sum(e["quantity"] for e in hits), "basis": min((e["basis"] for e in hits), key=lambda b: {"OBSERVED": 0, "DERIVED": 1, "ASSUMED": 2}.get(b, 3)),
                "facts": [e["fact_id"] for e in hits], "note": "from an uploaded stock fact (level/change interpretation UNVERIFIED)"}
    return {"value": 0.0, "basis": "ASSUMED", "facts": [], "note": "no stock fact in the upload: opening stock 0, ASSUMED"}


def stock_series(info, vset, periods, opening):
    """Printed periods: stock change = generated - reported routes; level = opening + cumulative change."""
    level, out = opening, []
    for p in periods:
        v = pick(info, p, vset)
        if v is None:
            out.append({"period": p, "change": None, "level": level, "note": "no data"})
            continue
        ch = remainder(v["generated"], v["routes"])
        level = level + ch
        out.append({"period": p, "change": ch, "level": level,
                    "note": "level below 0: drawdown of an unknown opening stock" if level < 0 else ""})
    return out
