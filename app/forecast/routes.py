"""Forecast endpoints (Phase 7 part 5). No existing endpoint changes.

GET /api/forecast/explain?index=<row>          SHAP contributions of the walk-forward model (UCI DAEWOO data) for one row
                                               of the last fold's test block (404 outside it; 400 without index)
GET /api/forecast/{upload_id}/series           the series of an upload that can be forecast, with their lengths
GET /api/forecast/{upload_id}?series=<id>      forecast, 90 % interval, method, evidence ASSUMED (rule B1/B6)
Errors as in step 2f: 404 unknown upload or series, 409 mapping not applied, 400 missing parameter.
"""
from fastapi import APIRouter, HTTPException, Query

from graph.routes import _load

from . import explain as E
from .generic import forecast, list_series

router = APIRouter()


@router.get("/api/forecast/explain")
def forecast_explain(index: int = Query(None)):
    if index is None:
        raise HTTPException(400, "give ?index=<row position in app.prep.load()> inside the last fold's test block")
    try:
        return E.explain_index(index)
    except IndexError as e:
        raise HTTPException(404, str(e))


@router.get("/api/forecast/{upload_id}/series")
def forecast_series(upload_id: str):
    _, G = _load(upload_id)
    return {"upload_id": upload_id, "series": list_series(G)}


@router.get("/api/forecast/{upload_id}")
def forecast_upload(upload_id: str, series: str = Query(None)):
    if not series:
        raise HTTPException(400, "give ?series=<id>; see /api/forecast/{upload_id}/series")
    _, G = _load(upload_id)
    try:
        return {"upload_id": upload_id, **forecast(G, series)}
    except KeyError as e:
        raise HTTPException(404, str(e))
