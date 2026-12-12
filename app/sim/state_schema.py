"""Contract for GET /api/sim/state, read by the 3D twin viewer (app/static/twin/).

The viewer computes nothing: every number it shows comes from this state. Field list and Blender export rules:
app/static/twin/README.md.

  nodes     id, label, type, model_part (exact object name in models/plant.glb), x, y, z (0-100 drawing grid)
  flows     id, from (node id), to (node id), material
  timeline  steps: t (integer, increasing), period (label), flows {flow id: tonnes}, stocks {node id: tonnes},
            alerts [{node, message, level}]
  evidence  {flow id: OBSERVED | DERIVED | ASSUMED}
  synthetic true for the fixture; then the data_label must contain "SYNTHETIC"

Optional fields added in Phase 7 step 3e (the fixture omits them and still validates):
  upload_id, scenario, run_id, generated_at, validated (true / false / "unvalidated"), version_set, distribution,
  required_model_parts, missing_model_parts, not_modelled, notes; per step: kind (calibration / validation / forecast)
  and intervals {flow id: {median, lo, hi}} for simulated steps.
"""
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

Basis = Literal["OBSERVED", "DERIVED", "ASSUMED"]


class Node(BaseModel):
    id: str = Field(min_length=1)
    label: str
    type: str
    model_part: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)
    z: float = Field(ge=0, le=100)


class Flow(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: str = Field(min_length=1)
    from_: str = Field(alias="from")
    to: str
    material: str


class Alert(BaseModel):
    node: str
    message: str
    level: Literal["info", "warning", "alarm"]


class Step(BaseModel):
    t: int = Field(ge=0)
    period: str
    flows: Dict[str, float]
    stocks: Dict[str, float]
    alerts: List[Alert] = []
    kind: Optional[Literal["calibration", "validation", "forecast"]] = None
    intervals: Optional[Dict[str, Dict[str, float]]] = None


class SimState(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    schema_version: int
    synthetic: bool
    data_label: str
    units: Dict[str, str]
    nodes: List[Node] = Field(min_length=1)
    flows: List[Flow] = Field(min_length=1)
    timeline: List[Step] = Field(min_length=1)
    evidence: Dict[str, Basis]
    upload_id: Optional[str] = None
    scenario: Optional[Dict[str, Any]] = None
    run_id: Optional[str] = None
    generated_at: Optional[str] = None
    validated: Optional[Union[bool, Literal["unvalidated"]]] = None
    version_set: Optional[str] = None
    distribution: Optional[str] = None
    required_model_parts: Optional[List[str]] = None
    missing_model_parts: Optional[List[str]] = None
    not_modelled: Optional[List[Dict[str, Any]]] = None
    notes: Optional[List[str]] = None

    @model_validator(mode="after")
    def _consistent(self):
        nids = [n.id for n in self.nodes]
        fids = [f.id for f in self.flows]
        if len(set(nids)) != len(nids) or len(set(fids)) != len(fids):
            raise ValueError("node and flow ids must be unique")
        for f in self.flows:
            if f.from_ not in nids or f.to not in nids:
                raise ValueError(f"flow {f.id} refers to an unknown node")
        ts = [s.t for s in self.timeline]
        if ts != sorted(set(ts)):
            raise ValueError("timeline t must be strictly increasing")
        for s in self.timeline:
            if set(s.flows) != set(fids):
                raise ValueError(f"step t={s.t}: flows must give a value for every flow id")
            if any(v < 0 for v in s.flows.values()) or any(v < 0 for v in s.stocks.values()):
                raise ValueError(f"step t={s.t}: negative tonnes")
            if not set(s.stocks) <= set(nids) or any(a.node not in nids for a in s.alerts):
                raise ValueError(f"step t={s.t}: stocks or alerts refer to an unknown node")
        if set(self.evidence) != set(fids):
            raise ValueError("evidence must give a basis for every flow id")
        if self.synthetic and "SYNTHETIC" not in self.data_label:
            raise ValueError("synthetic state must say SYNTHETIC in data_label")
        return self
