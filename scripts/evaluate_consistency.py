"""Evaluate the record-consistency engine by injecting known errors into copies of the knowledge graph.

Clean rows: stream-years that pass the check (both readings within tolerance) on the unmodified graph.
Only these can show a detection (OK -> flagged); rows already flagged on clean data are not targets.

Error types (one injection per trial, into a fresh copy of the graph):
  doubled_recycled   recycled tonnes of the target row x2
  unit_slip_x1000    one figure of the target row x1000 (generated, recycled or sold; for a split
                     stream, the largest component)
  swapped_stream     for one measure, the BF and LD figures of the same statement swap streams
  double_count       recycled tonnes also added to sold (CLAUDE.md Phase 3 "known double counts");
                     reported separately from the user's three types
A trial whose injection changes no figure (e.g. doubling a recycled figure of 0) is "not applicable"
and left out of the rates.

Detected: the target row is flagged by the balance check, or a validator reports a violation on it.
False alarm: a clean row that is not the target becomes flagged, or a validator reports a violation
on a clean row that is not the target. Validators are also run on the clean graph.

Run from the project folder:   .\\venv\\Scripts\\python.exe -I scripts\\evaluate_consistency.py
Writes results/consistency_evaluation.json and results/consistency_evaluation_trials.csv.
"""
import copy
import csv
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import consistency as C  # noqa: E402

KG = ROOT / "data" / "kg.json"
OUT = ROOT / "results"
G0 = C.load_graph(KG)
ROWS = C.load_form_v_rows(ROOT / "data" / "form_v_slag_extracted.csv")
MEASURES = ("generated", "recycled", "sold")
key = lambda r: (r["stream"], r["fy"], r["statement_fy"], r["column"])


def row_of(results, k):
    return next((r for r in results if key(r) == k), None)


def scale(G, fids, factor):
    for f in fids:
        u, v, k = f.rsplit("|", 2)
        G.edges[u, v, int(k)]["quantity_t"] *= factor


def rewire(G, fid, new_node, side):
    """Move one fact to another stream node (side: 'target' for PRODUCES, 'source' for ROUTED_TO)."""
    u, v, k = fid.rsplit("|", 2)
    e = dict(G.edges[u, v, int(k)])
    G.remove_edge(u, v, int(k))
    if side == "target":
        G.add_edge(u, new_node, **e)
    else:
        G.add_edge(new_node, v, **e)


def inject(G, kind, target, measure, base):
    """Apply one error to graph G in place. Returns a description, or None if it changes no figure."""
    fids = target["fact_ids"]
    q = lambda f: C.get_fact(G, f)[2]["quantity_t"]
    if kind == "doubled_recycled":
        if not fids["recycled"] or sum(q(f) for f in fids["recycled"]) == 0:
            return None
        scale(G, fids["recycled"], 2)
        return "recycled x2"
    if kind == "unit_slip_x1000":
        if not fids[measure] or max(q(f) for f in fids[measure]) == 0:
            return None
        f = max(fids[measure], key=q)
        scale(G, [f], 1000)
        return f"{measure} fact {f} x1000"
    if kind == "double_count":
        rec = sum(q(f) for f in fids["recycled"])
        if rec == 0 or not fids["sold"]:
            return None
        f = max(fids["sold"], key=q)
        u, v, k = f.rsplit("|", 2)
        G.edges[u, v, int(k)]["quantity_t"] += rec
        return f"recycled {rec:,.0f} t also added to sold"
    if kind == "swapped_stream":
        other = row_of(base, ("LD" if target["stream"] == "BF" else "BF",) + key(target)[1:])
        if other is None:
            return None
        mine, theirs = fids[measure], other["fact_ids"][measure]
        if sum(q(f) for f in mine) == sum(q(f) for f in theirs):
            return None
        side = "target" if measure == "generated" else "source"
        dest_mine = C.STREAMS[other["stream"]][0]
        dest_theirs = C.STREAMS[target["stream"]][0]
        for f in mine:
            rewire(G, f, dest_mine, side)
        for f in theirs:
            rewire(G, f, dest_theirs, side)
        return f"{measure}: {target['stream']} and {other['stream']} figures swapped"
    raise ValueError(kind)


def violations_on(viol, k, fids):
    ids = {f for m in MEASURES for f in fids[m]}
    hit = []
    for x in viol:
        where = (x.get("stream"), x.get("fy"), x.get("statement_fy"), x.get("column"))
        if where == k or x.get("fact_id") in ids:
            hit.append(x)
    return hit


def run():
    base = C.balance(G0, ROWS)["results"]
    clean = [r for r in base if not r["flagged"]]
    clean_val = C.validate(G0, ROWS)
    trials = []
    plan = [("doubled_recycled", "recycled"), ("double_count", "recycled+sold")] + \
           [("unit_slip_x1000", m) for m in MEASURES] + [("swapped_stream", m) for m in MEASURES]
    for t in clean:
        for kind, measure in plan:
            G = copy.deepcopy(G0)
            desc = inject(G, kind, t, measure, base)
            rec = {"error": kind, "measure": measure, "stream": t["stream"], "fy": t["fy"],
                   "statement_fy": t["statement_fy"], "column": t["column"], "injection": desc,
                   "applicable": desc is not None,
                   "before_gap_a_pct": t["gap_a_pct"], "before_gap_b_pct": t["gap_b_pct"]}
            if desc is None:
                trials.append(rec)
                continue
            after = C.balance(G, ROWS)["results"]
            val = C.validate(G, ROWS)["violations"]
            a = row_of(after, key(t))
            on_target = violations_on(val, key(t), a["fact_ids"])
            others = [r for r in clean if key(r) != key(t)]
            fa_rows = [key(r) for r in others if row_of(after, key(r))["flagged"]]
            fa_val = [x for r in others for x in violations_on(val, key(r), row_of(after, key(r))["fact_ids"])]
            rec.update({"after_gap_a_pct": a["gap_a_pct"], "after_gap_b_pct": a["gap_b_pct"],
                        "detected_by_balance": a["flagged"], "detected_by_validators": bool(on_target),
                        "detected": a["flagged"] or bool(on_target),
                        "validator_hits": sorted({x["validator"] for x in on_target}),
                        "false_alarm_rows": ["|".join(x) for x in fa_rows],
                        "false_alarm_validator_hits": len(fa_val),
                        "other_clean_rows_checked": len(others)})
            trials.append(rec)
    return base, clean, clean_val, trials


def rates(ts):
    app = [t for t in ts if t["applicable"]]
    n = len(app)
    d = lambda f: sum(1 for t in app if t[f])
    fa_n = sum(t["other_clean_rows_checked"] for t in app)
    fa = sum(len(t["false_alarm_rows"]) for t in app)
    return {"trials": len(ts), "applicable": n, "not_applicable": len(ts) - n,
            "detected": d("detected"), "detected_by_balance": d("detected_by_balance"),
            "detected_by_validators": d("detected_by_validators"),
            "detection_rate": round(d("detected") / n, 4) if n else None,
            "detection_rate_balance_only": round(d("detected_by_balance") / n, 4) if n else None,
            "false_alarm_row_checks": fa_n, "false_alarm_rows": fa,
            "false_alarm_rate": round(fa / fa_n, 4) if fa_n else None,
            "false_alarm_validator_hits": sum(t["false_alarm_validator_hits"] for t in app)}


if __name__ == "__main__":
    base, clean, clean_val, trials = run()
    user_types = ("doubled_recycled", "unit_slip_x1000", "swapped_stream")
    summary = {
        "by_error_type": {k: rates([t for t in trials if t["error"] == k]) for k in
                          ("doubled_recycled", "unit_slip_x1000", "swapped_stream", "double_count")},
        "user_types_combined": rates([t for t in trials if t["error"] in user_types]),
        "all_types_combined": rates(trials),
        "clean_graph_validator_violations": len(clean_val["violations"]),
    }
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    report = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "engine_commit": commit, "kg_sha256": hashlib.sha256(KG.read_bytes()).hexdigest(),
        "tolerance_pct": C.TOLERANCE_PCT, "unit_ratio": C.UNIT_RATIO,
        "rows_total": len(base), "rows_flagged_on_clean_data": sum(r["flagged"] for r in base),
        "clean_rows": ["|".join(key(r)) for r in clean],
        "definitions": {
            "clean_row": "both readings within tolerance on the unmodified graph",
            "detected": "target row flagged by the balance check, or a validator violation on the target row",
            "false_alarm": "a clean row other than the target becomes flagged (rate over all such checks); "
                           "validator violations on other clean rows are counted separately",
            "not_applicable": "the injection changes no figure (e.g. doubling a recycled figure of 0)"},
        "limitations": [
            "Only clean rows can be targets; 11 of 16 rows are flagged on clean data and LD has no clean year.",
            "Clean rows have no flags on clean data by construction, so the false-alarm rate measures spill-over "
            "from injections into other rows, not the check's behaviour on truly correct records.",
            "Ground truth for the real records is unknown; 'clean' means 'passes the check', not 'correct'.",
            "The unit-plausibility threshold (UNIT_RATIO) was chosen after seeing the clean data's spread."],
        "summary": summary, "trials": trials}
    OUT.mkdir(exist_ok=True)
    (OUT / "consistency_evaluation.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    cols = ["error", "measure", "stream", "fy", "statement_fy", "column", "applicable", "injection",
            "before_gap_a_pct", "before_gap_b_pct", "after_gap_a_pct", "after_gap_b_pct",
            "detected_by_balance", "detected_by_validators", "detected", "validator_hits", "false_alarm_rows"]
    with open(OUT / "consistency_evaluation_trials.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for t in trials:
            w.writerow({**t, "validator_hits": ";".join(t.get("validator_hits", [])),
                        "false_alarm_rows": ";".join(t.get("false_alarm_rows", []))})
    print(f"clean rows ({len(clean)}): {report['clean_rows']}")
    print(f"validator violations on the clean graph: {summary['clean_graph_validator_violations']}")
    for k, s in summary["by_error_type"].items():
        print(f"{k:18s} {s}")
    print("user types combined:", summary["user_types_combined"])
    print("all types combined: ", summary["all_types_combined"])
    print("wrote", OUT / "consistency_evaluation.json", "and", OUT / "consistency_evaluation_trials.csv")
