"""Insight engine (Phase 7 part 6). Rules fixed in RESEARCH_NOTES 5a; rule texts in app/insights/rules.yaml.

compute_outputs(facts, ...) gathers the platform outputs (coverage, balances, stocks, validation, forecasts, scenario
runs, unit overrides, anomaly runs, unclassified names). insights(outputs) applies the rules and returns evidence-labelled
insights. Every number in a statement is a formatted source value stored in source_values with its path in the outputs,
so a test can resolve it again. No money, cost or savings figure is produced. Scenario outputs are ASSUMED.
"""
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import verification
import yaml

from catalog import load_catalog
from consistency import TOLERANCE_PCT, weakest_basis
from forecast.generic import TOO_SHORT, _series, forecast, list_series
from graph.balance import stream_balance
from graph.builder import build_network
from graph.coverage import network_coverage
from ingest.quality import SHORT_TON_T
from sim.engine import SIM, build_model, natural_key, opening_stock, stock_series
from sim.scenarios import run_scenario
from sim.validate import summarise, validate_model

ROOT = Path(__file__).resolve().parent.parent.parent
RULES = {r["rule_id"]: r for r in yaml.safe_load((Path(__file__).parent / "rules.yaml").read_text(encoding="utf-8"))["rules"]}
ANOMALY_N = 4                     # consecutive readings (one hour of 15-minute readings); design choice, not tuned (5a)
SEVERITY_ORDER = {"action": 0, "review": 1, "info": 2}
AUDIENCE = {"data_action": "records / environment officer (ASSUMED role)", "review": "process engineer (ASSUMED role)",
            "operations": "shift supervisor (ASSUMED role)", "monitoring": "energy manager (ASSUMED role)"}
UNCONFIRMED_MARKS = ("TEXT EXTRACTION ONLY", "visual check")   # any visual-check or text-extraction status ...
TEAM_CONFIRMED_MARKS = ("team confirmed", "confirmed by the team")  # ... counts as unconfirmed unless the team confirmed it
# (A1, 2026-12-12: "VISUAL_MATCH" checks were made by Claude and await team confirmation, so they are UNCONFIRMED)


# ----------------------------------------------------------------------------- outputs
def compute_outputs(facts, catalog=None, scenarios=(), unit_overrides=None, anomaly_series=(), reading_flags=None,
                    validation_doc=None):
    cat = catalog or load_catalog()
    G = build_network(facts, cat)
    M = build_model(G, cat)
    out = {"thresholds": {"tolerance_pct": TOLERANCE_PCT, "too_short": TOO_SHORT, "anomaly_n": ANOMALY_N,
                          "interval_pct": int(SIM.INTERVAL[1] - SIM.INTERVAL[0])},
           "coverage": network_coverage(G, cat, mark_nodes=False),
           "stream_balance": stream_balance(G, reading_flags),
           "unclassified": list(G.graph.get("unclassified", [])),
           "validation_doc": validation_doc}
    res = validate_model(M)
    out["validation"] = summarise(res) if res["status"] == "validated" else []
    stocks = []
    for vset in M["version_sets"]:
        for s, m in sorted(M["streams"].items()):
            for row in stock_series(m, vset, M["split"]["periods"], opening_stock(G, m, M["split"])["value"]):
                stocks.append({"stream": s, "family": m["family"], "version_set": vset["label"], **row})
    out["stocks"] = stocks
    smap = _series(G)
    out["forecasts"] = [forecast(G, s["series"], smap) for s in list_series(G)]
    short = defaultdict(int)
    for f in out["forecasts"]:
        if f["too_short_to_trust"]:
            short[f["series"].split("|")[0]] += 1
    out["short_series"] = [{"stream": k, "count": v} for k, v in sorted(short.items())]
    out["scenarios"] = [run_scenario(M, sc, cat) for sc in scenarios]
    out["unit_overrides"] = [{**o, "short_ton_pct_lower": round(100 * (1 - SHORT_TON_T), 2)} for o in (unit_overrides or [])]
    out["anomaly_runs"] = anomaly_runs(anomaly_series)
    out["pathways"] = documented_pathways(G)
    return G, M, out


def documented_pathways(G):
    """Per catalogue material of the upload: CONFIRMED_PATHWAY / PROCESSING_PARTNER records whose material compatibility is
    met (app/matching/engine.py). Read-only; nothing is ranked or scored."""
    from matching.engine import match
    keys = sorted({a["material_key"] for _, a in G.nodes(data=True) if a.get("kind") == "stream" and a.get("material_key")})
    out = []
    for k in keys:
        r = match(G, k)
        hits = [p for t in r["tiers"] for p in t["pathways"] if p["evidence_class"] in ("CONFIRMED_PATHWAY", "PROCESSING_PARTNER")
                and p["criteria"][0]["status"] == "met"]
        if hits:
            out.append({"stream": k, "pathways": [{"pathway_id": p["pathway_id"], "company": p["company"], "evidence_class": p["evidence_class"],
                                                   "pathway": p["pathway"], "visual_check": p["visual_check"],
                                                   "document": p["evidence"]["document"], "page": p["evidence"]["pdf_page"]} for p in hits]})
    return out


def anomaly_runs(series_list, n=ANOMALY_N):
    """Runs of at least n consecutive flags. series: {series, timestamps, flags, flag_rate_pct, threshold_kwh}."""
    runs = []
    for s in series_list:
        k = 0
        flags = list(s["flags"]) + [False]
        for i, f in enumerate(flags):
            if f:
                k += 1
                continue
            if k >= n:
                runs.append({"series": s["series"], "length": k, "start": s["timestamps"][i - k], "end": s["timestamps"][i - 1],
                             "threshold_kwh": s["threshold_kwh"], "flag_rate_pct": s["flag_rate_pct"]})
            k = 0
    return runs


# ----------------------------------------------------------------------------- building blocks
def num(value, path, fmt="{:,.2f}"):
    return ("num", value, path, fmt)


def qfmt(v):
    """Display format of a quantity: whole tonnes (with separators) from 100 up, else 4 decimals (shares, small values)."""
    return "{:,.0f}" if abs(v) >= 100 else "{:.4f}"


def lab(text):
    return ("label", str(text), None, None)


def unconfirmed(note):
    """True when the note carries a visual-check or text-extraction status without a team confirmation."""
    n = (note or "").lower()
    return any(m.lower() in n for m in UNCONFIRMED_MARKS) and not any(m in n for m in TEAM_CONFIRMED_MARKS)


def _confirmation(item, st):
    """Apply a team confirmation record (app/verification.py) to one evidence item. No record: item unchanged."""
    if st is None or st["status"] == "UNCONFIRMED":
        return item
    item["unconfirmed"] = st["status"] != "CONFIRMED"
    if st["status"] == "DISPUTED":
        item["disputed"] = True
    item["confirmation"] = {"status": st["status"], "by": st["by"], "date": st["date"], "item_id": st["item_id"]}
    return item


def _fact_evidence(G, fact_ids):
    idx = {e.get("fact_id"): e for _, _, e in G.edges(data=True) if e.get("fact_id")}
    ev = []
    for fid in fact_ids:
        e = idx.get(fid)
        if e is None:
            continue
        note = e.get("note") or ""
        ev.append(_confirmation({"type": "fact", "fact_id": fid, "source_doc": e["source_doc"], "page": e.get("page"),
                                 "basis": e["basis"], "unconfirmed": unconfirmed(note)}, verification.fact_status(note, e.get("page"))))
    return ev


def make(rule_id, key, args, evidence, family=None, period="", assumptions=(), scenario_ref=None, title_args=None):
    r = RULES[rule_id]
    shown, sv, labels = [], [], []
    for kind, v, path, fmt in args:
        if kind == "num":
            t = fmt.format(v)
            shown.append(t)
            sv.append({"value": v, "text": t, "path": path})
        else:
            shown.append(v)
            labels.append(v)
    title_vals = [a[1] if a[0] == "label" else a[3].format(a[1]) for a in (title_args or args)]
    wb = weakest_basis([{"basis": e["basis"]} for e in evidence]) if evidence else None
    unconfirmed = any(e.get("unconfirmed") for e in evidence)
    sev = r["severity"]
    if sev == "action" and (wb == "ASSUMED" or unconfirmed):
        sev = "review"                                  # 5a severity cap (a DISPUTED item is unconfirmed, so it caps too)
    a = list(assumptions)
    if any(e.get("disputed") for e in evidence):
        a.append("A source value is DISPUTED by the team's visual check (data/team_confirmations.csv); see the evidence.")
    if unconfirmed:
        a.append(RULES["R12"]["assumption_text"])       # R12
    iid = f"{rule_id}-" + hashlib.sha1(json.dumps([rule_id, key], sort_keys=True, default=str).encode()).hexdigest()[:10]
    return {"id": iid, "rule_id": rule_id, "title": r["title"].format(*title_vals), "statement": r["template"].format(*shown),
            "family": family, "category": r["category"], "severity": sev, "severity_before_cap": r["severity"],
            "audience": AUDIENCE[r["category"]], "period": period, "evidence": evidence, "weakest_basis": wb,
            "assumptions": a, "not_claimed": list(r["not_claimed"]), "what_would_change_this": list(r["what_would_change_this"]),
            "scenario_ref": scenario_ref, "basis_for_rule": r["basis_for_rule"], "source_values": sv, "labels": labels}


# ----------------------------------------------------------------------------- rules
def family_data_gap(G, M, out):
    for i, c in enumerate(out["coverage"]):
        if c["status"] in ("none", "partial"):
            fields = ", ".join(f"{f['material']} ({f['direction']}, {f['unit']})" for f in c["fields_missing"])
            yield make("R1", c["family"], [lab(c["name"]), lab("not covered" if c["status"] == "none" else "only partly covered"), lab(fields)],
                       [{"type": "result", "source": "coverage (app/graph/coverage.py)", "basis": "DERIVED"}], family=c["family"],
                       assumptions=["The catalogue's list of data fields describes what this family needs (catalogue, ASSUMED)."])


def _family_of(G, material):
    return G.nodes.get(f"mat:{material}", {}).get("family")


INTERP = {"both": "both readings can balance", "A_only": "only Reading A can balance", "B_only": "only Reading B can balance",
          "neither": "neither reading balances within tolerance"}


def balance_readings_conflict(G, M, out):
    """R2. A stream-year printed with identical figures in two statements (its own and a later statement's previous-year
    column) gives ONE insight listing both sources (A3); different figures stay separate insights (two versions)."""
    groups = {}
    for i, r in enumerate(out["stream_balance"]):
        if not r.get("two_readings") or r.get("reading_source", "").startswith("upload column"):
            continue
        if r["verdict"] is None or (r["status_a"] == "REVIEW" and r["status_b"] == "REVIEW"):
            k = (r["period"], r["material"], r.get("produced"), r.get("recycled"), r.get("sold"), r.get("other_received"))
            groups.setdefault(k, []).append((i, r))
    for k, rows in groups.items():
        rows.sort(key=lambda x: natural_key(x[1]["source_doc"]))
        i, r = rows[0]
        others = [x[1]["source_doc"] for x in rows[1:]]
        src = r["source_doc"] + (f"; same stream-year, also printed in {', '.join(others)}" if others else "")
        ids = [x["fact_id"] for _, rr in rows for kk in ("produced", "recycled", "sold", "other") for x in rr["facts"].get(kk, [])]
        p = ["stream_balance", i]
        yield make("R2", [r["source_doc"], r["period"], r["material"]],
                   [lab(r["material"]), lab(r["period"]), lab(src), num(r["gap_a_pct"], p + ["gap_a_pct"]),
                    num(r["gap_b_pct"], p + ["gap_b_pct"]), num(out["thresholds"]["tolerance_pct"], ["thresholds", "tolerance_pct"], "{:.1f}"),
                    lab(INTERP.get(r.get("interpretation"), "the readings disagree").capitalize())],
                   _fact_evidence(G, ids), family=_family_of(G, r["material"]), period=r["period"],
                   assumptions=["A gap can come from a stock drawdown or from a record inconsistency; both stay open."])


def reading_question_open(G, M, out):
    best = {}
    for i, r in enumerate(out["stream_balance"]):
        if r.get("two_readings") and r.get("reading_source", "").startswith("both readings") and \
                r.get("recycled_share_pct") is not None and r["recycled_share_pct"] > out["thresholds"]["tolerance_pct"]:
            if r["material"] not in best or r["recycled_share_pct"] > best[r["material"]][1]["recycled_share_pct"]:
                best[r["material"]] = (i, r)
    for m, (i, r) in sorted(best.items()):
        ids = [x["fact_id"] for k in ("produced", "recycled", "sold") for x in r["facts"].get(k, [])]
        yield make("R3", m, [lab(m), num(r["recycled_share_pct"], ["stream_balance", i, "recycled_share_pct"]), lab(r["period"]),
                             num(out["thresholds"]["tolerance_pct"], ["thresholds", "tolerance_pct"], "{:.1f}")],
                   _fact_evidence(G, ids), family=_family_of(G, m), period=r["period"])


def stock_accumulating(G, M, out):
    by = defaultdict(list)
    for i, s in enumerate(out["stocks"]):
        by[(s["stream"], s["version_set"])].append((i, s))
    for (stream, vs), rows in sorted(by.items()):
        for (i, a), (j, b) in zip(rows, rows[1:]):
            if (a["change"] or 0) > 0 and (b["change"] or 0) > 0:
                yield make("R4", [stream, vs, a["period"]],
                           [lab(stream), lab(a["period"]), num(a["change"], ["stocks", i, "change"], "{:,.0f}"), lab(b["period"]),
                            num(b["change"], ["stocks", j, "change"], "{:,.0f}")],
                           [{"type": "result", "source": f"stock model (app/sim/engine.py), version set {vs}", "basis": "DERIVED"}],
                           family=a["family"], period=a["period"],
                           assumptions=["Unrouted quantity = generated minus reported destinations; it may also be unreported routing."])
                break


def scenario_routing_shift(G, M, out):
    for si, run in enumerate(out["scenarios"]):
        for lv in run["scenario"]["levers"]:
            if lv["lever"] != "route_shift_pp":
                continue
            res = run["results"][0]
            k, d = next((k, d) for k, d in enumerate(res["differences"]) if d["stream"] == lv["stream"]
                        and d["quantity"] == f"flow to {lv['to_route']}")
            fired = [c["text"] for c in res["couplings"] if c["status"] == "fired" and c["handling"] == "direction only"]
            p = ["scenarios", si, "results", 0, "differences", k, "difference"]
            yield make("R5", [run["scenario"]["name"], lv["stream"], lv["from_route"], lv["to_route"]],
                       [lab(run["scenario"]["name"]), num(lv["value"], ["scenarios", si, "scenario", "levers", run["scenario"]["levers"].index(lv), "value"], "{:g}"),
                        lab(lv["stream"]), lab(lv["from_route"]), lab(lv["to_route"]),
                        num(d["difference"]["median"], p + ["median"], "{:,.0f}"), num(d["difference"]["lo"], p + ["lo"], "{:,.0f}"),
                        num(d["difference"]["hi"], p + ["hi"], "{:,.0f}"), lab(d["period"]),
                        lab("; ".join(fired) if fired else "no declared coupling fired"),
                        num(out["thresholds"]["interval_pct"], ["thresholds", "interval_pct"], "{:d}")],
                       [{"type": "result", "source": f"scenario run {run['scenario']['name']} ({res['version_set']}, {res['distribution']})",
                         "basis": "ASSUMED"}], family=M["streams"][lv["stream"]]["family"], period=d["period"],
                       scenario_ref={"scenario": run["scenario"]["name"], "version_set": res["version_set"], "distribution": res["distribution"]},
                       assumptions=["Scenario outputs are ASSUMED; shares are drawn from the calibration fit."])


def forecast_outlook(G, M, out):
    for i, f in enumerate(out["forecasts"]):
        iv, last = f.get("interval_90"), f.get("last_value")
        if not iv or last is None or f["too_short_to_trust"]:
            continue
        side = "above" if iv[0] > last else "below" if iv[1] < last else None
        if side is None:
            continue
        a = ["Every forecast extrapolates and is ASSUMED."]
        if f.get("display_note"):
            a.append(f["display_note"])
        yield make("R6", f["series"], [lab(f["series"]), num(iv[0], ["forecasts", i, "interval_90", 0], qfmt(iv[0])),
                                       num(iv[1], ["forecasts", i, "interval_90", 1], qfmt(iv[1])), lab(f["unit"]), lab(side),
                                       num(last, ["forecasts", i, "last_value"], qfmt(last)), lab(f["method"]),
                                       num(out["thresholds"]["interval_pct"], ["thresholds", "interval_pct"], "{:d}")],
                   [{"type": "result", "source": "forecast (app/forecast/generic.py)", "basis": "ASSUMED"}],
                   family=_stream_family(M, f["series"]), assumptions=a)


def _stream_family(M, series):
    s = series.split("|")[0]
    return M["all_streams"].get(s, {}).get("family")


def series_too_short(G, M, out):
    for i, s in enumerate(out["short_series"]):
        yield make("R7", s["stream"], [lab(s["stream"]), num(s["count"], ["short_series", i, "count"], "{:d}"),
                                       num(out["thresholds"]["too_short"], ["thresholds", "too_short"], "{:d}")],
                   [{"type": "result", "source": "forecast (app/forecast/generic.py)", "basis": "ASSUMED"}],
                   family=M["all_streams"].get(s["stream"], {}).get("family"))


def persistent_anomaly(G, M, out):
    for i, r in enumerate(out["anomaly_runs"]):
        yield make("R8", [r["series"], r["start"]], [lab(r["series"]), num(r["threshold_kwh"], ["anomaly_runs", i, "threshold_kwh"]),
                                                     num(r["length"], ["anomaly_runs", i, "length"], "{:d}"), lab(r["start"]), lab(r["end"]),
                                                     num(r["flag_rate_pct"], ["anomaly_runs", i, "flag_rate_pct"])],
                   [{"type": "result", "source": "walk-forward anomaly flags (scripts/energy_walkforward.py)", "basis": "DERIVED"}],
                   period=str(r["start"]))


def model_worse_than_baseline(G, M, out):
    doc = out.get("validation_doc") or "held-out validation computed at runtime (app/sim/validate.py)"
    for i, v in enumerate(out["validation"]):
        if v["variant"] != "routing" or v["measure"] != "all routes" or v["normal_mape"] is None:
            continue
        bs = [(b, v[f"{b}_mape"]) for b in ("b1", "b2", "b3") if v.get(f"{b}_mape") is not None]
        if not bs:
            continue
        b, val = min(bs, key=lambda x: x[1])
        if val < v["normal_mape"]:
            yield make("R9", [v["stream"], v["version_set"]],
                       [lab(v["stream"]), lab(v["version_set"]), num(v["normal_mape"], ["validation", i, "normal_mape"], "{:.1f}"),
                        num(val, ["validation", i, f"{b}_mape"], "{:.1f}"), lab(doc)],
                       [{"type": "result", "source": doc, "basis": "DERIVED"}], family=M["streams"].get(v["stream"], {}).get("family"),
                       assumptions=["Baseline 3 was suggested by post-hoc Tata results, so on Tata data it is not independent."])


def unclassified_names(G, M, out):
    if out["unclassified"]:
        yield make("R10", "unclassified", [lab(", ".join(out["unclassified"]))],
                   [{"type": "result", "source": "network unclassified group (app/graph/builder.py)", "basis": "DERIVED"}])


def unit_override_used(G, M, out):
    for i, o in enumerate(out["unit_overrides"]):
        yield make("R11", o["printed"], [lab(o["printed"]), lab(o["to"]), num(o["rows_affected"], ["unit_overrides", i, "rows_affected"], "{:d}"),
                                         lab(o["assumption"]), lab(o["confirmed_by"]),
                                         num(o["short_ton_pct_lower"], ["unit_overrides", i, "short_ton_pct_lower"])],
                   [{"type": "result", "source": "mapping unit override (uploads/<id>/mapping.json)", "basis": "ASSUMED"}])


def documented_pathway_exists(G, M, out):
    for i, s_ in enumerate(out.get("pathways", [])):
        listing = "; ".join(f"{p['company']} ({p['evidence_class']}, {p['pathway']})" for p in s_["pathways"])
        ev = [_confirmation({"type": "document", "source": f"{p['document']}, PDF page {p['page'] or '(HTML)'} ({p['pathway_id']})",
                             "basis": "OBSERVED", "unconfirmed": True}, verification.pathway_status(p["pathway_id"]))
              for p in s_["pathways"]]   # quotes await the team's visual check unless confirmed
        yield make("R13", s_["stream"], [lab(s_["stream"]), lab(listing)], ev, family=None,
                   assumptions=["Pathway quotes are text-extracted and await the team's visual check."])


TRIGGERS = {"documented_pathway_exists": documented_pathway_exists, "family_data_gap": family_data_gap, "balance_readings_conflict": balance_readings_conflict,
            "reading_question_open": reading_question_open, "stock_accumulating": stock_accumulating,
            "scenario_routing_shift": scenario_routing_shift, "forecast_outlook": forecast_outlook,
            "series_too_short": series_too_short, "persistent_anomaly": persistent_anomaly,
            "model_worse_than_baseline": model_worse_than_baseline, "unclassified_names": unclassified_names,
            "unit_override_used": unit_override_used}


def insights(G, M, out, family=None, severity=None, audience=None):
    res = []
    for rid, r in RULES.items():
        fn = TRIGGERS.get(r["trigger"])
        if fn:
            res += list(fn(G, M, out))
    res = [i for i in res if (family is None or i["family"] == family) and (severity is None or i["severity"] == severity)
           and (audience is None or audience.lower() in i["audience"].lower())]
    res.sort(key=lambda i: (SEVERITY_ORDER[i["severity"]], i["family"] or "~", int(i["rule_id"][1:]), str(i["period"]), i["id"]))
    return res


def resolve(out, path):
    x = out
    for k in path:
        x = x[k]
    return x


# ----------------------------------------------------------------------------- cache (A2)
CODE_FILES = [Path(__file__), Path(__file__).parent / "rules.yaml"]


def cache_key(parts):
    """Key over the upload's canonical facts, mapping (incl. unit overrides), report, saved scenarios, and the rule code."""
    h = hashlib.sha256()
    for b in list(parts) + [f.read_bytes() for f in CODE_FILES]:
        h.update(hashlib.sha256(b).digest())
    return h.hexdigest()


def as_json(items):
    """The single serialised form used for both cached and uncached output (so both are byte-identical)."""
    return json.dumps(items, sort_keys=True, default=str)
