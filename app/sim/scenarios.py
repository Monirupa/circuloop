"""Scenarios on the simulation-based digital model prototype: levers, propagation and couplings (Phase 7 step 3c).

A scenario is JSON: {"name": str, "levers": [ {lever, value, ...}, ... ], "coefficients": {coupling_id: number}}.
The baseline scenario has no levers. Every scenario runs over the forecast horizon (5 periods after the last uploaded
period), for every version set and both share distributions, with the SAME random draws as the baseline (paired),
and is reported as differences against the baseline with 90 % intervals. Every scenario output is ASSUMED.
No rupee, tonne-saved or percent-saved headline figure is produced: there are no totals and no rankings.

Forecast (ASSUMED): generated = the stream's last printed generated tonnes, carried forward, x (1 + production change);
routing shares drawn from the CALIBRATION fit (the model that was validated); stock change = generated - routed.

Levers (input bounds chosen by Claude to keep inputs sane; they are not plant limits):
  production_change_pct   -50 .. +50   every modelled stream's generated tonnes x (1 + value/100)
  route_shift_pp            0 .. 100   move `value` percentage points of share from `from_route` to `to_route` of
                                       `stream`, per draw, never more than the from-route's share in that draw
  water_recycle_rate_pct    0 .. 100   process_water: share of each stream sent to its catalogue route(s)
  gas_use_share_pct         0 .. 100   byproduct_gases: share used (all routes, split kept); the rest is unrouted
                                       (flared or not reported: the upload cannot tell which)
  scrap_return_share_pct    0 .. 100   internal_scrap: share sent to its catalogue route(s)
A family lever is enabled only when the upload has a modelled stream of that family with a destination that equals one
of the family's catalogue routes; otherwise it is disabled with the reason.

Propagation: a lever changes shares or generation; flows and stocks follow by mass conservation (generated = routed +
stock change, per draw). Then every declared coupling whose flow changed "fires":
  coefficient null and no user coefficient -> direction only, text "effect: <direction> <affects>, not quantified",
                                              and no number
  sourced catalogue coefficient            -> quantified, with the catalogue's basis and source
  scenario coefficient                     -> quantified, basis ASSUMED, source "user scenario"
  quantified effect = (-1 if direction_of_effect == "decreases" else +1) x coefficient x change in the coupled flow
Coupling effects are reported only; they are not fed back into the mass balance.
"""
import json
import math
import re

import numpy as np

import simulation as SIM
from catalog import load_catalog

from .engine import DISTS, SEED, pick, q, remainder

LEVERS = {
    "production_change_pct": {"range": (-50.0, 50.0), "family": None,
                              "doc": "every modelled stream's generated tonnes x (1 + value/100)"},
    "route_shift_pp": {"range": (0.0, 100.0), "family": None,
                       "doc": "move value percentage points of share from from_route to to_route of stream"},
    "water_recycle_rate_pct": {"range": (0.0, 100.0), "family": "process_water",
                               "doc": "share of the water stream sent to its catalogue recycle route"},
    "gas_use_share_pct": {"range": (0.0, 100.0), "family": "byproduct_gases",
                          "doc": "share of each by-product gas used (rest unrouted: flared or not reported)"},
    "scrap_return_share_pct": {"range": (0.0, 100.0), "family": "internal_scrap",
                               "doc": "share of internal scrap sent to its catalogue return route"},
}
NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
BASELINE = {"name": "baseline", "levers": [], "coefficients": {}}


class ScenarioError(ValueError):
    """Malformed scenario (HTTP 400)."""


class LeverDisabled(ValueError):
    """Lever not available for this upload (HTTP 422)."""


# ----------------------------------------------------------------------------- availability
def _family_routes(cat, family):
    return {r.id for p in cat.processes if p.id == family for r in p.reuse_routes}


def lever_targets(model, lever, cat):
    """(streams, routes per stream) a family lever acts on, or a reason it is disabled."""
    fam = LEVERS[lever]["family"]
    streams = {s: m for s, m in model["streams"].items() if m["family"] == fam}
    if not streams:
        return None, f"no modelled data for family {fam} in this upload"
    if lever == "gas_use_share_pct":
        return {s: list(m["routes"]) for s, m in streams.items()}, None
    cat_routes = _family_routes(cat, fam)
    hit = {s: [r for r in m["routes"] if r in cat_routes] for s, m in streams.items()}
    hit = {s: r for s, r in hit.items() if r}
    if not hit:
        return None, f"family {fam} has data, but no destination equals its catalogue route(s) {sorted(cat_routes)}"
    return hit, None


def available_levers(model, cat=None):
    cat = cat or load_catalog()
    out = []
    for name, spec in LEVERS.items():
        item = {"lever": name, "range": list(spec["range"]), "doc": spec["doc"], "family": spec["family"]}
        if name == "production_change_pct":
            ok = bool(model["streams"])
            item.update(enabled=ok, reason=None if ok else "no modelled stream")
        elif name == "route_shift_pp":
            st = {s: m["routes"] for s, m in model["streams"].items() if len(m["routes"]) >= 2}
            item.update(enabled=bool(st), reason=None if st else "no modelled stream has two or more routes", streams=st)
        else:
            tgt, why = lever_targets(model, name, cat)
            item.update(enabled=tgt is not None, reason=why, targets=tgt)
        out.append(item)
    return out


# ----------------------------------------------------------------------------- validation of a scenario
def check_scenario(sc, model, cat=None):
    cat = cat or load_catalog()
    if not isinstance(sc, dict):
        raise ScenarioError("scenario must be a JSON object {name, levers, coefficients}")
    unknown = set(sc) - {"name", "levers", "coefficients"}
    if unknown:
        raise ScenarioError(f"unknown scenario keys {sorted(unknown)}")
    name = sc.get("name", "")
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise ScenarioError("name must be 1-40 characters: letters, digits, _ or -")
    levers, coefs = sc.get("levers", []), sc.get("coefficients", {})
    if not isinstance(levers, list) or not isinstance(coefs, dict):
        raise ScenarioError("levers must be a list and coefficients an object")
    avail = {x["lever"]: x for x in available_levers(model, cat)}
    for lv in levers:
        if not isinstance(lv, dict) or lv.get("lever") not in LEVERS:
            raise ScenarioError(f"unknown lever {lv!r}; known: {sorted(LEVERS)}")
        v = lv.get("value")
        lo, hi = LEVERS[lv["lever"]]["range"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
            raise ScenarioError(f"lever {lv['lever']}: value must be a number in [{lo}, {hi}]")
        if not avail[lv["lever"]]["enabled"]:
            raise LeverDisabled(f"lever {lv['lever']} is disabled for this upload: {avail[lv['lever']]['reason']}")
        if lv["lever"] == "route_shift_pp":
            m = model["streams"].get(lv.get("stream"))
            if m is None:
                raise ScenarioError(f"route_shift_pp: unknown or unmodelled stream {lv.get('stream')!r}")
            if lv.get("from_route") not in m["routes"] or lv.get("to_route") not in m["routes"] or lv["from_route"] == lv["to_route"]:
                raise ScenarioError(f"route_shift_pp: from_route and to_route must be two different routes of {lv['stream']}: {m['routes']}")
    ids = {c.id: c for c in cat.couplings}
    for cid, val in coefs.items():
        if cid not in ids:
            raise ScenarioError(f"unknown coupling {cid!r}")
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val) or val < 0:
            raise ScenarioError(f"coefficient for {cid} must be a finite number >= 0 (the sign comes from direction_of_effect)")
    return {"name": name, "levers": levers, "coefficients": coefs}


# ----------------------------------------------------------------------------- forward run
def _set_share(shares, routes, rate):
    """Set the total share of `routes` to rate, keeping their split per draw (equal split where they sum to 0)."""
    tot = sum(shares[r] for r in routes)
    for r in routes:
        safe = np.where(tot > 0, shares[r] / np.where(tot > 0, tot, 1.0), 1.0 / len(routes))
        shares[r] = rate * safe


def forward(model, vset_label, dist, scenario, cat):
    """Per modelled stream and forecast period: draws of generated, each route's flow, stock change and stock level."""
    targets = {lv: lever_targets(model, lv, cat)[0] for lv in ("water_recycle_rate_pct", "gas_use_share_pct", "scrap_return_share_pct")}
    vset = next(v for v in model["version_sets"] if v["label"] == vset_label)
    prod = 1.0 + sum(lv["value"] for lv in scenario["levers"] if lv["lever"] == "production_change_pct") / 100.0
    out = {}
    for s, m in sorted(model["streams"].items()):
        par = m["fits"][vset_label]
        if not par["routes"]:
            continue
        obs = [p for p in model["split"]["periods"] if pick(m, p, vset) is not None]
        last = pick(m, obs[-1], vset)
        gen = last["generated"] * prod
        rng = np.random.default_rng(SEED)              # same draws for baseline and scenario: paired differences
        level = np.zeros(SIM.N_DRAWS)
        steps = []
        for per in model["forecast_periods"]:
            shares = {r: SIM._draw(par["routes"][r], dist, rng) for r in sorted(par["routes"])}
            for lv in scenario["levers"]:
                name = lv["lever"]
                if name == "route_shift_pp" and lv["stream"] == s:
                    amt = np.minimum(lv["value"] / 100.0, shares[lv["from_route"]])
                    shares[lv["from_route"]] = shares[lv["from_route"]] - amt
                    shares[lv["to_route"]] = shares[lv["to_route"]] + amt
                elif name in targets and targets[name] and s in targets[name]:
                    _set_share(shares, targets[name][s], lv["value"] / 100.0)
            g = np.full(SIM.N_DRAWS, gen)
            flows = {r: g * shares[r] for r in sorted(shares)}
            change = remainder(g, flows)
            level = level + change
            steps.append({"period": per, "generated": g, "flows": flows, "stock_change": change, "stock_level": level.copy()})
        out[s] = {"stream": s, "unit": m["unit"], "carried_from": obs[-1], "generated_carried": last["generated"], "steps": steps}
    return out


def conservation_error(run):
    """Largest relative error of generated = sum(flows) + stock change over all streams, periods and draws."""
    worst = 0.0
    for st in run.values():
        for step in st["steps"]:
            lhs = step["generated"]
            rhs = sum(step["flows"].values()) + step["stock_change"]
            den = np.maximum(np.abs(lhs), 1.0)
            worst = max(worst, float(np.max(np.abs(lhs - rhs) / den)))
    return worst


# ----------------------------------------------------------------------------- couplings
def _coupled_flow(step, coupling, route_ids):
    """The flow a coupling depends on: its route's flow if to_process is a catalogue route (None if that route is not
    a destination in this upload); otherwise (a family or boundary) the stream's total routed flow."""
    if coupling.to_process in route_ids:
        return step["flows"].get(coupling.to_process)
    return sum(step["flows"].values())


def couplings_fired(model, base, scen, scenario, cat):
    route_ids = {r.id for p in cat.processes for r in p.reuse_routes}
    out = []
    for c in cat.couplings:
        s = f"{c.from_process}:{c.material}"
        rec = {"coupling": c.id, "from_process": c.from_process, "to_process": c.to_process, "material": c.material,
               "affects": c.affects, "declared_direction": c.direction_of_effect}
        if s not in base:
            out.append({**rec, "status": "inactive", "handling": None, "reason": "stream not modelled in this upload"})
            continue
        deltas = []
        for b, x in zip(base[s]["steps"], scen[s]["steps"]):
            fb, fx = _coupled_flow(b, c, route_ids), _coupled_flow(x, c, route_ids)
            if fb is None:
                break
            deltas.append((b["period"], fx - fb))
        if not deltas:
            out.append({**rec, "status": "inactive", "handling": None,
                        "reason": f"route {c.to_process} is not a destination in this upload"})
            continue
        if max(float(np.max(np.abs(d))) for _, d in deltas) <= 1e-9:
            out.append({**rec, "status": "not fired", "handling": None, "reason": "the coupled flow did not change"})
            continue
        med = float(np.median(np.concatenate([d for _, d in deltas])))
        flip = {"decreases": "increases", "increases": "decreases"}
        direction = c.direction_of_effect if med >= 0 else flip[c.direction_of_effect]
        if c.coefficient is not None and c.source:
            coef, basis, source = c.coefficient, c.basis, c.source
        elif c.id in scenario["coefficients"]:
            coef, basis, source = float(scenario["coefficients"][c.id]), "ASSUMED", "user scenario"
        else:
            out.append({**rec, "status": "fired", "handling": "direction only", "direction": direction,
                        "text": f"effect: {direction} {c.affects}, not quantified", "value": None, "basis": "ASSUMED",
                        "change_in_coupled_flow_t": [{"period": p, **q(d)} for p, d in deltas]})
            continue
        sign = -1.0 if c.direction_of_effect == "decreases" else 1.0
        out.append({**rec, "status": "fired", "handling": "quantified", "direction": direction, "coefficient": coef,
                    "basis": basis, "source": source,
                    "text": f"effect: {direction} {c.affects}, quantified with coefficient {coef:g} ({source}, {basis})",
                    "effect": [{"period": p, **q(sign * coef * d)} for p, d in deltas],
                    "effect_unit": "coefficient unit x t of coupled flow (as stated by the coefficient's provider)",
                    "change_in_coupled_flow_t": [{"period": p, **q(d)} for p, d in deltas]})
    return out


# ----------------------------------------------------------------------------- run
def run_scenario(model, scenario, cat=None):
    cat = cat or load_catalog()
    sc = check_scenario(scenario, model, cat)
    results = []
    for vset in model["version_sets"]:
        for dist in DISTS:
            base = forward(model, vset["label"], dist, BASELINE, cat)
            scen = forward(model, vset["label"], dist, sc, cat)
            diffs = []
            for s in sorted(base):
                for b, x in zip(base[s]["steps"], scen[s]["steps"]):
                    items = [("generated", b["generated"], x["generated"])] + \
                            [(f"flow to {r}", b["flows"][r], x["flows"][r]) for r in sorted(b["flows"])] + \
                            [("stock change", b["stock_change"], x["stock_change"]),
                             ("stock level change since last period", b["stock_level"], x["stock_level"])]
                    for what, bb, xx in items:
                        diffs.append({"stream": s, "period": b["period"], "quantity": what, "unit": base[s]["unit"],
                                      "baseline": q(bb), "scenario": q(xx), "difference": q(xx - bb)})
            results.append({"version_set": vset["label"], "distribution": dist,
                            "conservation_max_rel_error": max(conservation_error(base), conservation_error(scen)),
                            "differences": diffs, "couplings": couplings_fired(model, base, scen, sc, cat),
                            "carried_forward_from": {s: (v["carried_from"], v["generated_carried"]) for s, v in base.items()}})
    touched = sorted({lv.get("stream") for lv in sc["levers"] if lv.get("stream")} |
                     {s for lv in sc["levers"] if lv["lever"] in ("water_recycle_rate_pct", "gas_use_share_pct", "scrap_return_share_pct")
                      for s in (lever_targets(model, lv["lever"], cat)[0] or {})} |
                     (set(model["streams"]) if any(lv["lever"] == "production_change_pct" for lv in sc["levers"]) else set()))
    return {"scenario": sc, "basis": "ASSUMED", "validation_status": model["split"]["status"],
            "label": ("ASSUMED scenario output" + ("" if model["split"]["status"] == "validated" else "; UNVALIDATED model")),
            "forecast_periods": model["forecast_periods"], "streams_touched_by_levers": touched,
            "user_coefficients": [{"coupling": k, "value": v, "basis": "ASSUMED", "source": "user scenario"} for k, v in sc["coefficients"].items()],
            "note": "Differences against the baseline run with the same random draws; 90 % intervals (5th-95th percentile). "
                    "Both share distributions and every version set are reported; none is chosen. No totals, savings or rankings.",
            "results": results}


def save_scenario(folder, scenario):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{scenario['name']}.json").write_text(json.dumps(scenario, indent=1), encoding="utf-8")


def list_scenarios(folder):
    out = [BASELINE]
    if folder.exists():
        for f in sorted(folder.glob("*.json")):
            if f.stem != "baseline":
                out.append(json.loads(f.read_text(encoding="utf-8")))
    return out
