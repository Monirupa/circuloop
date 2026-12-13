"""Viewer state for the 3D viewer from a simulation run on an upload (Phase 7 step 3e).

The viewer computes nothing; this module produces every number it shows. Simulation-based digital model prototype,
not a digital twin (no live plant link).

Nodes      one producer node per modelled stream (model_part and x, y, z from the catalogue family viz block), one node
           per destination (catalogue route viz block when the destination is a catalogue route), one stock node per
           stream. Nodes with no catalogue viz get a generic model_part (slug of their name) and a fallback position on
           the bottom row; the viewer draws a labelled generic box for any part missing from plant.glb.
Timeline   calibration and validation periods (printed values of the chosen version set; a destination with no fact
           is shown as 0 with an info alert), then 5 forecast periods (median of the scenario run; 90 % intervals in
           step.intervals). Flows in tonnes keyed "from->to".
Stocks     opening stock unknown unless uploaded: the level shown is the smallest opening that keeps the level >= 0
           over the timeline (stated in an alert); stock change = generated - routed.
Alerts     balance REVIEW (graph.balance.stream_balance), stock drawdown, not-reported destinations, "ASSUMED scenario"
           and forecast flags. Stock overflow needs an uploaded capacity: the canonical schema has none, so it never fires.
Evidence   per flow: the weakest basis on the lineage of its printed facts (graph.lineage); stock flows are at best
           DERIVED; every flow touched by a lever or a user coefficient is ASSUMED.
"""
import hashlib
import json
import re
import struct
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from catalog import load_catalog
from consistency import weakest_basis
from graph.balance import stream_balance
from graph.lineage import flow_lineage

from .engine import pick
from .scenarios import BASELINE, check_scenario, forward, lever_targets
from .state_schema import SimState

TWIN = Path(__file__).resolve().parent.parent / "static" / "twin"
MANIFEST = TWIN / "models" / "parts_manifest.json"
GLB = TWIN / "models" / "plant.glb"


def slug(s):
    x = re.sub(r"[^a-z0-9]+", "_", str(s).lower()).strip("_") or "part"
    return x if x[0].isalpha() else f"part_{x}"


def parts_manifest(cat=None):
    cat = cat or load_catalog()
    parts = {}
    for p in cat.processes:
        parts.setdefault(p.viz.model_part, []).append({"kind": "process family", "id": p.id, "name": p.name})
        for r in p.reuse_routes:
            parts.setdefault(r.viz.model_part, []).append({"kind": "reuse route", "id": r.id, "family": p.id, "name": r.name})
    return {"generated_from": "app/catalog/processes.yaml (by app/sim/state.py parts_manifest)",
            "note": "Name each Blender object exactly after its model_part. Any part missing from plant.glb is drawn as a "
                    "labelled generic box by the viewer.",
            "parts": [{"model_part": k, "belongs_to": v} for k, v in sorted(parts.items())]}


def write_parts_manifest():
    MANIFEST.write_text(json.dumps(parts_manifest(), indent=1) + "\n", encoding="utf-8")


def glb_object_names(path=GLB):
    """Node names in a .glb (glTF binary) file, read from its JSON chunk; None if there is no file."""
    if not path.exists():
        return None
    b = path.read_bytes()
    magic, _, _ = struct.unpack_from("<4sII", b, 0)
    if magic != b"glTF":
        return set()
    clen, ctype = struct.unpack_from("<I4s", b, 12)
    j = json.loads(b[20:20 + clen].decode("utf-8"))
    return {n.get("name") for n in j.get("nodes", []) if n.get("name")}


def _clamp(v):
    return float(min(100.0, max(0.0, v)))


def _viz_index(cat):
    fam = {p.id: p.viz for p in cat.processes}
    rte = {r.id: r.viz for p in cat.processes for r in p.reuse_routes}
    return fam, rte


def build_state(G, model, upload_id, scenario=None, version_set=None, dist="normal", catalog=None):
    cat = catalog or load_catalog()
    sc = check_scenario(scenario or BASELINE, model, cat)
    vlabels = [v["label"] for v in model["version_sets"]]
    vlabel = version_set or vlabels[0]
    if vlabel not in vlabels:
        raise KeyError(f"unknown version set {vlabel!r}; available: {vlabels}")
    vset = next(v for v in model["version_sets"] if v["label"] == vlabel)
    fam_viz, rte_viz = _viz_index(cat)
    sp = model["split"]
    synthetic = any("SYNTHETIC" in str(e.get("source_doc", "")).upper() for _, _, e in G.edges(data=True) if e.get("printed"))
    nodes, flows, evidence, fallback = {}, [], {}, [0]

    def add_node(nid, label, typ, viz=None, near=None):
        if nid in nodes:
            return
        if viz is not None:
            part, x, y, z = viz.model_part, viz.x, viz.y, viz.z
        elif near is not None:
            part, x, y, z = slug(nid), near[0], near[1] + 8, near[2]
        else:
            fallback[0] += 1
            part, x, y, z = slug(label), 5 + 10 * ((fallback[0] - 1) % 10), 95, 0
        nodes[nid] = {"id": nid, "label": label, "type": typ, "model_part": part, "x": _clamp(x), "y": _clamp(y), "z": _clamp(z)}

    # lever / coefficient touches
    touched_streams = set()
    for lv in sc["levers"]:
        if lv["lever"] == "production_change_pct":
            touched_streams |= set(model["streams"])
        elif lv["lever"] == "route_shift_pp":
            touched_streams.add(lv["stream"])
        else:
            touched_streams |= set(lever_targets(model, lv["lever"], cat)[0] or {})
    coef_routes = {(f"{c.from_process}:{c.material}", c.to_process) for c in cat.couplings if c.id in sc["coefficients"]}

    sb = stream_balance(G)
    base = forward(model, vlabel, dist, sc, cat)
    per_stream = {}
    for s, m in sorted(model["streams"].items()):
        fv = fam_viz.get(m["family"])
        prod_id = f"src:{s}"
        add_node(prod_id, f"{s} ({', '.join(m['producers'])})", "process", fv)
        near = (nodes[prod_id]["x"], nodes[prod_id]["y"], nodes[prod_id]["z"])
        stock_id = f"stock:{s}"
        add_node(stock_id, f"stock of {s} (unrouted: stored, flared or not reported)", "storage", None, near)
        routes = sorted(m["fits"][vlabel]["routes"])
        fids = {}
        for r in routes:
            rid = f"dst:{r}"
            add_node(rid, r, "route", rte_viz.get(r))
            fid = f"{prod_id}->{rid}"
            fids[r] = fid
            flows.append({"id": fid, "from": prod_id, "to": rid, "material": s})
            facts = [e["fact_id"] for _, _, e in G.edges(data=True) if e.get("printed") and e.get("process_id") == r
                     and e["relation"] in ("RECEIVES", "EXPORTS") and f"mat:{e['material']}" in G and e["material"] in m["materials"]]
            ev = weakest_basis([{"basis": flow_lineage(G, f)["weakest_basis_path"]} for f in facts]) if facts else "ASSUMED"
            if s in touched_streams or (s, r) in coef_routes:
                ev = "ASSUMED"
            evidence[fid] = ev
        sfid = f"{prod_id}->{stock_id}"
        fids["__stock__"] = sfid
        flows.append({"id": sfid, "from": prod_id, "to": stock_id, "material": s})
        gfacts = [e["fact_id"] for _, _, e in G.edges(data=True) if e.get("printed") and e["relation"] == "PRODUCES" and e["material"] in m["materials"]]
        sev = weakest_basis([{"basis": "DERIVED"}] + [{"basis": flow_lineage(G, f)["weakest_basis_path"]} for f in gfacts])
        evidence[sfid] = "ASSUMED" if s in touched_streams else sev
        per_stream[s] = {"m": m, "routes": routes, "fids": fids, "prod": prod_id, "stock": stock_id}

    # timeline
    steps, t = [], 0
    obs_level = {s: 0.0 for s in per_stream}
    raw_levels = {s: [] for s in per_stream}
    for p in sp["periods"]:
        kind = "calibration" if p in sp["calibration"] else "validation"
        st = {"t": t, "period": p, "kind": kind, "flows": {}, "stocks": {}, "alerts": []}
        for s, d in per_stream.items():
            v = pick(d["m"], p, vset)
            routed = 0.0
            for r in d["routes"]:
                val = (v["routes"].get(r) if v else None)
                if val is None:
                    st["alerts"].append({"node": f"dst:{r}", "message": f"{s} -> {r}: no fact in {p}; shown as 0 (not reported, not a printed zero)", "level": "info"})
                st["flows"][d["fids"][r]] = float(val or 0.0)
                routed += float(val or 0.0)
            change = (v["generated"] - routed) if v else 0.0
            st["flows"][d["fids"]["__stock__"]] = max(change, 0.0)
            obs_level[s] += change
            raw_levels[s].append(obs_level[s])
            if v is None:
                st["alerts"].append({"node": d["prod"], "message": f"{s}: no data in {p}", "level": "info"})
            elif change < 0:
                st["alerts"].append({"node": d["stock"], "message": f"{s}: routed exceeds generated by {-change:,.0f} t in {p} "
                                     "(drawdown of stock, or a record inconsistency: both explanations kept open)", "level": "warning"})
            if v is not None:
                for r in sb:
                    if r["period"] == p and r["material"] in d["m"]["materials"] and r["source_doc"] in v["sources"] and r["verdict"] != "OK":
                        gap = (f"reading A {r['gap_a_pct']} % / B {r['gap_b_pct']} %" if r.get("two_readings") else f"gap {r['gap_pct']} %")
                        st["alerts"].append({"node": d["prod"], "message": f"balance {r['verdict'] or 'no verdict (readings disagree)'}: "
                                             f"{r['material']} {p} ({gap}; tolerance 2.0 %)", "level": "warning"})
        steps.append(st)
        t += 1
    for i, per in enumerate(model["forecast_periods"]):
        st = {"t": t, "period": per, "kind": "forecast", "flows": {}, "stocks": {}, "alerts": [], "intervals": {}}
        for s, d in per_stream.items():
            run = base.get(s)
            if run is None:
                # forward() makes no run for a stream whose calibration fit has no routes. Every flow id still needs a
                # value (state schema), so show 0 and say why; no stock level is guessed for this stream.
                for fid in d["fids"].values():
                    st["flows"][fid] = 0.0
                st["alerts"].append({"node": d["prod"], "message": f"{s}: not forecast (no destinations in the calibration "
                                     "periods, so there is no routing fit); flows shown as 0, not a forecast of 0", "level": "warning"})
                continue
            step = run["steps"][i]
            for r in d["routes"]:
                x = step["flows"][r]
                st["flows"][d["fids"][r]] = max(float(np.median(x)), 0.0)
                st["intervals"][d["fids"][r]] = {"median": float(np.median(x)), "lo": float(np.percentile(x, 5)), "hi": float(np.percentile(x, 95))}
            ch = step["stock_change"]
            st["flows"][d["fids"]["__stock__"]] = max(float(np.median(ch)), 0.0)
            st["intervals"][d["fids"]["__stock__"]] = {"median": float(np.median(ch)), "lo": float(np.percentile(ch, 5)), "hi": float(np.percentile(ch, 95))}
            raw_levels[s].append(obs_level[s] + float(np.median(step["stock_level"])))
            if sc["levers"] and s in touched_streams:
                st["alerts"].append({"node": d["prod"], "message": f"ASSUMED scenario '{sc['name']}'", "level": "info"})
        st["alerts"].append({"node": next(iter(nodes)), "message": "forecast: generation carried forward from the last printed period (ASSUMED)"
                             + ("" if sp["status"] == "validated" else "; model UNVALIDATED"), "level": "info"})
        steps.append(st)
        t += 1
    # stock levels: smallest opening that keeps every level >= 0 (opening unknown)
    for s, d in per_stream.items():
        opening = max(0.0, -min(raw_levels[s])) if raw_levels[s] else 0.0
        for st, lvl in zip(steps, raw_levels[s]):
            st["stocks"][d["stock"]] = max(opening + lvl, 0.0)
        steps[0]["alerts"].append({"node": d["stock"], "message": f"{s}: opening stock unknown; levels shown from the smallest opening "
                                   f"that keeps them >= 0 ({opening:,.0f} t, ASSUMED). Changes are from the data; the level is not.",
                                   "level": "info"})
    required = sorted({n["model_part"] for n in nodes.values()})
    glb = glb_object_names()
    missing = required if glb is None else sorted(set(required) - glb)
    payload = {"upload_id": upload_id, "scenario": sc, "version_set": vlabel, "distribution": dist}
    run_id = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
    validated = True if sp["status"] == "validated" else "unvalidated"
    if validated is True and not model["streams"]:
        validated = False
    label = ("SYNTHETIC: " if synthetic else "") + \
        f"Simulation-based digital model prototype (no live plant link), upload {upload_id}, scenario '{sc['name']}' (ASSUMED), " \
        f"version set '{vlabel}', {dist} shares." + ("" if validated is True else " UNVALIDATED.")
    state = {"schema_version": 1, "synthetic": synthetic, "data_label": label, "units": {"flows": "per period, in the unit of each stream (keys 'stream:<id>')", "stocks": "unit of the stream",
                       **{f"stream:{k}": d["m"]["unit"] for k, d in per_stream.items()}},
             "nodes": list(nodes.values()), "flows": flows, "timeline": steps, "evidence": evidence,
             "upload_id": upload_id, "scenario": sc, "run_id": run_id,
             "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "validated": validated,
             "version_set": vlabel, "distribution": dist, "required_model_parts": required, "missing_model_parts": missing,
             "not_modelled": model["not_modelled"],
             "notes": ["validated = checked against held-out periods, not passed: see GET /api/sim/validation",
                       "plant.glb not found: every required part is listed as missing and drawn as a generic box" if glb is None
                       else "missing parts are drawn as labelled generic boxes",
                       "boundary supply flows (e.g. make-up water) are not shown: only modelled streams are",
                       f"other version sets (none preferred): {[v for v in vlabels if v != vlabel]}"]}
    return SimState.model_validate(state).model_dump(by_alias=True, exclude_none=True)
