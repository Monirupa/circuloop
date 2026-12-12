"""Lineage on an upload's network: for a flow, the path back to its source facts and the weakest basis.

flow_lineage(G, flow):  start at the edge whose fact_id is `flow` (a printed fact "r<row>" or a DERIVED edge key).
  - A DERIVED edge leads to the facts in its derived_from list.
  - Any edge leads upstream to the printed quantity facts entering its start node in the same period and source
    document (a stream's PRODUCES / SUPPLIES facts; a process's RECEIVES / SUPPLIES facts), recursively, without
    revisiting. DERIVED edges are reached only through derived_from (never as an upstream source: circular).
  Weakest basis on the path uses the project's rule, consistency.weakest_basis (OBSERVED > DERIVED > ASSUMED).
dependents(G, flow): the reverse: edges downstream in the same period and source, and DERIVED edges built from it.
"""
from collections import deque

from consistency import BASIS_RANK, weakest_basis

QUANTITY = {"PRODUCES", "RECEIVES", "SUPPLIES", "EXPORTS", "STOCK_CHANGE", "UNACCOUNTED", "UNEXPLAINED_EXCESS"}


def _edges_by_id(G):
    return {e["fact_id"]: (u, v, k, e) for u, v, k, e in G.edges(keys=True, data=True) if e.get("fact_id")}


def _rec(u, v, e, depth, via):
    return {"fact_id": e["fact_id"], "relation": e["relation"], "from": u, "to": v, "material": e.get("material"),
            "quantity": e.get("quantity"), "unit": e.get("unit"), "period": e.get("period"), "basis": e.get("basis"),
            "source_doc": e.get("source_doc"), "page": e.get("page"), "row": e.get("row"), "printed": e.get("printed"),
            "depth": depth, "reached_via": via}


def flow_lineage(G, flow):
    idx = _edges_by_id(G)
    if flow not in idx:
        raise KeyError(f"unknown flow {flow!r}")
    u0, v0, _, e0 = idx[flow]
    path, seen = [], {flow}
    q = deque([(u0, v0, e0, 0, "start")])
    while q:
        u, v, e, depth, via = q.popleft()
        path.append(_rec(u, v, e, depth, via))
        for fid in e.get("derived_from") or []:
            if fid not in seen and fid in idx:
                seen.add(fid)
                a, b, _, ee = idx[fid]
                q.append((a, b, ee, depth + 1, f"derived_from of {e['fact_id']}"))
        for a, b, kk, ee in G.in_edges(u, keys=True, data=True):
            # upstream steps follow printed facts only: a DERIVED gap entering the same node is computed FROM this
            # flow's group, so treating it as a source would be circular
            if ee.get("printed") and ee.get("relation") in QUANTITY and ee.get("fact_id") not in seen and \
                    ee.get("period") == e.get("period") and ee.get("source_doc") == e.get("source_doc"):
                seen.add(ee["fact_id"])
                q.append((a, b, ee, depth + 1, f"upstream of {u}"))
    sources = [p for p in path if p["printed"]]
    return {"flow": flow, "path": path, "source_facts": [p["fact_id"] for p in sources],
            "weakest_basis_path": weakest_basis(path),
            "weakest_basis_source_facts": weakest_basis(sources) if sources else None,
            "rule": "OBSERVED > DERIVED > ASSUMED (consistency.BASIS_RANK)", "basis_rank": BASIS_RANK}


def dependents(G, flow):
    idx = _edges_by_id(G)
    if flow not in idx:
        raise KeyError(f"unknown flow {flow!r}")
    u0, v0, _, e0 = idx[flow]
    out, seen = [], {flow}
    q = deque([(v0, e0)])
    for fid, (a, b, _, ee) in idx.items():          # DERIVED edges computed from this flow
        if flow in (ee.get("derived_from") or []) and fid not in seen:
            seen.add(fid)
            out.append(_rec(a, b, ee, 1, f"derived from {flow}"))
    while q:
        node, e = q.popleft()
        for a, b, kk, ee in G.out_edges(node, keys=True, data=True):
            if ee.get("relation") in QUANTITY and ee.get("fact_id") not in seen and \
                    ee.get("period") == e.get("period") and ee.get("source_doc") == e.get("source_doc"):
                seen.add(ee["fact_id"])
                out.append(_rec(a, b, ee, 1, f"downstream of {node}"))
                q.append((b, ee))
    return {"flow": flow, "dependents": out}
