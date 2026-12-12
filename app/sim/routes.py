"""Simulation endpoints for an upload (Phase 7 step 3f). Simulation-based digital model prototype, no live plant link.

GET  /api/sim/scenarios?upload_id=       baseline + saved scenarios, and the levers enabled / disabled for the upload
POST /api/sim/run   {upload_id, scenario} validate, save under uploads/<id>/scenarios/<name>.json (git-ignored), run
GET  /api/sim/state?upload_id=&scenario=  viewer state (served from app/sim/api.py; no parameters -> fixture, unchanged)
GET  /api/sim/model-parts?upload_id=     parts manifest, and the parts this upload's state needs / misses
GET  /api/sim/validation?upload_id=      held-out validation (rules of step 3a)

Errors: 404 unknown or malformed upload id (or unknown saved scenario / version set), 409 mapping not applied,
400 bad scenario, 422 lever disabled for this upload.
"""
import json

from fastapi import APIRouter, Body, HTTPException, Query

from catalog import load_catalog
from graph.routes import _load

from .engine import build_model
from .scenarios import BASELINE, LeverDisabled, ScenarioError, check_scenario, list_scenarios, run_scenario, save_scenario, available_levers
from .state import build_state, parts_manifest
from .validate import reading_lines, summarise, validate_model

router = APIRouter()


def _model(upload_id):
    d, G = _load(upload_id)          # 404 / 409 as in step 2f
    return d, G, build_model(G)


def _scenario_by_name(d, name):
    if name in (None, "", "baseline"):
        return BASELINE
    for sc in list_scenarios(d / "scenarios"):
        if sc["name"] == name:
            return sc
    raise HTTPException(404, f"unknown scenario {name!r} for this upload; POST /api/sim/run saves one")


def _guard(fn):
    try:
        return fn()
    except LeverDisabled as e:
        raise HTTPException(422, str(e))
    except ScenarioError as e:
        raise HTTPException(400, str(e))


@router.get("/api/sim/scenarios")
def scenarios(upload_id: str = Query(...)):
    d, G, M = _model(upload_id)
    return {"upload_id": upload_id, "scenarios": list_scenarios(d / "scenarios"), "levers": available_levers(M),
            "couplings": [c.model_dump() for c in load_catalog().couplings], "validation_status": M["split"]["status"],
            "note": "Every scenario output is ASSUMED. No totals, savings or rankings are produced."}


@router.post("/api/sim/run")
def run(body: dict = Body(...)):
    if not isinstance(body, dict) or "upload_id" not in body or "scenario" not in body:
        raise HTTPException(400, "body must be {upload_id, scenario}")
    d, G, M = _model(str(body["upload_id"]))
    sc = _guard(lambda: check_scenario(body["scenario"], M))
    if sc["name"] == "baseline" and sc["levers"]:
        raise HTTPException(400, "the name 'baseline' is reserved for the scenario with no levers")
    result = _guard(lambda: run_scenario(M, sc))
    if sc["name"] != "baseline":
        save_scenario(d / "scenarios", sc)
    return {"upload_id": body["upload_id"], "saved_as": None if sc["name"] == "baseline" else
            f"uploads/{body['upload_id']}/scenarios/{sc['name']}.json", **result}


def state_for_upload(upload_id, scenario=None, version_set=None, distribution="normal"):
    d, G, M = _model(upload_id)
    if distribution not in ("normal", "lognormal"):
        raise HTTPException(400, "distribution must be normal or lognormal")
    sc = _scenario_by_name(d, scenario)
    try:
        return _guard(lambda: build_state(G, M, upload_id, sc, version_set, distribution))
    except KeyError as e:
        raise HTTPException(404, str(e))


@router.get("/api/sim/model-parts")
def model_parts(upload_id: str = Query(None)):
    man = parts_manifest()
    if not upload_id:
        return {"manifest": man}
    s = state_for_upload(upload_id)
    return {"upload_id": upload_id, "manifest": man, "required_model_parts": s["required_model_parts"],
            "missing_model_parts": s["missing_model_parts"],
            "fallback": "parts missing from plant.glb are drawn as labelled generic boxes"}


@router.get("/api/sim/validation")
def validation(upload_id: str = Query(...)):
    d, G, M = _model(upload_id)
    res = validate_model(M)
    synthetic = any("SYNTHETIC" in str(e.get("source_doc", "")).upper() for _, _, e in G.edges(data=True) if e.get("printed"))
    summ = summarise(res)
    return {"upload_id": upload_id, "status": res["status"], "split": M["split"], "synthetic": synthetic,
            "version_sets": [v["label"] for v in M["version_sets"]], "summary": summ, "rows": res["rows"],
            "reading": reading_lines(summ, synthetic), "not_modelled": M["not_modelled"],
            "note": "validated = checked against held-out periods, not passed. Baseline 3 is not independent on the Tata data."}
