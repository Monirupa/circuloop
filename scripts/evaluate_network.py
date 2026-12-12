"""Evaluate the process flow network's checks by injecting known errors (SYNTHETIC sample only).

Same approach as scripts/evaluate_consistency.py: one injection per trial into a fresh copy of the data, then the
checks run again and are compared with the clean run. Here the copy is of the canonical facts of the SYNTHETIC
sample (data/samples/synthetic_factory.csv, invented data, basis ASSUMED); the network is rebuilt per trial.

Error types, each applied to every fact in turn:
  doubled_flow     the fact's quantity x2
  unit_slip_x1000  the fact's quantity x1000
  swapped_streams  the fact's material swapped with that of another fact with the same source, period, direction and
                   unit (the next material in alphabetical order that has one); not applicable if the quantities are equal
  deleted_flow     the fact removed

Checks used (the network's own, no others): stream balance (verdict not OK), process balance (status REVIEW), and
inputs with no producer and no boundary (unexplained_inputs).

Each trial is classified:
  not_applicable          the injection changes no figure
  not_checkable           at baseline the fact is in no evaluable check (no stream-balance row, no evaluable process
                          group): nothing can detect it, by construction
  target_already_flagged  a check covering the fact was already not OK at baseline: detection is not measurable
  detected / missed       otherwise; detected = an affected check turns not OK, or a new unexplained input appears on
                          an affected (source, period, material)
False alarm: a check on an unaffected row turns not OK (counted on every applicable trial).

Run:  venv\\Scripts\\python.exe -I scripts\\evaluate_network.py
Writes results/network_evaluation.json and results/network_evaluation.csv. Everything here is SYNTHETIC.
"""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from catalog import load_catalog  # noqa: E402
from graph.balance import process_balance, stream_balance  # noqa: E402
from graph.builder import build_network, load_canonical_csv  # noqa: E402

SAMPLE = ROOT / "data/samples/synthetic_factory.csv"
CAT = load_catalog()
ERRORS = ("doubled_flow", "unit_slip_x1000", "swapped_streams", "deleted_flow")


def checks(facts):
    G = build_network(facts, CAT)
    s = {(r["source_doc"], r["period"], r["material"]): r for r in stream_balance(G)}
    p = {(r["node"], r["period"], r["source_doc"], r["unit"]): r for r in process_balance(G)}
    u = {(x["period"], x["material"]) for x in G.graph["unexplained_inputs"]}
    return s, p, u


def bad_stream(r):
    return r is not None and r["verdict"] != "OK"


def bad_proc(r):
    return r is not None and r["status"] == "REVIEW"


def covering(f, s0, p0):
    """The baseline checks that include fact f."""
    sk = (f["source_doc"], f["period"], f["material"])
    stream = [sk] if sk in s0 else []
    node = f"proc:{f['process_id']}"
    proc = [k for k in p0 if k[0] == node and k[1] == f["period"] and k[2] == f["source_doc"] and k[3] == f["unit"]
            and p0[k]["status"] != "NOT_EVALUABLE"]
    return stream, proc


def swap_partner(facts, i):
    f = facts[i]
    cands = sorted((g["material"], j) for j, g in enumerate(facts) if j != i and g["material"] != f["material"] and
                   (g["source_doc"], g["period"], g["direction"], g["unit"]) == (f["source_doc"], f["period"], f["direction"], f["unit"]))
    after = [c for c in cands if c[0] > f["material"]] or cands
    return after[0][1] if after else None


def inject(facts, i, kind):
    F = [dict(x) for x in facts]
    if kind == "doubled_flow":
        if F[i]["quantity"] == 0:
            return None, None
        F[i]["quantity"] *= 2
        return F, [i]
    if kind == "unit_slip_x1000":
        if F[i]["quantity"] == 0:
            return None, None
        F[i]["quantity"] *= 1000
        return F, [i]
    if kind == "swapped_streams":
        j = swap_partner(F, i)
        if j is None or F[i]["quantity"] == F[j]["quantity"]:
            return None, None
        F[i]["material"], F[j]["material"] = F[j]["material"], F[i]["material"]
        return F, [i, j]
    if kind == "deleted_flow":
        return [x for k, x in enumerate(F) if k != i], [i]
    raise ValueError(kind)


def run():
    facts = load_canonical_csv(SAMPLE)
    s0, p0, u0 = checks(facts)
    trials = []
    for i, f in enumerate(facts):
        for kind in ERRORS:
            F, touched = inject(facts, i, kind)
            rec = {"error": kind, "row": i + 1, "process_id": f["process_id"], "material": f["material"],
                   "direction": f["direction"], "period": f["period"], "quantity": f["quantity"], "unit": f["unit"]}
            if F is None:
                trials.append({**rec, "outcome": "not_applicable", "false_alarms": 0, "detail": "changes no figure"})
                continue
            # affected keys = the checks that cover any touched fact, before and after the change
            orig = [facts[t] for t in touched]
            aff_s, aff_p = set(), set()
            for g in orig:
                a, b = covering(g, s0, p0)
                aff_s |= set(a)
                aff_p |= set(b)
            mats = {g["material"] for g in orig}
            aff_keys = {(g["source_doc"], g["period"], m) for g in orig for m in mats}
            node_keys = {(f"proc:{g['process_id']}", g["period"], g["source_doc"], g["unit"]) for g in orig}
            s1, p1, u1 = checks(F)
            # outcome
            if not aff_s and not aff_p:
                outcome, detail = "not_checkable", "fact is in no stream-balance row and no evaluable process group"
            elif any(bad_stream(s0.get(k)) for k in aff_s) or any(bad_proc(p0.get(k)) for k in aff_p):
                outcome, detail = "target_already_flagged", "a covering check was already not OK on clean data"
            else:
                hits = [f"stream {k[2]} {k[1]}: {s1[k]['verdict']} ({s1[k].get('gap_pct')} %)" for k in aff_keys
                        if k in s1 and bad_stream(s1[k])]
                hits += [f"process {k[0]} {k[1]}: REVIEW ({p1[k]['gap_pct']} %)" for k in node_keys | aff_p if bad_proc(p1.get(k))]
                hits += [f"unexplained input {m} {p}" for (p, m) in u1 - u0 if any(p == k[1] and m == k[2] for k in aff_keys)]
                if hits:
                    outcome, detail = "detected", "; ".join(sorted(hits))
                else:
                    after = [s1[k] for k in aff_s if k in s1]
                    outcome = "missed"
                    detail = ("gap after injection within tolerance: " + ", ".join(f"{r['material']} {r['period']} {r.get('gap_pct')} %" for r in after)
                              if after else "the covering check disappeared and nothing else flagged")
            fa = [k for k in s1 if k not in aff_keys and not bad_stream(s0.get(k)) and k in s0 and bad_stream(s1[k])]
            fa += [k for k in p1 if k not in node_keys | aff_p and k in p0 and not bad_proc(p0[k]) and bad_proc(p1[k])]
            fa += [x for x in u1 - u0 if not any(x[0] == k[1] and x[1] == k[2] for k in aff_keys)]
            trials.append({**rec, "outcome": outcome, "false_alarms": len(fa), "detail": detail})
    return trials, (s0, p0)


def summarise(trials, base):
    s0, p0 = base
    per = {}
    for kind in ERRORS:
        T = [t for t in trials if t["error"] == kind]
        c = Counter(t["outcome"] for t in T)
        measured = c["detected"] + c["missed"]
        applicable = [t for t in T if t["outcome"] != "not_applicable"]
        per[kind] = {"trials": len(T), **{k: c.get(k, 0) for k in ("detected", "missed", "not_checkable", "target_already_flagged", "not_applicable")},
                     "detection_rate": round(c["detected"] / measured, 3) if measured else None,
                     "trials_with_false_alarm": sum(t["false_alarms"] > 0 for t in applicable),
                     "false_alarm_rate": round(sum(t["false_alarms"] > 0 for t in applicable) / len(applicable), 3) if applicable else None,
                     "missed_examples": [t["detail"] for t in T if t["outcome"] == "missed"][:5],
                     "not_checkable_materials": sorted({t["material"] for t in T if t["outcome"] == "not_checkable"})}
    return {"label": "SYNTHETIC: injected errors on invented data (data/samples/synthetic_factory.csv); not plant data, not a result about any real plant",
            "sample": str(SAMPLE.relative_to(ROOT)).replace("\\", "/"),
            "baseline": {"stream_rows": len(s0), "stream_rows_ok": sum(r["verdict"] == "OK" for r in s0.values()),
                         "process_groups": len(p0), "process_groups_evaluable": sum(r["status"] != "NOT_EVALUABLE" for r in p0.values()),
                         "process_groups_review": sum(r["status"] == "REVIEW" for r in p0.values())},
            "tolerance_pct": 2.0, "per_error": per,
            "method": "one injection per trial on a fresh copy of the canonical facts; network rebuilt; checks = stream balance, "
                      "process balance, unexplained inputs (scripts/evaluate_network.py docstring)"}


if __name__ == "__main__":
    trials, base = run()
    summ = summarise(trials, base)
    (ROOT / "results/network_evaluation.json").write_text(json.dumps(summ, indent=1, ensure_ascii=False), encoding="utf-8")
    with open(ROOT / "results/network_evaluation.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["label"] + list(trials[0]))
        w.writeheader()
        for t in trials:
            w.writerow({"label": "SYNTHETIC", **t})
    print(json.dumps(summ["baseline"]))
    for k, v in summ["per_error"].items():
        print(k, {x: v[x] for x in ("detected", "missed", "not_checkable", "target_already_flagged", "not_applicable", "detection_rate", "false_alarm_rate")})
        print("   missed e.g.", v["missed_examples"][:2], "| not checkable:", v["not_checkable_materials"])
