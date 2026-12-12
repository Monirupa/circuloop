"""Read-only tools for the assistant (B2). Each wraps an existing platform function by import (no HTTP to itself, no
re-implemented logic) and returns JSON with a result_id and basis labels. run_scenario works in memory only: it never
saves a scenario. Errors come back as {"error": ...} so the model sees them as data."""
import hashlib
import json

from fastapi import HTTPException

from graph.balance import stream_balance
from graph.coverage import network_coverage
from graph.lineage import flow_lineage
from graph.routes import _load, _reading_flags
from ingest.store import UPLOADS

TOOLS = {}


def tool(name, description, props, required=()):
    def deco(fn):
        TOOLS[name] = {"fn": fn, "spec": {"name": name, "description": description,
                                          "input_schema": {"type": "object", "properties": props, "required": list(required),
                                                           "additionalProperties": False}}}
        return fn
    return deco


UP = {"upload_id": {"type": "string", "description": "16-hex upload id"}}


def _rid(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:10]


@tool("list_uploads", "List uploads on this server with file name and whether a mapping was applied.", {})
def list_uploads():
    out = []
    for d in sorted(UPLOADS.glob("*")):
        m = d / "meta.json"
        if d.is_dir() and m.exists():
            meta = json.loads(m.read_text(encoding="utf-8"))
            out.append({"upload_id": d.name, "file": meta.get("filename"), "mapped": (d / "canonical.csv").exists()})
    return {"result_id": "uploads", "basis": "DERIVED", "uploads": out}


@tool("get_coverage", "Per catalogue family: complete / partial / none, fields present and missing, periods, weakest basis.", UP, ["upload_id"])
def get_coverage(upload_id):
    _, G = _load(upload_id)
    return {"result_id": f"coverage:{upload_id}", "basis": "DERIVED", "families": network_coverage(G, mark_nodes=False),
            "unclassified": G.graph.get("unclassified", [])}


@tool("get_quality_report", "The upload's quality report: rows accepted and rejected, violations, unit overrides.", UP, ["upload_id"])
def get_quality_report(upload_id):
    d, _ = _load(upload_id)
    rep = json.loads((d / "report.json").read_text(encoding="utf-8"))
    keep = {k: rep.get(k) for k in ("rows_in_upload", "facts_accepted", "rows_rejected", "basis_counts", "violations_by_validator",
                                    "balance_flagged", "unit_overrides")}
    keep["violations"] = rep.get("violations", [])[:20]
    return {"result_id": f"quality:{upload_id}", "basis": "DERIVED", **keep}


@tool("get_balance", "Stream balance rows (produced vs destinations, both readings where they apply), optionally filtered.",
      {**UP, "material": {"type": "string"}, "period": {"type": "string"}}, ["upload_id"])
def get_balance(upload_id, material=None, period=None):
    d, G = _load(upload_id)
    rows = []
    for r in stream_balance(G, _reading_flags(d)):
        if (material and material.lower() not in r["material"].lower()) or (period and r["period"] != period):
            continue
        facts = [{"fact_id": f["fact_id"], "page": f.get("page"), "basis": f["basis"]} for v in r["facts"].values() for f in v]
        rows.append({"result_id": f"balance:{r['source_doc']}|{r['period']}|{r['material']}",
                     **{k: v for k, v in r.items() if k != "facts"}, "facts": facts})
    return {"result_id": f"balance:{upload_id}", "basis": "DERIVED", "rows": rows}


@tool("get_lineage", "Lineage of one flow (fact id such as r23): source facts and weakest basis.",
      {**UP, "flow": {"type": "string"}}, ["upload_id", "flow"])
def get_lineage(upload_id, flow):
    _, G = _load(upload_id)
    L = flow_lineage(G, flow)
    return {"result_id": f"lineage:{flow}", "basis": L["weakest_basis_path"],
            "path": [{k: p[k] for k in ("fact_id", "relation", "material", "quantity", "unit", "period", "basis", "source_doc", "page")}
                     for p in L["path"]]}


@tool("get_insights", "Insights for the upload (cached), optionally by severity: id, title, statement, severity, status.",
      {**UP, "severity": {"type": "string", "enum": ["action", "review", "info"]}}, ["upload_id"])
def get_insights(upload_id, severity=None):
    from insights.routes import list_insights
    r = list_insights(upload_id, None, severity, None)
    return {"result_id": f"insights:{upload_id}", "basis": "DERIVED",
            "insights": [{k: i[k] for k in ("id", "rule_id", "title", "statement", "severity", "status", "weakest_basis", "family")}
                         for i in r["insights"]]}


@tool("explain_insight", "Full trace of one insight: rule, inputs, evidence, lineage.", {**UP, "insight_id": {"type": "string"}},
      ["upload_id", "insight_id"])
def explain_insight(upload_id, insight_id):
    from insights.routes import why
    w = why(upload_id, insight_id)
    return {"result_id": insight_id, "basis": w["insight"]["weakest_basis"], "statement": w["insight"]["statement"],
            "rule": {"rule_id": w["rule"]["rule_id"], "basis_for_rule": w["rule"]["basis_for_rule"]},
            "evidence": w["evidence"], "assumptions": w["insight"]["assumptions"], "not_claimed": w["insight"]["not_claimed"]}


@tool("list_scenarios", "Saved scenarios and the levers enabled or disabled for this upload.", UP, ["upload_id"])
def list_scenarios(upload_id):
    from sim.routes import scenarios
    s = scenarios(upload_id)
    return {"result_id": f"scenarios:{upload_id}", "basis": "ASSUMED", "scenarios": s["scenarios"],
            "levers": [{k: l.get(k) for k in ("lever", "enabled", "reason", "range")} for l in s["levers"]]}


def _scenario_summary(upload_id, sc):
    from sim.routes import _model
    from sim.scenarios import run_scenario as run
    _, _, M = _model(upload_id)
    res = run(M, sc)
    r0 = res["results"][0]
    diffs = [d for d in r0["differences"] if d["quantity"].startswith("flow to") and abs(d["difference"]["median"]) > 0][:12]
    return {"result_id": f"scenario:{sc.get('name')}:{_rid(upload_id, sc)}", "basis": "ASSUMED", "label": res["label"],
            "version_set": r0["version_set"], "distribution": r0["distribution"], "differences_t": diffs,
            "couplings": [{k: c.get(k) for k in ("coupling", "status", "handling", "text")} for c in r0["couplings"] if c["status"] == "fired"]}


@tool("run_scenario", "Run a scenario IN MEMORY (never saved): {name, levers, coefficients}; returns ASSUMED differences.",
      {**UP, "scenario": {"type": "object"}}, ["upload_id", "scenario"])
def run_scenario(upload_id, scenario):
    return _scenario_summary(upload_id, scenario)


@tool("get_scenario_diff", "Differences of a saved scenario (by name) against the baseline, in memory.",
      {**UP, "name": {"type": "string"}}, ["upload_id", "name"])
def get_scenario_diff(upload_id, name):
    from sim.scenarios import list_scenarios as ls
    d, _ = _load(upload_id)
    sc = next((s for s in ls(d / "scenarios") if s["name"] == name), None)
    if sc is None:
        return {"error": f"no saved scenario named {name!r}"}
    return _scenario_summary(upload_id, sc)


@tool("list_forecast_series", "Series of the upload that can be forecast, with their lengths.", UP, ["upload_id"])
def list_forecast_series(upload_id):
    from forecast.routes import forecast_series
    return {"result_id": f"series:{upload_id}", "basis": "DERIVED", "series": forecast_series(upload_id)["series"]}


@tool("get_forecast", "Forecast of one series (id from list_forecast_series): value, 90 % interval, method; ASSUMED.",
      {**UP, "series": {"type": "string"}}, ["upload_id", "series"])
def get_forecast(upload_id, series):
    from forecast.routes import forecast_upload
    f = forecast_upload(upload_id, series)
    return {"result_id": f"forecast:{series}", "basis": "ASSUMED", **{k: f.get(k) for k in (
        "series", "forecast", "forecast_raw", "display_note", "interval_90", "method", "length", "last_value", "too_short_to_trust", "unit")}}


@tool("get_validation_summary", "Held-out validation of the routing model: MAPE per stream against baselines.", UP, ["upload_id"])
def get_validation_summary(upload_id):
    from sim.routes import validation
    v = validation(upload_id)
    rows = [{k: s.get(k) for k in ("version_set", "variant", "stream", "measure", "normal_mape", "b1_mape", "b2_mape", "b3_mape")}
            for s in v["summary"] if s["measure"] == "all routes"]
    return {"result_id": f"validation:{upload_id}", "basis": "DERIVED", "status": v["status"], "summary": rows, "reading": v["reading"]}


@tool("get_model_parts", "3D viewer parts manifest and the parts this upload needs or misses.", UP, ["upload_id"])
def get_model_parts(upload_id):
    from sim.routes import model_parts
    m = model_parts(upload_id)
    return {"result_id": f"parts:{upload_id}", "basis": "DERIVED", "required": m["required_model_parts"], "missing": m["missing_model_parts"]}


@tool("get_pathways", "Documented external pathways for a stream of the upload, grouped by evidence class (advisory; no prices, "
      "no ranking; leads are marked UNVERIFIED_LEAD).", {**UP, "stream": {"type": "string"}}, ["upload_id", "stream"])
def get_pathways(upload_id, stream):
    from matching.engine import match
    _, G = _load(upload_id)
    r = match(G, stream)
    return {"result_id": f"pathways:{stream}", "basis": "OBSERVED (documents; quotes await the team's visual check)",
            "material_classes": r["material_classes"], "disclaimer": r["disclaimer"],
            "tiers": [{"evidence_class": t["evidence_class"], "pathways": [
                {"pathway_id": p["pathway_id"], "company": p["company"], "pathway": p["pathway"],
                 "criteria": {c["criterion"]: c["status"] for c in p["criteria"]}, "explanation": p["explanation"]}
                for p in t["pathways"]]} for t in r["tiers"]]}


@tool("propose_action", "PROPOSE (never perform) a state change for a person to confirm: insight_status, save_scenario, "
      "apply_mapping or unit_override. Returns a proposal id.",
      {**UP, "action": {"type": "string", "enum": ["insight_status", "save_scenario", "apply_mapping", "unit_override"]},
       "payload": {"type": "object"}}, ["upload_id", "action", "payload"])
def propose_action(upload_id, action, payload):
    from .store import new_proposal
    p = new_proposal(upload_id, action, payload)
    return {"result_id": f"proposal:{p['id']}", "basis": "ASSUMED", "proposal": p,
            "note": "Not performed. A person must confirm it through POST /api/assistant/proposals/{id}/confirm."}


def call(name, args):
    """Run one tool; platform errors are returned as data."""
    t = TOOLS.get(name)
    if t is None:
        return {"error": f"unknown tool {name!r}"}
    try:
        return t["fn"](**(args or {}))
    except HTTPException as e:
        return {"error": f"{e.status_code}: {e.detail}"}
    except (KeyError, ValueError, TypeError) as e:
        return {"error": str(e)}
