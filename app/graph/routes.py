"""Network endpoints for an upload (added with include_router; no existing endpoint changes).

GET /api/network/{upload_id}                      nodes, edges, unmatched names, roles, unexplained inputs
GET /api/network/{upload_id}/coverage             per catalogue family: complete / partial / none
GET /api/network/{upload_id}/balance              process-level and stream-level balance
GET /api/network/{upload_id}/lineage?flow=...     path back to source facts, weakest basis
GET /api/network/{upload_id}/sankey               {nodes, links} for a Sankey diagram

Errors: 404 unknown or malformed upload id, or unknown flow; 409 mapping not applied yet; 400 missing flow.
The network is rebuilt from uploads/<id>/canonical.csv and saved to uploads/<id>/network.json (git-ignored).
"""
import json

from fastapi import APIRouter, HTTPException, Query

from ingest.mapping import USER_UPLOAD, _value
from ingest.store import UploadError, _dir, read_table

from .balance import process_balance, stream_balance
from .builder import build_network, load_canonical_csv, save_network
from .coverage import network_coverage
from .lineage import dependents, flow_lineage

router = APIRouter()
FLAG_COLUMN = "sold_includes_recycled"
TRUE, FALSE = {"true", "yes", "1", "y"}, {"false", "no", "0", "n"}


def _load(upload_id):
    try:
        d = _dir(upload_id)
    except UploadError as e:
        raise HTTPException(404, str(e))
    if not (d / "canonical.csv").exists():
        raise HTTPException(409, "mapping not applied yet: POST /api/upload/{id}/mapping first")
    G = build_network(load_canonical_csv(d / "canonical.csv"))
    save_network(G, d / "network.json")
    return d, G


def _reading_flags(d):
    """sold_includes_recycled from the original upload, keyed by (source_doc, period, material) via the stored mapping."""
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    if FLAG_COLUMN not in meta["columns"] or not (d / "mapping.json").exists():
        return {}
    fields = json.loads((d / "mapping.json").read_text(encoding="utf-8"))
    fields = fields.get("fields", fields)
    rows, _ = read_table(d / meta["saved_as"])
    flags = {}
    for r in rows:
        v = str(r.get(FLAG_COLUMN, "")).strip().lower()
        if v not in TRUE | FALSE:
            continue
        src = _value(r, fields.get("source_doc", {})) or USER_UPLOAD
        key = (str(src).strip(), str(_value(r, fields.get("period", {}))).strip(), str(_value(r, fields.get("material", {}))).strip())
        flags[key] = v in TRUE
    return flags


def _edge(u, v, e):
    keep = ("fact_id", "relation", "material", "quantity", "unit", "period", "basis", "source_doc", "page", "row",
            "printed", "process_id", "derived_from", "rule")
    return {"from": u, "to": v, **{k: e.get(k) for k in keep if k in e}}


@router.get("/api/network/{upload_id}")
def network(upload_id: str):
    d, G = _load(upload_id)
    return {"upload_id": upload_id, "saved_as": f"uploads/{upload_id}/network.json",
            "nodes": [{"id": n, **{k: a.get(k) for k in ("kind", "label", "family", "role", "catalogue_id", "declared_by")}}
                      for n, a in G.nodes(data=True)],
            "edges": [_edge(u, v, e) for u, v, e in G.edges(data=True)],
            "unmatched": G.graph["unmatched"], "unclassified": G.graph["unclassified"], "roles": G.graph["roles"], "unexplained_inputs": G.graph["unexplained_inputs"],
            "facts": G.graph["facts"], "note": G.graph["note"]}


@router.get("/api/network/{upload_id}/coverage")
def coverage(upload_id: str):
    _, G = _load(upload_id)
    return {"upload_id": upload_id, "families": network_coverage(G)}


@router.get("/api/network/{upload_id}/balance")
def balance(upload_id: str):
    d, G = _load(upload_id)
    flags = _reading_flags(d)
    return {"upload_id": upload_id, "process_balance": process_balance(G), "stream_balance": stream_balance(G, flags),
            "reading_flags_from_upload": len(flags)}


@router.get("/api/network/{upload_id}/lineage")
def lineage(upload_id: str, flow: str = Query(None)):
    if not flow:
        raise HTTPException(400, "give ?flow=<fact id>, e.g. r1")
    _, G = _load(upload_id)
    try:
        return {"upload_id": upload_id, **flow_lineage(G, flow), "dependents": dependents(G, flow)["dependents"]}
    except KeyError as e:
        raise HTTPException(404, str(e))


@router.get("/api/network/{upload_id}/sankey")
def sankey(upload_id: str, period: str = Query(None), unit: str = Query(None)):
    _, G = _load(upload_id)
    links, ids = [], {}
    for u, v, e in G.edges(data=True):
        if e.get("quantity") is None or (period and e.get("period") != period) or (unit and e.get("unit") != unit):
            continue
        for n in (u, v):
            ids.setdefault(n, len(ids))
        links.append({"source": ids[u], "target": ids[v], "value": e["quantity"], "unit": e.get("unit"),
                      "material": e.get("material"), "period": e.get("period"), "basis": e.get("basis"),
                      "flow": e.get("fact_id"), "printed": e.get("printed")})
    nodes = [{"id": n, "label": G.nodes[n].get("label", n), "kind": G.nodes[n].get("kind")} for n in sorted(ids, key=ids.get)]
    return {"upload_id": upload_id, "nodes": nodes, "links": links,
            "note": "Mixed units cannot share one Sankey: filter with ?unit=t (and ?period=) before drawing."}
