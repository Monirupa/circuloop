"""GET /api/sim/state: the simulation state read by the 3D twin viewer.

For now it returns the hand-written SYNTHETIC fixture data/samples/sim_state_example.json, validated against
app/sim/state_schema.py on every request. A simulation engine will replace the fixture later.
"""
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

from .state_schema import SimState

router = APIRouter()
FIXTURE = Path(__file__).resolve().parent.parent.parent / "data" / "samples" / "sim_state_example.json"


@router.get("/api/sim/state")
def sim_state():
    try:
        state = SimState.model_validate(json.loads(FIXTURE.read_text(encoding="utf-8")))
    except Exception as e:
        raise HTTPException(500, f"simulation state fixture is invalid: {e}")
    # exclude_none: the optional fields added in step 3e are absent from the fixture, so the response stays byte-identical
    return state.model_dump(by_alias=True, exclude_none=True)
