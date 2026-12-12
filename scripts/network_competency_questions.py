"""Competency questions on the platform process flow network (Phase 7 part 2, step 2g).

Ten questions that apply to ANY canonical upload. Each answer has a status:
  ANSWERED        the network holds everything the question needs
  PARTIAL         some of it: the answer says what is missing
  NOT_ANSWERABLE  the upload lacks the data: the answer says which
The questions were written by Claude and have NOT been reviewed by the team.

Run:  venv\\Scripts\\python.exe scripts\\network_competency_questions.py
Reads the two samples in data/samples/ and writes results/network_cq.md (and network_cq.json).
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from catalog import load_catalog  # noqa: E402
from graph.balance import process_balance, stream_balance  # noqa: E402
from graph.builder import build_network, load_canonical_csv  # noqa: E402
from graph.coverage import network_coverage  # noqa: E402
from graph.lineage import flow_lineage  # noqa: E402

SAMPLES = {
    "Tata Form V as upload (public filing, OBSERVED)": ROOT / "data/samples/tata_formv_as_upload.csv",
    "SYNTHETIC factory (ASSUMED)": ROOT / "data/samples/synthetic_factory.csv",
}


def printed(G, *rels):
    return [(u, v, e) for u, v, e in G.edges(data=True) if e.get("printed") and e["relation"] in rels]


def q1(G, cat, ctx):
    cov = ctx["coverage"]
    by = defaultdict(list)
    for c in cov:
        by[c["status"]].append(c["family"])
    return "ANSWERED", {k: by.get(k, []) for k in ("complete", "partial", "none")}, \
        "Coverage is computed from the upload; 'none' families are kept as empty 'data needed' nodes."


def q2(G, cat, ctx):
    rows = defaultdict(float)
    for u, v, e in printed(G, "PRODUCES"):
        rows[(e["source_doc"], e["period"], e["material"], e["unit"])] += e["quantity"]
    if not rows:
        return "NOT_ANSWERABLE", {}, "No facts with direction 'out'."
    ans = {"stream-period-source rows": len(rows), "materials": sorted({k[2] for k in rows}),
           "periods": sorted({k[1] for k in rows})}
    return "ANSWERED", ans, "Totals per source document; documents are not summed."


def q3(G, cat, ctx):
    produced = {(e["source_doc"], e["period"], e["material"]) for _, _, e in printed(G, "PRODUCES")}
    received = defaultdict(set)
    for u, v, e in printed(G, "RECEIVES", "EXPORTS"):
        received[(e["source_doc"], e["period"], e["material"])].add(e["process_id"])
    with_dest = [k for k in produced if received.get(k)]
    ans = {"produced rows": len(produced), "with destinations": len(with_dest),
           "destinations": sorted({p for s in received.values() for p in s})}
    if not produced:
        return "NOT_ANSWERABLE", ans, "No production facts."
    if len(with_dest) < len(produced):
        return "PARTIAL", ans, f"{len(produced) - len(with_dest)} produced rows have no destination facts in the upload."
    return "ANSWERED", ans, ""


def q4(G, cat, ctx):
    sb = ctx["stream_balance"]
    if not sb:
        return "NOT_ANSWERABLE", {}, "No stream has both production and destination facts."
    flagged = [r for r in sb if r["verdict"] != "OK"]
    ans = {"rows checked": len(sb), "OK": sum(r["verdict"] == "OK" for r in sb),
           "REVIEW": sum(r["verdict"] == "REVIEW" for r in sb),
           "no verdict (readings disagree)": sum(r["verdict"] is None for r in sb),
           "examples": [(r["source_doc"], r["period"], r["material"],
                         r.get("gap_pct", (r.get("gap_a_pct"), r.get("gap_b_pct"))), r["verdict"]) for r in flagged[:4]]}
    return "ANSWERED", ans, "Tolerance 2.0 % (consistency.TOLERANCE_PCT)."


def q5(G, cat, ctx):
    pb = ctx["process_balance"]
    ev = [r for r in pb if r["status"] != "NOT_EVALUABLE"]
    ans = {"process-period groups": len(pb), "evaluable": len(ev),
           "OK": sum(r["status"] == "OK" for r in ev), "REVIEW": sum(r["status"] == "REVIEW" for r in ev),
           "examples": [(r["process"], r["period"], r["gap_pct"], r["status"]) for r in ev if r["status"] != "OK"][:4]}
    if not ev:
        reasons = sorted({r["reason"] for r in pb})
        return "NOT_ANSWERABLE", ans, "No process has both inputs and outputs in the upload: " + "; ".join(reasons)
    if len(ev) < len(pb):
        return "PARTIAL", ans, f"{len(pb) - len(ev)} groups report only one side and cannot be balanced."
    return "ANSWERED", ans, ""


def q6(G, cat, ctx):
    rows = [r for r in ctx["stream_balance"]]
    have = [r for r in rows if r["recycled"] > 0]
    ans = {"streams with a 'recycled'-role destination": len(have),
           "recycled share % (min, max)": (round(min(100 * r["recycled"] / r["produced"] for r in have), 1),
                                           round(max(100 * r["recycled"] / r["produced"] for r in have), 1)) if have else None,
           "roles used": G.graph["roles"]}
    if not have:
        return "NOT_ANSWERABLE", ans, "No destination is named as recycled/reused (ROLE_RULES keywords)."
    if len(have) < len(rows):
        return "PARTIAL", ans, (f"{len(rows) - len(have)} stream rows have no destination marked recycled; "
                                "their in-plant share is unknown (roles come only from explicit keywords).")
    return "ANSWERED", ans, ""


def q7(G, cat, ctx):
    routes = {r.id: p.id for p in cat.processes for r in p.reuse_routes}
    used = sorted({a.get("catalogue_id") for _, a in G.nodes(data=True) if a.get("kind") == "route"})
    ans = {"catalogue routes": len(routes), "routes with flows": used,
           "unmatched process ids": G.graph["unmatched"]["process_ids"]}
    if not used:
        return "NOT_ANSWERABLE", ans, "No upload process_id equals a catalogue route id; unmatched names are listed, not guessed."
    if G.graph["unmatched"]["process_ids"]:
        return "PARTIAL", ans, "Some destinations do not match a catalogue route."
    return "ANSWERED", ans, f"{len(routes) - len(used)} catalogue routes carry no flow in this upload."


def q8(G, cat, ctx):
    derived = [e["fact_id"] for _, _, e in G.edges(data=True) if e.get("basis") == "DERIVED" and e.get("quantity") is not None]
    if not derived:
        return "NOT_ANSWERABLE", {}, "No derived gap edges (no stream has both sides)."
    lins = [flow_lineage(G, d) for d in derived]
    ans = {"derived gap edges": len(derived),
           "weakest basis of their source facts": dict(sorted(
               {b: sum(L["weakest_basis_source_facts"] == b for L in lins) for b in {L["weakest_basis_source_facts"] for L in lins}}.items())),
           "example": {"flow": derived[0], "source_facts": lins[0]["source_facts"]}}
    return "ANSWERED", ans, "Lineage via derived_from; basis rule consistency.weakest_basis."


def q9(G, cat, ctx):
    b = defaultdict(float)
    for u, v, e in printed(G, "SUPPLIES", "EXPORTS"):
        node = u if e["relation"] == "SUPPLIES" else v
        b[(node, e["material"], e["unit"])] += e["quantity"]
    ans = {"boundary flows (node, material, unit)": len(b), "boundary nodes": sorted({k[0] for k in b}),
           "unexplained inputs": len(G.graph["unexplained_inputs"])}
    if G.graph["unexplained_inputs"]:
        return "PARTIAL", ans, "Some inputs have no producer and no boundary declaration (listed, not assigned)."
    return "ANSWERED", ans, "" if b else "No flow crosses a declared boundary in this upload."


def q10(G, cat, ctx):
    status = {c["family"]: c["status"] for c in ctx["coverage"]}
    route_used = {a.get("catalogue_id") for _, a in G.nodes(data=True) if a.get("kind") == "route"}
    active, inactive = [], []
    for c in cat.couplings:
        to_has = (c.to_process in route_used) or status.get(c.to_process, "none") != "none"
        (active if status.get(c.from_process) != "none" and to_has else inactive).append(c.id)
    ans = {"couplings": len(cat.couplings), "both ends with data": active, "inactive": len(inactive)}
    if not active:
        return "NOT_ANSWERABLE", ans, "No coupling has data at both ends."
    return "PARTIAL", ans, ("Direction of effect only: every coupling coefficient is null (ASSUMED, unsourced), "
                            "so no magnitude can be given.")


QUESTIONS = [
    ("CQ1", "Which process families have data in this upload, and which need data?", q1),
    ("CQ2", "How much of each material was produced per period (per source document)?", q2),
    ("CQ3", "Where does each produced stream go?", q3),
    ("CQ4", "Which streams do not balance (production vs destinations), and under which reading?", q4),
    ("CQ5", "Which processes balance inputs against outputs, stock change and declared losses?", q5),
    ("CQ6", "What share of each stream is recycled in-plant?", q6),
    ("CQ7", "Which catalogue reuse routes carry flows, and which upload names did not match the catalogue?", q7),
    ("CQ8", "Which source facts does each derived gap come from, and what is the weakest basis behind it?", q8),
    ("CQ9", "What crosses the plant boundary, and which inputs are unexplained?", q9),
    ("CQ10", "Which declared couplings between families are active in this upload, and what is their effect?", q10),
]


def run():
    cat = load_catalog()
    out = {}
    for name, path in SAMPLES.items():
        G = build_network(load_canonical_csv(path), cat)
        ctx = {"coverage": network_coverage(G, cat), "stream_balance": stream_balance(G), "process_balance": process_balance(G)}
        out[name] = [{"id": qid, "question": q, **dict(zip(("status", "answer", "comment"), fn(G, cat, ctx)))}
                     for qid, q, fn in QUESTIONS]
    return out


def to_md(out):
    L = ["# Competency questions on the process flow network (Phase 7 part 2, step 2g)", "",
         "Generated by `scripts/network_competency_questions.py`. **The questions were written by Claude and are not "
         "team-reviewed.** Statuses: ANSWERED / PARTIAL / NOT_ANSWERABLE. The SYNTHETIC sample is invented data (ASSUMED).", "",
         "| Question | " + " | ".join(out) + " |", "|---|" + "---|" * len(out)]
    names = list(out)
    for i, (qid, q, _) in enumerate(QUESTIONS):
        L.append(f"| {qid}: {q} | " + " | ".join(out[n][i]["status"] for n in names) + " |")
    for n in names:
        L += ["", f"## {n}", ""]
        for r in out[n]:
            L += [f"### {r['id']} — {r['status']}", r["question"], "",
                  "```", json.dumps(r["answer"], indent=1, default=str, ensure_ascii=False), "```"]
            if r["comment"]:
                L.append(f"_{r['comment']}_")
            L.append("")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    res = run()
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results/network_cq.md").write_text(to_md(res), encoding="utf-8")
    (ROOT / "results/network_cq.json").write_text(json.dumps(res, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    for n, rows in res.items():
        print(n, [(r["id"], r["status"]) for r in rows])
