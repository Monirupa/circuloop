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
    import verification
    facts = []
    for i, r in enumerate(rows, start=1):
        f = {"fact_id": f"r{i}", **r}
        st = verification.fact_status(r.get("note"), r.get("page"))
        if st is not None:                       # team confirmation (8B), only when a record exists
            f["confirmation"] = {"status": st["status"], "by": st["by"], "date": st["date"], "item_id": st["item_id"]}
        facts.append(f)
    return {"upload_id": upload_id, "facts": facts}


@router.get("/api/platform/catalogue")
def catalogue():
    cat = load_catalog()
    fams = [{"id": p.id, "name": p.name, "producing_unit": p.producing_unit, "inputs": list(p.inputs), "outputs": list(p.outputs),
             "data_fields_needed": [f.model_dump(exclude_none=True) for f in p.data_fields_needed],
             "viz": p.viz.model_dump(),   # drawing hints only (Twin view places families that need data)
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


# ------------------------------------------------------------------ 7B helpers (read only, except scenario notes under uploads/)
RESULTS = ROOT / "results"


@router.get("/api/platform/energy-walkforward")
def energy_walkforward():
    """Walk-forward energy results (UCI DAEWOO Steel, Korea; a different plant from the slag data)."""
    with open(RESULTS / "energy_walkforward.csv", newline="", encoding="utf-8") as fh:
        rows = [{**r, **{k: float(r[k]) for k in ("mae", "rmse", "r2")}, "fold": int(r["fold"]), "n_test": int(r["n_test"])}
                for r in csv.DictReader(fh)]
    keep = ("ordering", "fold", "train_rows", "test_rows", "train_period", "test_period", "threshold_kwh", "flag_rate", "flags")
    folds = [{k: f.get(k) for k in keep} for f in json.loads((RESULTS / "energy_walkforward_folds.json").read_text(encoding="utf-8"))]
    rates = [100 * f["flag_rate"] for f in folds if f["ordering"] == "A" and f.get("flag_rate") is not None]
    out = {"data": "UCI Steel Industry Energy Consumption (DAEWOO Steel, Korea, CC BY 4.0); a different plant from the slag data",
           "rows": rows, "folds": folds,
           "flag_rate_pct_range_A": [min(rates), max(rates)] if rates else None,
           "flag_rule": "a reading is flagged when |actual - forecast| > 2 x the fold model's inner-validation MAE; no labels exist, "
                        "so no detection rate is claimed. Raw flags are not alerts.",
           "source": "results/energy_walkforward.csv, results/energy_walkforward_folds.json"}
    try:
        import forecast.explain as E
        s = E._setup()
        out["shap_test_block"] = [int(s["a"]), int(s["b"]) - 1]
        out["global_importance"] = E.global_importance()
    except Exception as e:   # the model files are git-ignored; say so rather than fail
        out["shap_test_block"], out["global_importance"], out["shap_unavailable"] = None, None, str(e)
    return out


def _limitations():
    text = (ROOT / "RESEARCH_NOTES.md").read_text(encoding="utf-8")
    i = text.find("## 7. Limitations")
    if i < 0:
        return []
    j = text.find("\n## ", i + 5)
    items = []
    for line in text[i:j].splitlines()[1:]:
        if line.startswith("- "):
            items.append(line[2:].strip())
        elif line.startswith("  ") and items:
            items[-1] += " " + line.strip()
    return items


@router.get("/api/platform/validation-summary")
def validation_summary():
    c = json.loads((RESULTS / "consistency_evaluation.json").read_text(encoding="utf-8"))
    return {"consistency": {k: c.get(k) for k in ("generated_at", "tolerance_pct", "rows_total", "rows_flagged_on_clean_data",
                                                   "definitions", "limitations", "summary")},
            "limitations": _limitations(),
            "sources": ["results/consistency_evaluation.json", "RESEARCH_NOTES.md section 7 (Limitations)"]}


@router.get("/api/platform/eval-questions")
def eval_questions():
    q = json.loads((ROOT / "scripts" / "assistant_eval_questions.json").read_text(encoding="utf-8"))
    return {"questions": [{"id": x["id"], "kind": x["kind"], "q": x["q"]} for x in q["questions"]],
            "source": "scripts/assistant_eval_questions.json (committed before any evaluation run)"}


@router.post("/api/platform/uploads/{upload_id}/scenario-notes")
def scenario_notes(upload_id: str, body: dict):
    """Who entered a scenario's coefficients and why, in uploads/<id>/scenario_notes/<name>.json. The scenario API is unchanged."""
    import re
    from datetime import datetime, timezone
    try:
        d = _dir(upload_id)
    except UploadError as e:
        raise HTTPException(404, str(e))
    name, by = body.get("scenario"), body.get("by")
    if not isinstance(name, str) or not re.match(r"^[A-Za-z0-9_-]{1,40}$", name):
        raise HTTPException(400, "scenario must be a saved scenario name (letters, digits, _ and -, at most 40)")
    if not isinstance(by, str) or not by.strip():
        raise HTTPException(400, "'by' (who entered the coefficients) is required")
    note = body.get("note") or ""
    if not isinstance(note, str) or len(note) > 500:
        raise HTTPException(400, "note must be text of at most 500 characters")
    rec = {"scenario": name, "by": by.strip(), "note": note, "coefficients": body.get("coefficients") or {},
           "basis": "ASSUMED", "label": "user-entered, ASSUMED", "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    # own folder: app/sim reads every *.json in uploads/<id>/scenarios/ as a scenario, so notes must not live there
    (d / "scenario_notes").mkdir(exist_ok=True)
    (d / "scenario_notes" / f"{name}.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return rec


async def platform_no_cache(request, call_next):
    """HTTP middleware: the dashboard's own files are revalidated on every load (Cache-Control: no-cache), so staff
    never run a stale page after an update. Applies only to /platform, /static/platform/ and /static/twin/ (the old twin
    address, which now forwards to the Twin view); nothing else changes."""
    response = await call_next(request)
    p = request.url.path
    if p == "/platform" or p.startswith("/static/platform/") or p.startswith("/static/twin/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@router.get("/api/platform/uploads/{upload_id}/series-history")
def series_history(upload_id: str, series: str = None):
    """The points of one forecastable series, from the same builder the forecast uses (app/forecast/generic.py)."""
    from forecast.generic import _series
    from graph.routes import _load
    if not series:
        raise HTTPException(400, "give ?series=<id>; see /api/forecast/{upload_id}/series")
    _, G = _load(upload_id)
    S = _series(G)
    if series not in S:
        raise HTTPException(404, f"unknown series {series!r}")
    v = S[series]
    return {"upload_id": upload_id, "series": series, "kind": v["kind"], "unit": v["unit"], "version_set": v["version_set"],
            "points": [{"period": p, "value": float(x)} for p, x in v["points"]],
            "source": "app/forecast/generic.py _series (the forecast's own input)"}


@router.get("/api/platform/health")
def platform_health():
    """Status, version and mode for deployment checks; no secrets and no paths (GET /api/health is unchanged)."""
    import hosting
    return hosting.health_info()
