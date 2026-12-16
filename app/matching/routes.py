"""Matching endpoints (M5). No existing endpoint changes.

GET /api/matching/sources                                   the evidence base with classes and check status
GET /api/matching/buyers?upload_id=&period=                  potential buyers and industries, three by-product groups
GET /api/matching/{upload_id}?stream=&iron=&free_lime=&quantity=&lat=&lon=
GET /api/matching/{upload_id}/why?stream=&pathway_id=
Errors: 404 unknown upload, stream or pathway; 409 mapping not applied; 400 missing or non-numeric parameter.
"""
from fastapi import APIRouter, HTTPException, Query

from graph.routes import _load

from . import buyers as B
from . import engine as E

router = APIRouter()


def _num(name, v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except ValueError:
        raise HTTPException(400, f"{name} must be a number")


@router.get("/api/matching/sources")
def sources():
    vis = E.visual_status()
    return {"records": [{**r, "visual_check": vis.get(r["pathway_id"], "not applicable (lead)")} for r in E.records()],
            "specs": E.specs(), "rules": E.rules(), "tiers": E.TIERS, "disclaimer": E.DISCLAIMER}


def _props(iron, free_lime, quantity, lat, lon):
    return {"iron": _num("iron", iron), "free_lime": _num("free_lime", free_lime), "quantity": _num("quantity", quantity),
            "lat": _num("lat", lat), "lon": _num("lon", lon)}


@router.get("/api/matching/buyers")
def potential_buyers(upload_id: str = Query(None), period: str = Query(None)):
    """upload_id is optional: the evidence is the same for every upload; with one, its own quantities are shown beside it."""
    G = _load(upload_id)[1] if upload_id else None
    return {"upload_id": upload_id, "period": period, **B.buyers(G, period or None)}


@router.get("/api/matching/{upload_id}")
def matching(upload_id: str, stream: str = Query(None), iron: str = Query(None), free_lime: str = Query(None),
             quantity: str = Query(None), lat: str = Query(None), lon: str = Query(None)):
    if not stream:
        raise HTTPException(400, "give ?stream=<printed material name, material key or family id>")
    props = _props(iron, free_lime, quantity, lat, lon)
    _, G = _load(upload_id)
    try:
        return {"upload_id": upload_id, **E.match(G, stream, props)}
    except KeyError as e:
        raise HTTPException(404, str(e))


@router.get("/api/matching/{upload_id}/why")
def matching_why(upload_id: str, pathway_id: str = Query(None), stream: str = Query(None)):
    if not pathway_id or not stream:
        raise HTTPException(400, "give ?stream=...&pathway_id=...")
    _, G = _load(upload_id)
    try:
        return {"upload_id": upload_id, **E.why(G, stream, pathway_id)}
    except KeyError as e:
        raise HTTPException(404, str(e))
