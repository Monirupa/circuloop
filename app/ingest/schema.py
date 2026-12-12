"""Canonical long-format schema for uploaded factory data (one row per fact).

Columns: period, process_id, material, direction (in / out / stock), quantity, unit, basis
(OBSERVED / DERIVED / ASSUMED), source_doc, page, note.

Quantities are normalised to one of four canonical units: t (mass), MWh (electrical energy), GJ (heat / fuel
energy) and m3 (volume). The conversion table below is the only source of conversions. A unit not in it is
REJECTED, never guessed. Mass, electricity, heat and volume are never converted into one another (that would need
a density or calorific value, which is a modelling choice, not a unit change).
"""
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

CANONICAL_UNITS = ("t", "MWh", "GJ", "m3")

# accepted spelling (lower case, spaces removed) -> (canonical unit, factor to multiply by)
UNIT_TABLE = {
    # mass -> t
    "t": ("t", 1.0), "tonne": ("t", 1.0), "tonnes": ("t", 1.0), "metricton": ("t", 1.0), "metrictons": ("t", 1.0),
    "metrictonne": ("t", 1.0), "metrictonnes": ("t", 1.0),
    "kg": ("t", 0.001), "kgs": ("t", 0.001), "kilogram": ("t", 0.001), "kilograms": ("t", 0.001),
    "kt": ("t", 1e3), "thousandtonnes": ("t", 1e3), "'000t": ("t", 1e3),
    "lakht": ("t", 1e5), "lakhtonnes": ("t", 1e5),
    "milliontonnes": ("t", 1e6),
    # electrical energy -> MWh
    "mwh": ("MWh", 1.0), "kwh": ("MWh", 0.001), "gwh": ("MWh", 1e3),
    # heat / fuel energy -> GJ
    "gj": ("GJ", 1.0), "mj": ("GJ", 0.001), "tj": ("GJ", 1e3),
    # volume -> m3
    "m3": ("m3", 1.0), "m^3": ("m3", 1.0), "cum": ("m3", 1.0), "cubicmetre": ("m3", 1.0), "cubicmetres": ("m3", 1.0),
    "cubicmeter": ("m3", 1.0), "cubicmeters": ("m3", 1.0),
    "l": ("m3", 0.001), "litre": ("m3", 0.001), "litres": ("m3", 0.001), "liter": ("m3", 0.001), "liters": ("m3", 0.001),
    "kl": ("m3", 1.0), "kilolitre": ("m3", 1.0), "kilolitres": ("m3", 1.0), "ml(megalitre)": ("m3", 1e3), "megalitre": ("m3", 1e3),
}

# spellings rejected with a specific reason (they look like units but cannot be converted without a guess)
AMBIGUOUS_UNITS = {
    "ton": "'ton' is ambiguous (metric tonne or short ton); write 't' or 'tonne'",
    "tons": "'tons' is ambiguous (metric tonnes or short tons); write 't' or 'tonnes'",
    "mt": "'MT' is ambiguous (metric tonne or million tonnes); write 't' or 'million tonnes'",
    "nm3": "'Nm3' (gas at normal conditions) needs stated conditions or a calorific value; convert to m3 or GJ first",
    "scm": "'SCM' (standard cubic metre) needs stated conditions; convert to m3 or GJ first",
    "ml": "'ML' is ambiguous (millilitre or megalitre); write 'L', 'kL' or 'megalitre'",
    "mtonnes": "'Mtonnes' is ambiguous (metric tonnes or million tonnes); write 't' or 'million tonnes'",
    "%": "a percentage is not a quantity; give the quantity and its unit",
}


class UnitError(ValueError):
    pass


def unit_key(u: str) -> str:
    return "".join(str(u).split()).lower().replace("³", "3")


def normalise(quantity: float, unit: str):
    """Return (quantity in canonical unit, canonical unit, factor). Raises UnitError for unknown units."""
    k = unit_key(unit)
    if k in AMBIGUOUS_UNITS:
        raise UnitError(f"unit {unit!r} rejected: {AMBIGUOUS_UNITS[k]}")
    if k not in UNIT_TABLE:
        raise UnitError(f"unit {unit!r} rejected: not in the conversion table (accepted: see app/ingest/schema.py UNIT_TABLE)")
    canon, factor = UNIT_TABLE[k]
    return quantity * factor, canon, factor


Direction = Literal["in", "out", "stock"]
Basis = Literal["OBSERVED", "DERIVED", "ASSUMED"]


class RawFact(BaseModel):
    """A fact as uploaded, before unit normalisation. Quantity must not be negative."""
    model_config = ConfigDict(str_strip_whitespace=True)
    period: str = Field(min_length=1)
    process_id: str = Field(min_length=1)
    material: str = Field(min_length=1)
    direction: Direction
    quantity: float = Field(ge=0)
    unit: str = Field(min_length=1)
    basis: Basis
    source_doc: str = Field(min_length=1)
    page: Optional[str] = None
    note: Optional[str] = None

    @field_validator("direction", mode="before")
    @classmethod
    def _dir(cls, v):
        return str(v).strip().lower() if v is not None else v

    @field_validator("basis", mode="before")
    @classmethod
    def _basis(cls, v):
        return str(v).strip().upper() if v is not None else v

    @field_validator("page", "note", mode="before")
    @classmethod
    def _opt(cls, v):
        if v is None:
            return None
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        s = str(v).strip()
        return s or None

    def to_fact(self) -> "Fact":
        q, canon, factor = normalise(self.quantity, self.unit)
        note = self.note
        if factor != 1.0:                      # a spelling change alone ("tonnes" -> "t") is not noted
            conv = f"converted from {self.quantity:.15g} {self.unit} (x{factor:g})"   # full precision: the note quotes the upload
            note = f"{note}; {conv}" if note else conv
        return Fact(period=self.period, process_id=self.process_id, material=self.material, direction=self.direction,
                    quantity=q, unit=canon, basis=self.basis, source_doc=self.source_doc, page=self.page, note=note)


class Fact(BaseModel):
    """A canonical fact: quantity in t, MWh, GJ or m3."""
    period: str = Field(min_length=1)
    process_id: str = Field(min_length=1)
    material: str = Field(min_length=1)
    direction: Direction
    quantity: float = Field(ge=0)
    unit: Literal["t", "MWh", "GJ", "m3"]
    basis: Basis
    source_doc: str = Field(min_length=1)
    page: Optional[str] = None
    note: Optional[str] = None


COLUMNS = list(Fact.model_fields)
