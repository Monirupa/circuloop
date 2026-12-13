"""Read-only helper endpoints for the /platform dashboard (Phase 7A). No existing endpoint changes.

GET  /api/platform/uploads           uploads on disk (id, file name, time, mapped, SYNTHETIC flag) and the sample names
POST /api/platform/samples/{name}    make a new upload from data/samples/<name>.csv with its suggested mapping applied
GET  /api/platform/uploads/{id}      stored meta, suggested mapping, applied mapping and quality report of one upload
GET  /api/platform/uploads/{id}/facts  canonical facts with fact_id (r1, r2, ... as app/graph/builder.py numbers them) and notes
GET  /api/platform/catalogue         catalogue families, reuse routes and declared couplings (text as app/sim/scenarios.py)
GET  /api/platform/units             ambiguous-unit messages and the short-ton statement, shown before a person confirms

An upload is SYNTHETIC when any canonical fact's source_doc or note contains the word "SYNTHETIC".
"""
import csv
import json

from fastapi import APIRouter, HTTPException

from catalog import load_catalog
from ingest.quality import SHORT_TON_T
from ingest.schema import AMBIGUOUS_UNITS, CANONICAL_UNITS
from ingest.store import ROOT, UPLOADS, UploadError, _dir, apply_upload_mapping, save_upload

router = APIRouter()
SAMPLES = ROOT / "data" / "samples"


def _sample_names():
    return sorted(p.stem for p in SAMPLES.glob("*.csv"))


def _synthetic(d):
    f = d / "canonical.csv"
    if not f.exists():
        return None
    with open(f, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if "SYNTHETIC" in f"{r.get('source_doc') or ''} {r.get('note') or ''}":
                return True
    return False


def _summary(d):
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    return {"id": meta.get("id", d.name), "filename": meta.get("filename"), "uploaded_at": meta.get("uploaded_at"),
            "rows": meta.get("rows"), "mapped": (d / "canonical.csv").exists(), "synthetic": _synthetic(d)}


@router.get("/api/platform/uploads")
def list_uploads():
    ups = []
    if UPLOADS.exists():
        for d in sorted(UPLOADS.iterdir()):
            if d.is_dir() and (d / "meta.json").exists():
                try:
                    ups.append(_summary(d))
                except (OSError, ValueError):
                    continue
    ups.sort(key=lambda u: (u["uploaded_at"] or "", u["id"]), reverse=True)
    return {"uploads": ups, "samples": _sample_names()}


@router.post("/api/platform/samples/{name}")
def load_sample(name: str):
    if name not in _sample_names():
        raise HTTPException(404, f"unknown sample {name!r}")
    try:
        m = save_upload(f"{name}.csv", (SAMPLES / f"{name}.csv").read_bytes())
        r = apply_upload_mapping(m["id"], m["suggested_mapping"])
    except (UploadError, ValueError) as e:
        raise HTTPException(400, str(e))
    return {"id": m["id"], "sample": name, "facts": r["facts"], **_summary(_dir(m["id"]))}


@router.get("/api/platform/uploads/{upload_id}")
def upload_detail(upload_id: str):
    try:
        d = _dir(upload_id)
    except UploadError as e:
        raise HTTPException(404, str(e))
    if not (d / "meta.json").exists():
        raise HTTPException(404, f"unknown upload {upload_id!r}")

    def rd(n):
        f = d / n
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    return {**_summary(d), "meta": rd("meta.json"), "suggested_mapping": rd("suggested_mapping.json"),
            "mapping": rd("mapping.json"), "report": rd("report.json")}


@router.get("/api/platform/uploads/{upload_id}/facts")
def upload_facts(upload_id: str):
    try:
        d = _dir(upload_id)
    except UploadError as e:
        raise HTTPException(404, str(e))
    f = d / "canonical.csv"
    if not f.exists():
        raise HTTPException(409, "mapping not applied yet: POST /api/upload/{id}/mapping first")
    with open(f, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    # fact ids follow the numbering in app/graph/builder.py: r<row number, starting at 1>
    return {"upload_id": upload_id, "facts": [{"fact_id": f"r{i}", **r} for i, r in enumerate(rows, start=1)]}


@router.get("/api/platform/catalogue")
def catalogue():
    cat = load_catalog()
    fams = [{"id": p.id, "name": p.name, "producing_unit": p.producing_unit, "inputs": list(p.inputs), "outputs": list(p.outputs),
             "data_fields_needed": [f.model_dump(exclude_none=True) for f in p.data_fields_needed],
             "reuse_routes": [{"id": r.id, "name": r.name, "destination": r.destination, "basis": r.basis, "source": r.source}
                              for r in p.reuse_routes]} for p in cat.processes]
    cps = []
    for c in cat.couplings:
        d = c.model_dump(exclude={"viz"})
        d["text"] = (f"effect: {c.direction_of_effect} {c.affects}, not quantified" if c.coefficient is None
                     else f"effect: {c.direction_of_effect} {c.affects}, declared coefficient {c.coefficient:g}")
        cps.append(d)
    return {"families": fams, "couplings": cps,
            "note": "Catalogue entries are typical practice, not plant facts; routes and couplings without a source are ASSUMED."}


@router.get("/api/platform/units")
def units():
    pct = 100 * (1 - SHORT_TON_T)
    return {"ambiguous": AMBIGUOUS_UNITS, "canonical_units": list(CANONICAL_UNITS), "short_ton_t": SHORT_TON_T,
            "short_ton_statement": (f"1 US short ton = {SHORT_TON_T} t (exact by definition). If the printed unit meant short "
                                    f"tons, every affected value read as tonnes would be {pct:.2f} % too high (roughly 10 percent).")}
