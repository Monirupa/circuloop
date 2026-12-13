"""Insight endpoints (Phase 7 part 6, 5c). No existing endpoint changes.

GET  /api/insights/{upload_id}?family=&severity=&audience=      insights in deterministic order, with stored status
GET  /api/insights/{upload_id}/{insight_id}/why                  full trace: rule, inputs, evidence, lineage, scenario run
POST /api/insights/{upload_id}/{insight_id}/status {status, by}  status open | acknowledged | dismissed, stored under
                                                                 uploads/<id>/insight_status.json (git-ignored)
Errors: 404 unknown upload or insight, 409 mapping not applied, 400 bad parameter or body.
"""
import json
from datetime import datetime, timezone

import verification
from fastapi import APIRouter, Body, HTTPException, Query

from graph.builder import load_canonical_csv
from graph.lineage import flow_lineage
from graph.routes import _load, _reading_flags
from ingest.mapping import check_unit_overrides
from sim.scenarios import list_scenarios

from .engine import RULES, SEVERITY_ORDER, as_json, cache_key, compute_outputs, insights

router = APIRouter()
STATUSES = ("open", "acknowledged", "dismissed")


def _run(upload_id):
    d, _ = _load(upload_id)                                  # 404 / 409 as in step 2f
    facts = load_canonical_csv(d / "canonical.csv")
    mapping = json.loads((d / "mapping.json").read_text(encoding="utf-8")) if (d / "mapping.json").exists() else {}
    report = json.loads((d / "report.json").read_text(encoding="utf-8")) if (d / "report.json").exists() else {}
    ov = report.get("unit_overrides") or [dict(o, rows_affected=0) for o in check_unit_overrides(mapping.get("unit_overrides")).values()]
    scen = [s for s in list_scenarios(d / "scenarios") if s["name"] != "baseline"]
    G, M, out = compute_outputs(facts, scenarios=scen, unit_overrides=ov, reading_flags=_reading_flags(d))
    return d, G, M, out


def _cached_insights(upload_id):
    """Insights computed once per (canonical facts, mapping, report/overrides, scenario set, rule code); the cache lives in
    uploads/<id>/insights_cache.json (git-ignored) and is reused until one of those changes (A2)."""
    d, _ = _load(upload_id)
    parts = [(d / n).read_bytes() if (d / n).exists() else b"" for n in ("canonical.csv", "mapping.json", "report.json")]
    sc = d / "scenarios"
    parts += [f.name.encode() + f.read_bytes() for f in sorted(sc.glob("*.json"))] if sc.exists() else []
    if verification.CONFIRMATIONS.exists():          # team confirmations change evidence status (8B); absent: key as before
        parts += [verification.CONFIRMATIONS.read_bytes()]
    key = cache_key(parts)
    cf = d / "insights_cache.json"
    if cf.exists():
        c = json.loads(cf.read_text(encoding="utf-8"))
        if c.get("key") == key:
            return d, json.loads(c["insights"]), True
    _, G, M, out = _run(upload_id)
    text = as_json(insights(G, M, out))
    cf.write_text(json.dumps({"key": key, "insights": text}), encoding="utf-8")
    return d, json.loads(text), False


def _status(d):
    f = d / "insight_status.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


@router.get("/api/insights/{upload_id}")
def list_insights(upload_id: str, family: str = Query(None), severity: str = Query(None), audience: str = Query(None)):
    if severity is not None and severity not in SEVERITY_ORDER:
        raise HTTPException(400, f"severity must be one of {list(SEVERITY_ORDER)}")
    d, allins, _ = _cached_insights(upload_id)
    sel = [i for i in allins if (family is None or i["family"] == family) and (severity is None or i["severity"] == severity)
           and (audience is None or audience.lower() in i["audience"].lower())]
    st = _status(d)
    items = [{**{k: v for k, v in i.items() if k not in ("source_values", "labels")},
              "status": st.get(i["id"], {}).get("status", "open")} for i in sel]
    return {"upload_id": upload_id, "count": len(items), "insights": items,
            "note": "Advisory only. Audience roles are ASSUMED. No insight states a saving, cost or price."}


def _find(upload_id, insight_id):
    d, allins, _ = _cached_insights(upload_id)
    for i in allins:
        if i["id"] == insight_id:
            from graph.builder import build_network
            return d, build_network(load_canonical_csv(d / "canonical.csv")), None, i
    raise HTTPException(404, f"unknown insight {insight_id!r} for this upload")


@router.get("/api/insights/{upload_id}/{insight_id}/why")
def why(upload_id: str, insight_id: str):
    d, G, out, i = _find(upload_id, insight_id)
    lineage = []
    for e in i["evidence"]:
        if e.get("type") == "fact":
            L = flow_lineage(G, e["fact_id"])
            lineage.append({"fact_id": e["fact_id"], "source_facts": L["source_facts"], "weakest_basis": L["weakest_basis_path"]})
    rule = {k: v for k, v in RULES[i["rule_id"]].items()}
    return {"insight": i, "rule": rule, "inputs": {"source_values": i["source_values"], "labels": i["labels"]},
            "evidence": i["evidence"], "lineage": lineage, "scenario_run": i["scenario_ref"],
            "status": _status(d).get(insight_id, {"status": "open"})}


@router.post("/api/insights/{upload_id}/{insight_id}/status")
def set_status(upload_id: str, insight_id: str, body: dict = Body(...)):
    if not isinstance(body, dict) or body.get("status") not in STATUSES:
        raise HTTPException(400, f"status must be one of {list(STATUSES)}")
    if not isinstance(body.get("by"), str) or not body["by"].strip():
        raise HTTPException(400, "'by' (who sets the status) is required")
    d, _, _, _ = _find(upload_id, insight_id)
    st = _status(d)
    st[insight_id] = {"status": body["status"], "by": body["by"].strip(),
                      "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    (d / "insight_status.json").write_text(json.dumps(st, indent=1), encoding="utf-8")
    return {"upload_id": upload_id, "insight_id": insight_id, **st[insight_id]}
