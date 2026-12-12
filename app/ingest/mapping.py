"""Column mapping: rule-based suggestion from header names, and applying a confirmed mapping.

No LLM is called. The suggestion only proposes; the user confirms or edits it (POST /api/upload/{id}/mapping).
A mapping has one entry per canonical field: {"column": <upload column or null>, "constant": <value or null>}.

Missing provenance: if no source_doc is given for a row, it becomes source_doc="user upload" and basis="ASSUMED",
and the row is listed in the quality report. A row claiming OBSERVED or DERIVED without a source_doc is
downgraded to ASSUMED and listed as such.

Unit overrides (optional, decided by a person): {"unit_overrides": {"<unit as printed>": {"to": "<accepted unit>",
"assumption": "<why>", "confirmed_by": "<name>"}}}. Without an override an ambiguous unit (e.g. "Tons") is rejected as
before. With one, the matching rows are read in the stated unit, their basis stays as printed, and their note says
"unit assumed (UNVERIFIED)". confirmed_by is required. The override is stored with the upload and shown in the report.
"""
import re

from pydantic import ValidationError

from .schema import COLUMNS, RawFact, UnitError, normalise, unit_key, UNIT_TABLE

USER_UPLOAD = "user upload"

# canonical field -> header words that suggest it (compared after normalising: lower case, punctuation -> space)
SYNONYMS = {
    "period": ["period", "year", "fy", "financial year", "fiscal year", "month", "date", "reporting period"],
    "process_id": ["process", "process id", "process unit", "plant unit", "department", "shop", "area", "facility", "source unit"],
    "material": ["material", "stream", "item", "product", "waste", "by product", "byproduct", "name of waste", "commodity"],
    "direction": ["direction", "flow direction", "in out", "inout", "flow type", "movement"],
    "quantity": ["quantity", "qty", "amount", "value", "total quantity", "mass", "volume", "energy", "tonnage"],
    "unit": ["unit", "units", "uom", "unit of measure", "unit of measurement", "measure"],
    "basis": ["basis", "data basis", "evidence", "data quality"],
    "source_doc": ["source", "source doc", "source document", "document", "reference", "ref", "doc"],
    "page": ["page", "pg", "page no", "page number", "pp"],
    "note": ["note", "notes", "remark", "remarks", "comment", "comments"],
}


def _norm(h):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", str(h).lower()).split())


def _unit_in_header(h):
    """'Quantity (kt)' -> 'kt' if the bracketed text is an accepted unit."""
    m = re.search(r"[\(\[]\s*([^()\[\]]+?)\s*[\)\]]", str(h))
    if m and unit_key(m.group(1)) in UNIT_TABLE:
        return m.group(1)
    return None


def suggest_mapping(columns):
    """Return {"fields": {field: {column, constant, confidence, reason}}, "unmapped_columns": [...]}"""
    norm = {c: _norm(re.sub(r"[\(\[].*?[\)\]]", " ", str(c))) for c in columns}
    used, fields = set(), {}
    for field in COLUMNS:
        best = None
        for c in columns:
            if c in used:
                continue
            n = norm[c]
            if n == field.replace("_", " ") or n == field:
                best = (c, "exact", f"header '{c}' equals the field name"); break
            if n in SYNONYMS[field]:
                best = best or (c, "synonym", f"header '{c}' is a known name for {field}")
        if best is None and field != "unit":
            for c in columns:     # partial: a synonym appears as a whole word inside the header
                if c not in used and any(re.search(rf"\b{re.escape(s)}\b", norm[c]) for s in SYNONYMS[field] if len(s) > 2):
                    best = (c, "partial", f"header '{c}' contains a known name for {field}"); break
        if best:
            used.add(best[0])
            fields[field] = {"column": best[0], "constant": None, "confidence": best[1], "reason": best[2]}
        else:
            fields[field] = {"column": None, "constant": None, "confidence": "none", "reason": "no matching header"}
    # a unit written in the quantity header, e.g. "Quantity (kt)", fills the unit if no unit column was found
    qcol = fields["quantity"]["column"]
    if fields["unit"]["column"] is None and qcol is not None and _unit_in_header(qcol):
        u = _unit_in_header(qcol)
        fields["unit"] = {"column": None, "constant": u, "confidence": "unit-in-header", "reason": f"unit '{u}' read from header '{qcol}'"}
    return {"fields": fields, "unmapped_columns": [c for c in columns if c not in used]}


def _value(row, spec):
    if spec.get("column") is not None:
        v = row.get(spec["column"])
        return None if v is None or (isinstance(v, str) and v.strip() == "") else v
    return spec.get("constant")


def _quantity(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "")          # accepts Indian digit grouping, e.g. 43,51,309
    if s in ("", "-", "--", "na", "n/a"):
        return None
    return float(s)


def check_unit_overrides(ov):
    """Validate unit overrides; returns {unit_key(printed): {printed, to, assumption, confirmed_by}}. ValueError if bad."""
    if ov in (None, {}):
        return {}
    if not isinstance(ov, dict):
        raise ValueError("unit_overrides must be an object {printed unit: {to, assumption, confirmed_by}}")
    out = {}
    for printed, spec in ov.items():
        if not isinstance(spec, dict):
            raise ValueError(f"unit override for {printed!r} must be an object {{to, assumption, confirmed_by}}")
        extra = set(spec) - {"to", "assumption", "confirmed_by"}
        if extra:
            raise ValueError(f"unit override for {printed!r}: unknown keys {sorted(extra)}")
        for k in ("to", "assumption", "confirmed_by"):
            if not isinstance(spec.get(k), str) or not spec[k].strip():
                raise ValueError(f"unit override for {printed!r}: '{k}' is required (a non-empty text)")
        try:
            normalise(1.0, spec["to"])
        except UnitError as e:
            raise ValueError(f"unit override for {printed!r}: target {e}")
        key = unit_key(printed)
        if key in out:
            raise ValueError(f"unit override for {printed!r} given twice")
        out[key] = {"printed": printed, "to": spec["to"].strip(), "assumption": spec["assumption"].strip(),
                    "confirmed_by": spec["confirmed_by"].strip()}
    return out


def apply_mapping(rows, mapping, override_log=None):
    """rows: list of dicts (upload rows). mapping: {"fields": {...}} or {field: spec}.
    Returns (facts, rejected, assumed): canonical facts; rejected rows with reasons; rows given basis ASSUMED
    because provenance was missing."""
    overrides = check_unit_overrides(mapping.get("unit_overrides"))
    fields = {k: v for k, v in mapping.get("fields", mapping).items() if k != "unit_overrides"}
    missing = [f for f in ("period", "process_id", "material", "direction", "quantity", "unit")
               if not fields.get(f) or (fields[f].get("column") is None and fields[f].get("constant") in (None, ""))]
    if missing:
        raise ValueError(f"mapping incomplete: no column or constant for {missing}")
    facts, rejected, assumed = [], [], []
    for i, row in enumerate(rows, start=2):        # line 1 is the header
        rec = {f: _value(row, fields.get(f, {})) for f in COLUMNS}
        try:
            rec["quantity"] = _quantity(rec["quantity"])
        except ValueError:
            rejected.append({"line": i, "reason": f"quantity {rec['quantity']!r} is not a number"}); continue
        if rec["quantity"] is None:
            rejected.append({"line": i, "reason": "quantity is empty"}); continue
        why = None
        if not rec.get("source_doc"):
            why = "no source_doc"
            rec["source_doc"], rec["basis"] = USER_UPLOAD, "ASSUMED"
        elif rec.get("basis") in (None, ""):
            why = "no basis"
            rec["basis"] = "ASSUMED"
        elif rec["source_doc"] == USER_UPLOAD and str(rec["basis"]).upper() != "ASSUMED":
            why = f"basis {rec['basis']} without a source document"
            rec["basis"] = "ASSUMED"
        ov = overrides.get(unit_key(rec["unit"])) if rec.get("unit") not in (None, "") else None
        if ov:
            msg = (f"unit assumed (UNVERIFIED): printed '{rec['unit']}' read as '{ov['to']}' ({ov['assumption']}); "
                   f"confirmed by {ov['confirmed_by']}")
            rec["unit"] = ov["to"]
            rec["note"] = f"{rec['note']}; {msg}" if rec.get("note") else msg
            if override_log is not None:
                override_log.append({"line": i, "printed": ov["printed"]})
        try:
            fact = RawFact(**rec).to_fact()
        except UnitError as e:
            rejected.append({"line": i, "reason": str(e)}); continue
        except ValidationError as e:
            rejected.append({"line": i, "reason": "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())}); continue
        if why:
            assumed.append({"line": i, "reason": why + " -> basis ASSUMED, source_doc 'user upload'"})
        facts.append(fact)
    return facts, rejected, assumed
