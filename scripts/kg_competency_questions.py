"""Competency questions (CQs) for the CircuLoop knowledge graph, and a check of which ones it can answer.

Read-only: loads data/kg.json and prints each question, the answer the graph gives, and a status.
Run from the project folder:   .\\venv\\Scripts\\python.exe scripts\\kg_competency_questions.py

Status meanings
  ANSWERED        the graph alone returns the answer, with the fields the question asks for
  PARTIAL         the graph returns part of the answer; what is missing is stated
  NOT_ANSWERABLE  the graph does not hold the information yet; what is missing is stated
  DEFERRED        answerable in principle, but evaluating it is work not yet approved

"Answered" means the graph holds the information. Whether that information is correct is a separate
question, settled by the provenance checks (source page, visual check), not by this script.
"""
import json
import sys
from pathlib import Path

from networkx.readwrite import json_graph

ROOT = Path(__file__).resolve().parent.parent
with open(ROOT / "data" / "kg.json") as f:
    G = json_graph.node_link_graph(json.load(f), multigraph=True, directed=True)

PROV = ["source_doc", "source_file", "source_sha256", "page", "printed_page", "printed_text", "basis"]
name = lambda n: G.nodes[n].get("name", n)
edges = lambda rel: [(u, v, e) for u, v, e in G.edges(data=True) if e["relation"] == rel]


def missing(e, fields):
    return [k for k in fields if e.get(k) in (None, "")]


def cq1():
    rows = [(name(u), name(v), e.get("printed_text"), e.get("page"), e.get("printed_page")) for u, v, e in edges("HAS_UNIT")]
    gaps = [m for _, _, e in edges("HAS_UNIT") for m in missing(e, PROV)]
    return rows, ("ANSWERED" if rows and not gaps else "PARTIAL"), (f"missing fields: {sorted(set(gaps))}" if gaps else "")


def cq2():
    rows = [(name(v), e.get("fy"), e["quantity_t"], e.get("page")) for u, v, e in edges("PRODUCES")]
    ok = rows and all(r[1] and r[2] is not None for r in rows)
    return rows, ("ANSWERED" if ok else "PARTIAL"), ""


def cq3():
    rows = [(name(u), name(v), e.get("fy"), e["quantity_t"], e.get("page")) for u, v, e in edges("ROUTED_TO")]
    streams = {u for u, _, _ in edges("ROUTED_TO")}
    note = "only two routes are recorded (recycled in plant, sold); other end uses are not in the graph"
    return rows, ("ANSWERED" if len(streams) == 2 else "PARTIAL"), note


def cq4():
    facts = [(u, v, e) for u, v, e in G.edges(data=True)]
    gaps = [(name(u), e["relation"], name(v), missing(e, PROV)) for u, v, e in facts if missing(e, PROV)]
    rows = [f"{len(facts)} facts; {len(facts) - len(gaps)} carry all of {PROV}"] + [f"gap: {g}" for g in gaps]
    return rows, ("ANSWERED" if not gaps else "PARTIAL"), ""


def cq5():
    rows = [(name(u), e["relation"], name(v), e.get("visual_check"), e.get("page")) for u, v, e in G.edges(data=True)
            if e.get("visual_check") in (None, "", "NO")]
    have_field = all("visual_check" in e for _, _, e in G.edges(data=True))
    return rows, ("ANSWERED" if have_field else "PARTIAL"), "listed facts are those NOT yet visually checked"


def cq6():
    # Lineage of a derived indicator. The indicators are computed in app/main.py at request time;
    # the graph holds their inputs but no node for the indicator and no DERIVED_FROM edges.
    inputs = [(name(u), e["relation"], name(v), e.get("page")) for u, v, e in G.edges(data=True)
              if "LD_slag" in u + v and e.get("quantity_t") is not None]
    has_indicator = any(a.get("type") == "Indicator" for _, a in G.nodes(data=True))
    return (inputs, "PARTIAL" if not has_indicator else "ANSWERED",
            "the input facts and pages can be listed, but the graph has no indicator node or DERIVED_FROM edges, "
            "so it cannot say which inputs an indicator used")


def cq7():
    fys = sorted({e.get("fy") for _, _, e in edges("PRODUCES") if e.get("fy")})
    return ([f"financial years in the graph: {fys}"], "ANSWERED" if len(fys) > 1 else "NOT_ANSWERABLE",
            "needs facts for more than one year (extracted rows exist in data/form_v_slag_extracted.csv, not yet in the graph)")


def cq8():
    stmts = {e.get("source_file") for _, _, e in G.edges(data=True) if e.get("source_file")}
    # the same relation between the same two nodes for the same year, from more than one source file
    seen = {}
    for u, v, e in G.edges(data=True):
        seen.setdefault((u, v, e["relation"], e.get("fy")), set()).add(e.get("source_file"))
    multi = any(len(files) > 1 for files in seen.values())
    return ([f"source files in the graph: {sorted(stmts)}"], "ANSWERED" if multi else "NOT_ANSWERABLE",
            "needs the same figure from more than one statement, linked as versions (e.g. FY2023-24 in the FY24 and FY25 statements)")


def cq9():
    return (["defined only; not evaluated"], "DEFERRED",
            "answering it is the mass-balance check (generated vs recycled + sold), which is not yet approved")


def cq10():
    ends = [n for n, a in G.nodes(data=True) if a.get("type") == "Use"]
    return ([f"use nodes in the graph: {[name(n) for n in ends]}"], "NOT_ANSWERABLE",
            "the FY2021-22 Form V PART-F states disposal methods in text (BF slag: 'Sold to cement plant', "
            "'Used in construction', PDF p104; LD slag: 'Used in construction', 'Used in Sinter Plant', PDF p105); "
            "not in the graph, and with no tonnes per use")


CQS = [
    ("CQ1", "Which process units does the plant have, and which document and page state it?", cq1),
    ("CQ2", "How many tonnes of each slag stream were generated in a given financial year?", cq2),
    ("CQ3", "Where did each slag stream go in that year (recycled in plant, sold), and how many tonnes each way?", cq3),
    ("CQ4", "For any fact, which document, file (SHA-256), PDF page, printed page and printed text support it, and on what basis?", cq4),
    ("CQ5", "Which facts have not yet been checked against the rendered source page?", cq5),
    ("CQ6", "Which source facts and pages does a derived indicator (e.g. LD slag diversion 116.04 %) depend on?", cq6),
    ("CQ7", "How did slag generation for each stream change across financial years?", cq7),
    ("CQ8", "Was a figure restated in a later statement, and which version does each fact use?", cq8),
    ("CQ9", "Which streams record more recycled + sold than generated in a year, and which facts cause it?", cq9),
    ("CQ10", "What end uses does each slag stream go to (beyond 'sold'), according to which document?", cq10),
]

if __name__ == "__main__":
    counts = {}
    for cid, q, fn in CQS:
        rows, status, note = fn()
        counts[status] = counts.get(status, 0) + 1
        print(f"\n{cid} [{status}] {q}")
        for r in rows:
            print("   ", r)
        if note:
            print("    note:", note)
    print("\nsummary:", ", ".join(f"{k} {v}" for k, v in sorted(counts.items())), f"(of {len(CQS)})")
    sys.exit(0)
