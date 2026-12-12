"""Process catalogue: load and validate processes.yaml, and compute data availability from an upload.

data_available is computed here at request time from the uploaded facts. It is never written back to the YAML.
viz blocks are returned for drawing only; nothing in this module uses them in a calculation.
"""
import re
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
    # declared plant-boundary flow: "source" = drawn from outside the plant, "sink" = leaves the plant.
    boundary: Optional[Literal["source", "sink"]] = None
    boundary_name: Optional[str] = None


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
    # optional: the data-field key of the family's main product; slag = production x intensity (Phase 7 step 3a)
    production_driver: Optional[str] = None
    # family-only aliases (user decision 2026-12-12): printed names that belong to this FAMILY. They get no material
    # key, so they never satisfy a data field, are never merged with another name into one series, and say nothing
    # about two names being the same item.
    family_aliases: List[str] = []
    # declared part-of relations (user decision 2026-12-12): {child printed name: parent printed name}, both in one match
    # list of this family. Only these are summed into one series; every other printed name is its own series.
    part_of: Dict[str, str] = {}

    @model_validator(mode="after")
    def _rules(self):
        if self.bands is None and self.bands_basis != "ASSUMED":
            raise ValueError(f"{self.id}: bands null must have bands_basis ASSUMED")
        if self.bands is not None and self.bands_basis == "ASSUMED":
            raise ValueError(f"{self.id}: bands given, so they need a source and a non-ASSUMED basis")
        for f in self.data_fields_needed:
            if f.material not in self.match:
                raise ValueError(f"{self.id}: data field material {f.material!r} has no match list")
        names = {k: {" ".join(re.sub(r"[^a-z0-9]+", " ", n.lower()).split()) for n in v} for k, v in self.match.items()}
        for child, parent in self.part_of.items():
            c = " ".join(re.sub(r"[^a-z0-9]+", " ", child.lower()).split())
            q = " ".join(re.sub(r"[^a-z0-9]+", " ", parent.lower()).split())
            if not any(c in v and q in v for v in names.values()):
                raise ValueError(f"{self.id}: part_of {child!r} -> {parent!r} must name two match names of one material")
        if self.production_driver is not None and self.production_driver not in self.match:
            raise ValueError(f"{self.id}: production_driver {self.production_driver!r} has no match list")
        return self


class Coupling(BaseModel):
    """A declared relationship between process families. Not a number: coefficient stays null without a source."""
    id: str
    from_process: str
    to_process: str
    material: str
    effect: str = Field(min_length=10)
    direction_of_effect: Literal["decreases", "increases"]
    affects: str = Field(min_length=3)
    coefficient: Optional[float] = None
    basis: Literal["OBSERVED", "DERIVED", "ASSUMED"]
    source: Optional[str] = None

    @model_validator(mode="after")
    def _sourced(self):
        if self.coefficient is not None and not self.source:
            raise ValueError(f"coupling {self.id}: a coefficient needs a logged source")
        if self.basis != "ASSUMED" and not self.source:
            raise ValueError(f"coupling {self.id}: basis {self.basis} needs a source")
        return self


class Catalog(BaseModel):
    version: int
    processes: List[Process]
    couplings: List[Coupling] = []

    @model_validator(mode="after")
    def _unique(self):
        ids = [p.id for p in self.processes]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate process id")
        routes = {r.id for p in self.processes for r in p.reuse_routes}
        by_id = {p.id: p for p in self.processes}
        norm = lambda x: " ".join(re.sub(r"[^a-z0-9]+", " ", str(x).lower()).split())
        match_names = {norm(n) for p in self.processes for names in p.match.values() for n in names}
        seen = {}
        for p in self.processes:
            for a in p.family_aliases:
                k = norm(a)
                if k in match_names:
                    raise ValueError(f"{p.id}: family alias {a!r} is already a material match name")
                if k in seen and seen[k] != p.id:
                    raise ValueError(f"family alias {a!r} given for two families ({seen[k]}, {p.id})")
                seen[k] = p.id
        cids = [c.id for c in self.couplings]
        if len(cids) != len(set(cids)):
            raise ValueError("duplicate coupling id")
        for c in self.couplings:
            if c.from_process not in by_id:
                raise ValueError(f"coupling {c.id}: from_process {c.from_process!r} is not a catalogue process")
            if not (c.to_process in by_id or c.to_process in routes or
                    (c.to_process.startswith("boundary:") and len(c.to_process) > len("boundary:"))):
                raise ValueError(f"coupling {c.id}: to_process {c.to_process!r} is not a process, route or boundary:<name>")
            if c.material not in by_id[c.from_process].match:
                raise ValueError(f"coupling {c.id}: material {c.material!r} is not a material of {c.from_process}")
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
