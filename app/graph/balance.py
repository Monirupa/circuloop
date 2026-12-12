"""Balances on an upload's network. Every documented source is balanced separately (never summed across documents).

1. Process level, per process, period, source document and unit:
       inputs = outputs + stock change + declared losses          (within TOLERANCE_PCT of inputs)
   inputs  = RECEIVES and SUPPLIES facts into the process
   outputs = PRODUCES facts out of the process, except declared losses
   losses  = PRODUCES facts whose material name contains the word "loss" or "losses" (declared by the upload)
   A process that reports only outputs, or only inputs, cannot be balanced: status NOT_EVALUABLE with the reason.

2. Stream level (flow conservation of a material), per source, period, material and unit:
   produced = PRODUCES facts; received = RECEIVES and EXPORTS facts.
   Two-reading treatment, as in app/consistency.py, when the stream is received both by a process with role
   "recycled" and by one with role "sold" (roles from graph["roles"]):
       Reading A: gap = produced - recycled - sold - other received   (recycled separate from sold)
       Reading B: gap = produced - sold - other received              (recycled counted inside sold)
   Both are reported with their status; the verdict is given only when they agree, otherwise None ("readings
   disagree"). status() and reading_interpretation() are imported from app/consistency.py (not changed).
   If the upload states sold_includes_recycled (True -> Reading B, False -> Reading A), only that reading decides,
   and the result says the reading came from the upload.
   Otherwise a single reading: gap = produced - received.

Every result lists the facts on each side (fact id, row, quantity) so the cause of a gap can be traced.
"""
from collections import defaultdict

from consistency import TOLERANCE_PCT, reading_interpretation, status


def _fact(e):
    return {"fact_id": e["fact_id"], "row": e.get("row"), "process_id": e.get("process_id"), "material": e["material"],
            "quantity": e["quantity"], "basis": e["basis"], "page": e.get("page")}


def _is_loss(material):
    words = set(str(material).lower().replace("_", " ").replace("-", " ").split())
    return bool(words & {"loss", "losses"})


def process_balance(G, tolerance=TOLERANCE_PCT):
    groups = defaultdict(lambda: {"in": [], "out": [], "stock": [], "loss": []})
    for u, v, k, e in G.edges(keys=True, data=True):
        if not e.get("printed"):
            continue
        r = e["relation"]
        if r in ("RECEIVES", "SUPPLIES") and G.nodes[v]["kind"] in ("process", "route"):
            groups[(v, e["period"], e["source_doc"], e["unit"])]["in"].append(e)
        elif r == "PRODUCES":
            groups[(u, e["period"], e["source_doc"], e["unit"])]["loss" if _is_loss(e["material"]) else "out"].append(e)
        elif r == "STOCK_CHANGE" and G.nodes[u]["kind"] in ("process", "route"):
            groups[(u, e["period"], e["source_doc"], e["unit"])]["stock"].append(e)
    out = []
    for (node, period, src, unit), g in sorted(groups.items()):
        s = {k: sum(e["quantity"] for e in g[k]) for k in g}
        row = {"process": G.nodes[node]["label"], "node": node, "period": period, "source_doc": src, "unit": unit,
               "inputs": s["in"], "outputs": s["out"], "stock_change": s["stock"], "declared_losses": s["loss"],
               "facts": {k: [_fact(e) for e in g[k]] for k in g}}
        if not g["in"] or not (g["out"] or g["loss"] or g["stock"]):
            row.update(status="NOT_EVALUABLE", gap=None, gap_pct=None,
                       reason="no inputs reported for this process" if not g["in"] else "no outputs reported for this process")
        else:
            gap = s["in"] - s["out"] - s["stock"] - s["loss"]
            pct = round(100 * gap / s["in"], 2) if s["in"] else None
            row.update(status=status(pct, tolerance) if pct is not None else "NOT_EVALUABLE", gap=gap, gap_pct=pct,
                       reason=None)
        out.append(row)
    return out


def stream_balance(G, reading_flags=None, tolerance=TOLERANCE_PCT):
    """reading_flags: {(source_doc, period, material): True/False} from an upload's sold_includes_recycled column."""
    flags = reading_flags or {}
    roles = {pid: r["role"] for pid, r in G.graph.get("roles", {}).items()}
    groups = defaultdict(lambda: {"produced": [], "recycled": [], "sold": [], "other": []})
    for u, v, k, e in G.edges(keys=True, data=True):
        if not e.get("printed"):
            continue
        key = (e["source_doc"], e["period"], e["material"], e["unit"])
        if e["relation"] == "PRODUCES":
            groups[key]["produced"].append(e)
        elif e["relation"] in ("RECEIVES", "EXPORTS"):
            groups[key][roles.get(e["process_id"]) or "other"].append(e)
    out = []
    for (src, period, material, unit), g in sorted(groups.items()):
        if not g["produced"] or not (g["recycled"] or g["sold"] or g["other"]):
            continue
        gen = sum(e["quantity"] for e in g["produced"])
        rec, sold, oth = (sum(e["quantity"] for e in g[k]) for k in ("recycled", "sold", "other"))
        row = {"source_doc": src, "period": period, "material": material, "unit": unit, "produced": gen,
               "recycled": rec, "sold": sold, "other_received": oth,
               "facts": {k: [_fact(e) for e in g[k]] for k in g}}
        if g["recycled"] and g["sold"]:
            ga, gb = gen - rec - sold - oth, gen - sold - oth
            pa, pb = round(100 * ga / gen, 2), round(100 * gb / gen, 2)
            sa, sb = status(pa, tolerance), status(pb, tolerance)
            row.update(two_readings=True, gap_a=ga, gap_a_pct=pa, status_a=sa, gap_b=gb, gap_b_pct=pb, status_b=sb,
                       **reading_interpretation(gen, rec, sa, sb, tolerance))
            flag = flags.get((src, period, material))
            if flag is None:
                row.update(reading_source="both readings reported (no sold_includes_recycled in the upload)",
                           verdict=sa if sa == sb else None,
                           verdict_note=None if sa == sb else "readings disagree: no verdict")
            else:
                row.update(reading_source="upload column sold_includes_recycled = " + str(bool(flag)).lower(),
                           reading_used="B" if flag else "A", verdict=sb if flag else sa, verdict_note=None)
        else:
            gp = gen - rec - sold - oth
            pct = round(100 * gp / gen, 2)
            row.update(two_readings=False, gap=gp, gap_pct=pct, verdict=status(pct, tolerance),
                       reading_source="single reading (no recycled and sold receivers both present)")
        out.append(row)
    return out
