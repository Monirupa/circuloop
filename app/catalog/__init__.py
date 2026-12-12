"""Process catalogue: load and validate processes.yaml, and compute data availability from an upload.

data_available is computed here at request time from the uploaded facts. It is never written back to the YAML.
viz blocks are returned for drawing only; nothing in this module uses them in a calculation.
"""
from pathlib import Path
from typing import Dict, List, Literal, Optional

import yaml
from pydantic import BaseModel, Field, model_validator

CATALOG_PATH = Path(__file__).resolve().parent / "processes.yaml"
UNIT_OF_KIND = {"mass": "t", "electricity": "MWh", "heat": "GJ", "volume": "m3"}


class Viz(BaseModel):
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)
    z: float = Field(ge=0, le=100)
    model_part: str = Field(pattern=r"^[a-z][a-z0-9_]*$")


class Route(BaseModel):
    id: str
    name: str
    destination: str
    basis: Literal["OBSERVED", "DERIVED", "ASSUMED"]
    source: Optional[str] = None
    viz: Viz

    @model_validator(mode="after")
    def _sourced(self):
        if self.basis != "ASSUMED" and not self.source:
            raise ValueError(f"route {self.id}: basis {self.basis} needs a source")
        return self


class Bands(BaseModel):
    range: List[float] = Field(min_length=2, max_length=2)
    unit: str
    source: str = Field(min_length=1)
    page: Optional[str] = None
    note: Optional[str] = None


class DataField(BaseModel):
    material: str
    direction: Literal["in", "out", "stock"]
    unit_kind: Literal["mass", "electricity", "heat", "volume"]


class Process(BaseModel):
    id: str
    name: str
    producing_unit: str
    inputs: List[str]
    outputs: List[str]
    match: Dict[str, List[str]]
    data_fields_needed: List[DataField] = Field(min_length=1)
    reuse_routes: List[Route] = Field(min_length=1)
    bands: Optional[Bands]
    bands_basis: Literal["OBSERVED", "DERIVED", "ASSUMED"]
    viz: Viz

    @model_validator(mode="after")
    def _rules(self):
        if self.bands is None and self.bands_basis != "ASSUMED":
            raise ValueError(f"{self.id}: bands null must have bands_basis ASSUMED")
        if self.bands is not None and self.bands_basis == "ASSUMED":
            raise ValueError(f"{self.id}: bands given, so they need a source and a non-ASSUMED basis")
        for f in self.data_fields_needed:
            if f.material not in self.match:
                raise ValueError(f"{self.id}: data field material {f.material!r} has no match list")
        return self


class Catalog(BaseModel):
    version: int
    processes: List[Process]

    @model_validator(mode="after")
    def _unique(self):
        ids = [p.id for p in self.processes]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate process id")
        return self


def load_catalog(path=CATALOG_PATH) -> Catalog:
    with open(path, encoding="utf-8") as f:
        return Catalog.model_validate(yaml.safe_load(f))


def _norm(s):
    return " ".join(str(s).lower().replace("_", " ").split())


def coverage(catalog: Catalog, facts) -> List[dict]:
    """data_available per process and data field, computed from canonical facts (dicts or Fact models).
    A field is available when some fact's material matches one of its names (case-insensitive), with the same
    direction and the field's canonical unit."""
    rows = [f if isinstance(f, dict) else f.model_dump() for f in facts]
    out = []
    for p in catalog.processes:
        fields = []
        for fld in p.data_fields_needed:
            names = {_norm(n) for n in p.match[fld.material]}
            hits = [r for r in rows if _norm(r["material"]) in names and r["direction"] == fld.direction
                    and r["unit"] == UNIT_OF_KIND[fld.unit_kind]]
            fields.append({"material": fld.material, "direction": fld.direction, "unit": UNIT_OF_KIND[fld.unit_kind],
                           "data_available": bool(hits), "facts": len(hits),
                           "periods": sorted({r["period"] for r in hits})})
        out.append({"process_id": p.id, "name": p.name, "viz": p.viz.model_dump(),
                    "data_available": all(f["data_available"] for f in fields),
                    "fields_available": f"{sum(f['data_available'] for f in fields)}/{len(fields)}", "fields": fields})
    return out
