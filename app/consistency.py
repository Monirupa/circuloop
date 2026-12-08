"""Record-consistency engine for the slag records in the knowledge graph (CircuLoop, Phase 3).

Flow conservation per stream and year: what a stream generated should equal what left it.
Two readings of the Form V records are kept open, because the filing does not say which applies:
    Reading A: recycled is separate from sold   gap = generated - recycled - sold
    Reading B: recycled is inside sold          gap = generated - sold
A reading is REVIEW when |gap| > TOLERANCE_PCT % of generated (the same rule as the dashboard).
Each statement is its own version: a year printed in two statements is checked twice.

Everything here is ADVISORY and works on a graph passed in, so the evaluation can run it on
modified copies. Results are plain dicts and lists (JSON-ready).
"""
import csv
import json

from networkx.readwrite import json_graph

TOLERANCE_PCT = 2.0
# stream groups: BF slag is printed as one row up to the FY2023-24 statement, then as two subtypes
STREAMS = {"BF": ["Stream:BF_slag", "Stream:BF_slag_granulated", "Stream:BF_slag_aircooled"],
           "LD": ["Stream:LD_slag"]}
ITEMS = {"BF": {"BF Slag", "Granulated BF Slag", "Air Cooled BF Slag"}, "LD": {"LD Slag", "BOF LD Slag"}}
USE_TO_MEASURE = {"Use:Recycled": "recycled", "Use:Sold": "sold"}


# ----------------------------------------------------------------------------- loading
def load_graph(path):
    with open(path) as f:
        return json_graph.node_link_graph(json.load(f), multigraph=True, directed=True)


def load_form_v_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fact_id(u, v, k):
    return f"{u}|{v}|{k}"


def get_fact(G, fid):
    u, v, k = fid.rsplit("|", 2)
    return u, v, G.edges[u, v, int(k)]


# ----------------------------------------------------------------------------- versions
def version_of(e):
    return (e.get("fy"), e.get("statement_fy"), e.get("column"))


def stream_facts(G, stream, version):
    """Source facts for one stream group and one version (fy, statement_fy, column), by measure."""
    nodes = STREAMS[stream]
    out = {"generated": [], "recycled": [], "sold": []}
    for u, v, k, e in G.edges(keys=True, data=True):
        if version_of(e) != tuple(version):
            continue
        if e["relation"] == "PRODUCES" and v in nodes:
            out["generated"].append(fact_id(u, v, k))
        elif e["relation"] == "ROUTED_TO" and u in nodes and v in USE_TO_MEASURE:
            out[USE_TO_MEASURE[v]].append(fact_id(u, v, k))
    return out


def _totals(G, stream, version):
    return {m: sum(get_fact(G, f)[2]["quantity_t"] for f in fs) for m, fs in stream_facts(G, stream, version).items()}


def versions(G):
    """Each year's own statement (current-year column). A previous-year column is added as a separate
    version when no own statement exists for that year, or when its figures differ from the own one.
    Returns (versions, same_as_own) where same_as_own maps identical previous-year copies to their own version."""
    own, prev = set(), set()
    for _, _, e in G.edges(data=True):
        if e.get("fy") and e.get("statement_fy") and e.get("quantity_t") is not None:
            (own if e["column"] == "current" else prev).add(version_of(e))
    out = sorted(own)
    own_by_fy = {v[0]: v for v in own}
    same_as_own = {}
    for p in sorted(prev):
        o = own_by_fy.get(p[0])
        if o is None or any(_totals(G, s, p) != _totals(G, s, o) for s in STREAMS):
            out.append(p)
        else:
            same_as_own[p] = o
    return sorted(out, key=lambda v: (v[0], v[1])), same_as_own


# ----------------------------------------------------------------------------- notes from the Form V rows
def form_v_notes(rows, stream, version):
    """Rows the graph leaves out: values printed '-', rows not printed, and disposed tonnes."""
    if not rows:
        return []
    fy, sfy, col = version
    mine = [r for r in rows if r["statement_fy"] == sfy and r["column"] == col and r["item"] in ITEMS[stream]]
    notes = []
    gen_items = {r["item"] for r in mine if r["measure"] == "generated" and r["fy"] == fy}
    for m, label in (("recycled_in_plant", "recycled"), ("sold", "sold")):
        for it in sorted(gen_items):
            hit = [r for r in mine if r["measure"] == m and r["item"] == it and r["fy"] == fy]
            if not hit:
                notes.append(f"no '{it}' row printed under {label}; counted as 0")
            elif hit[0]["quantity_t"] in ("", None):
                notes.append(f"'{it}' {label} printed '-' (p{hit[0]['pdf_page']}); counted as 0, meaning UNVERIFIED")
    # disposed: matched by statement and column, not by the printed year (two 'Disposed' headers carry wrong years)
    for r in mine:
        if r["measure"] == "disposed" and r["quantity_t"] not in ("", None) and float(r["quantity_t"]) != 0:
            notes.append(f"'{r['item']}' disposed {r['raw_text']} t (PDF p{r['pdf_page']} / printed p{r['printed_page']}); "
                         "not in the graph and not in the gap")
    return notes


# ----------------------------------------------------------------------------- balance
def evidence(G, fids):
    fs = [get_fact(G, f)[2] for f in fids]
    if fs and all(e.get("visual_check") == "VISUAL_MATCH" for e in fs):
        return "visually checked (team confirmation pending)"
    return "text-extraction only"


def status(pct, tolerance=TOLERANCE_PCT):
    return "OK" if abs(pct) <= tolerance else "REVIEW"


def reading_interpretation(gen, rec, status_a, status_b, tolerance=TOLERANCE_PCT):
    """Per-reading view of one row. Gap B = gap A + recycled share, so both readings can be within
    tolerance only if the recycled share is at most 2 x tolerance. Above that, at least one reading is
    outside tolerance whatever the records say ("forced"), and a single combined flag tells nothing."""
    share = round(100 * rec / gen, 2) if gen else None
    forced = share is not None and share > 2 * tolerance
    a_ok, b_ok = status_a == "OK", status_b == "OK"
    code = "both" if a_ok and b_ok else "A_only" if a_ok else "B_only" if b_ok else "neither"
    text = {"both": "balanced under both readings",
            "A_only": "balanced under Reading A only (recycled separate from sold)",
            "B_only": "balanced under Reading B only (recycled inside sold)",
            "neither": "balanced under neither reading"}[code]
    if forced and code in ("A_only", "B_only"):
        other = "B" if code == "A_only" else "A"
        text += (f"; Reading {other} cannot balance by construction: recycled share {share:g} % exceeds "
                 f"2 x tolerance ({2 * tolerance:g} %)")
    return {"recycled_share_pct": share, "passes_reading_a": a_ok, "passes_reading_b": b_ok,
            "interpretation": code, "interpretation_text": text,
            "one_reading_forced_out": forced, "forced_threshold_pct": 2 * tolerance}


def balance_row(G, stream, version, rows=None, tolerance=TOLERANCE_PCT):
    """Flow conservation for one stream group and one version; None if nothing was generated."""
    fids = stream_facts(G, stream, version)
    if not fids["generated"]:
        return None
    q = lambda m: sum(get_fact(G, f)[2]["quantity_t"] for f in fids[m])
    gen, rec, sold = q("generated"), q("recycled"), q("sold")
    ga, gb = gen - rec - sold, gen - sold
    pa, pb = round(100 * ga / gen, 2), round(100 * gb / gen, 2)
    parts = len({get_fact(G, f)[1] for f in fids["generated"]})
    all_ids = fids["generated"] + fids["recycled"] + fids["sold"]
    fy, sfy, col = version
    sa, sb = status(pa, tolerance), status(pb, tolerance)
    return dict(stream=stream, fy=fy, statement_fy=sfy, column=col,
                generated_t=gen, recycled_t=rec, sold_t=sold, gap_a_t=ga, gap_b_t=gb,
                gap_a_pct=pa, gap_b_pct=pb, status_a=sa, status_b=sb,
                # combined rule, as on the dashboard: flagged if either reading is outside tolerance
                flagged=sa == "REVIEW" or sb == "REVIEW",
                **reading_interpretation(gen, rec, sa, sb, tolerance),
                basis="DERIVED (sum of %d printed rows per measure)" % parts if parts > 1 else "DERIVED",
                evidence=evidence(G, all_ids), notes=form_v_notes(rows, stream, version),
                fact_ids=fids, tolerance_pct=tolerance)


# ----------------------------------------------------------------------------- lineage
BASIS_RANK = {"OBSERVED": 0, "DERIVED": 1, "ASSUMED": 2}   # higher = weaker
PROV_FIELDS = ["source_doc", "source_file", "source_url", "source_sha256", "page", "printed_page",
               "printed_text", "basis", "visual_check", "visual_check_by", "visual_check_on", "match_note"]


def _fact_record(G, fid, role):
    u, v, e = get_fact(G, fid)
    rec = {"id": fid, "role": role, "relation": e["relation"], "from_id": u, "to_id": v,
           "from": G.nodes[u].get("name", u), "to": G.nodes[v].get("name", v),
           "fy": e.get("fy"), "statement_fy": e.get("statement_fy"), "column": e.get("column"),
           "quantity_t": e.get("quantity_t")}
    rec.update({k: e.get(k) for k in PROV_FIELDS})
    return rec


def weakest_basis(records):
    known = [r["basis"] for r in records if r.get("basis") in BASIS_RANK]
    if len(known) < len(records):
        return "MISSING"
    return max(known, key=BASIS_RANK.get) if known else "MISSING"


def lineage(G, stream, fy, statement_fy=None, column=None, rows=None):
    """Walk the graph for one stream group and year: the input facts (generated, recycled, sold), and
    the facts that connect them, found by traversal: SUBTYPE_OF links of split streams, the producing
    unit and the plant that HAS_UNIT it. One entry per statement version of that year."""
    if stream not in STREAMS:
        raise KeyError(f"unknown stream {stream!r}; use one of {sorted(STREAMS)}")
    vs, same = versions(G)
    wanted = [v for v in vs if v[0] == fy] + [p for p in same if p[0] == fy]
    if statement_fy:
        wanted = [v for v in wanted if v[1] == statement_fy and (column is None or v[2] == column)]
    out = []
    for v in sorted(wanted, key=lambda x: (x[1], x[2])):
        fids = stream_facts(G, stream, v)
        if not fids["generated"]:
            continue
        inputs = [_fact_record(G, f, "input: " + m) for m in ("generated", "recycled", "sold") for f in fids[m]]
        path, seen = [], set()
        stream_nodes = {r["to_id"] for r in inputs if r["role"] == "input: generated"} | \
                       {r["from_id"] for r in inputs if r["role"] != "input: generated"}
        for n in sorted(stream_nodes):                        # split streams -> their parent stream
            for _, parent, k, e in G.out_edges(n, keys=True, data=True):
                if e["relation"] == "SUBTYPE_OF" and (n, parent, k) not in seen:
                    seen.add((n, parent, k)); path.append(_fact_record(G, fact_id(n, parent, k), "entity match: subtype"))
        units = {r["from_id"] for r in inputs if r["role"] == "input: generated"}
        for unit in sorted(units):                            # producing unit -> plant
            for plant, _, k, e in G.in_edges(unit, keys=True, data=True):
                if e["relation"] == "HAS_UNIT" and (plant, unit, k) not in seen:
                    seen.add((plant, unit, k)); path.append(_fact_record(G, fact_id(plant, unit, k), "context: plant has unit"))
        row = balance_row(G, stream, v, rows)
        allf = inputs + path
        out.append({"stream": stream, "fy": v[0], "statement_fy": v[1], "column": v[2],
                    "identical_to_statement_fy": same[v][1] if v in same else None,
                    "result": {k: row[k] for k in ("generated_t", "recycled_t", "sold_t", "gap_a_t", "gap_b_t",
                                                   "gap_a_pct", "gap_b_pct", "status_a", "status_b", "flagged", "basis")},
                    "inputs": inputs, "path": path,
                    "weakest_basis_inputs": weakest_basis(inputs), "weakest_basis_path": weakest_basis(allf),
                    "result_basis": "DERIVED",
                    "inputs_all_visually_checked": all(r["visual_check"] == "VISUAL_MATCH" for r in inputs),
                    "path_all_visually_checked": all(r["visual_check"] == "VISUAL_MATCH" for r in allf)})
    return out


# ----------------------------------------------------------------------------- validators
REQUIRED_PROV = ["source_doc", "source_file", "source_sha256", "page", "printed_page", "printed_text", "basis"]
REQUIRED_QTY = ["fy", "statement_fy", "column", "quantity_t", "unit"]
EXPECTED_UNIT = "t"
# Unit plausibility: a stream/measure total more than this many times above or below its median over all
# versions is reported as a possible unit slip. ASSUMED threshold. It was set to 100 after seeing that the
# clean data's widest spread is BF recycled (288 t to 24,000 t; at most about 28x from its median), and
# before the injected-error evaluation was run.
UNIT_RATIO = 100.0


def _v(validator, message, **where):
    return {"validator": validator, "message": message, **where}


def validate(G, rows=None, tolerance=TOLERANCE_PCT, unit_ratio=UNIT_RATIO):
    """Validators over the graph and the balance. Returns {"violations": [...], "summary": {...}}.
    A flagged balance row is not a violation: it is the check working. A violation is a fact or a
    stream-year that the check cannot be trusted on."""
    out = []
    # 1. required provenance on every fact
    for u, v, k, e in G.edges(keys=True, data=True):
        fid = fact_id(u, v, k)
        miss = [f for f in REQUIRED_PROV if e.get(f) in (None, "")]
        if e.get("basis") not in BASIS_RANK:
            miss.append("basis (not OBSERVED/DERIVED/ASSUMED)")
        if e.get("quantity_t") is not None:
            miss += [f for f in REQUIRED_QTY if e.get(f) in (None, "")]
        if miss:
            out.append(_v("provenance", "missing: " + ", ".join(sorted(set(miss))), fact_id=fid))
    # 2. non-negative tonnages, 3a. explicit unit
    for u, v, k, e in G.edges(keys=True, data=True):
        q = e.get("quantity_t")
        if q is None:
            continue
        fid = fact_id(u, v, k)
        if not isinstance(q, (int, float)) or q < 0:
            out.append(_v("non_negative", f"quantity {q!r} is negative or not a number", fact_id=fid))
        if e.get("unit") not in (None, "") and e.get("unit") != EXPECTED_UNIT:
            out.append(_v("unit", f"unit {e.get('unit')!r}, expected {EXPECTED_UNIT!r}", fact_id=fid))
    # 3b. unit plausibility: totals far from the same stream/measure's median across versions
    vs, _ = versions(G)
    for s in STREAMS:
        for m in ("generated", "recycled", "sold"):
            tot = {v: sum(get_fact(G, f)[2]["quantity_t"] for f in stream_facts(G, s, v)[m]) for v in vs}
            vals = sorted(x for x in tot.values() if x > 0)
            if len(vals) < 3:
                continue
            med = vals[len(vals) // 2] if len(vals) % 2 else (vals[len(vals) // 2 - 1] + vals[len(vals) // 2]) / 2
            for v, x in tot.items():
                if x > 0 and (x / med > unit_ratio or med / x > unit_ratio):
                    out.append(_v("unit_plausibility", f"{s} {m} {x:,.0f} t is {x / med:,.1f}x the median {med:,.0f} t "
                                  f"over {len(vals)} versions (possible unit slip; threshold {unit_ratio:g}x, ASSUMED)",
                                  stream=s, fy=v[0], statement_fy=v[1], column=v[2]))
    # 4. every stream-year flow either balances within tolerance or is flagged; nothing is left unevaluated
    results = balance(G, rows, tolerance)["results"]
    evaluated = {(r["stream"], r["fy"], r["statement_fy"], r["column"]) for r in results}
    for v in vs:
        for s in STREAMS:
            f = stream_facts(G, s, v)
            if (f["recycled"] or f["sold"]) and (s, *v) not in evaluated:
                out.append(_v("balance", "recycled/sold recorded but no generated figure: flow cannot be balanced",
                              stream=s, fy=v[0], statement_fy=v[1], column=v[2]))
    for r in results:
        where = dict(stream=r["stream"], fy=r["fy"], statement_fy=r["statement_fy"], column=r["column"])
        if r["generated_t"] == 0:
            out.append(_v("balance", "generated is 0: gap % undefined", **where))
        outside = abs(r["gap_a_pct"]) > tolerance or abs(r["gap_b_pct"]) > tolerance
        if outside != r["flagged"]:
            out.append(_v("balance", "gap outside tolerance but not flagged (engine error)", **where))
    for u, v, k, e in G.edges(keys=True, data=True):           # entity-match links must point at a stream
        if e["relation"] == "SUBTYPE_OF" and G.nodes[v].get("type") != "Stream":
            out.append(_v("balance", "SUBTYPE_OF target is not a stream", fact_id=fact_id(u, v, k)))
    names = ["provenance", "non_negative", "unit", "unit_plausibility", "balance"]
    return {"violations": out,
            "summary": {"facts": G.number_of_edges(), "stream_years_evaluated": len(results),
                        "balanced_within_tolerance": sum(not r["flagged"] for r in results),
                        "flagged": sum(r["flagged"] for r in results),
                        "violations_by_validator": {n: sum(x["validator"] == n for x in out) for n in names},
                        "unit_ratio_threshold": unit_ratio, "tolerance_pct": tolerance}}


# ----------------------------------------------------------------------------- competing explanations
def explanations(r, results, same, tolerance=TOLERANCE_PCT):
    """Competing explanations for a flagged row, as data. The engine never picks one: each entry says
    what extra fact would separate it from the others."""
    key = lambda x: (x["fy"], x["statement_fy"], x["column"])
    readings = [{"reading": lab, "gap_pct": p, "direction": "drawdown" if p < 0 else "build-up"}
                for lab, p, st in (("A", r["gap_a_pct"], r["status_a"]), ("B", r["gap_b_pct"], r["status_b"])) if st == "REVIEW"]
    others = [{"statement_fy": x["statement_fy"], "column": x["column"], "identical_figures": False,
               "generated_t": x["generated_t"], "recycled_t": x["recycled_t"], "sold_t": x["sold_t"],
               "gap_a_pct": x["gap_a_pct"], "gap_b_pct": x["gap_b_pct"]}
              for x in results if x["stream"] == r["stream"] and x["fy"] == r["fy"] and key(x) != key(r)]
    others += [{"statement_fy": p[1], "column": p[2], "identical_figures": True}
               for p, o in same.items() if o == key(r)]
    return [
        {"id": "a", "name": "stock change",
         "meaning": "drawdown: earlier years' stock sold or recycled this year; build-up: slag stockpiled, not yet sold or recycled",
         "readings": readings,
         "separating_fact": "opening and closing slag stock for the year",
         "status": "UNVERIFIED: Form V reports no stockpile figure"},
        {"id": "b", "name": "recycled tonnes counted inside sold",
         "meaning": "the same tonnes are reported under both recycled and sold",
         "separating_fact": "a statement of whether 'sold' includes in-plant recycling (filing definition or plant confirmation)",
         "arithmetic": {"gap_b_pct": r["gap_b_pct"], "within_tolerance": abs(r["gap_b_pct"]) <= tolerance,
                        "note": "Reading B is this explanation's arithmetic; it does not confirm the explanation"},
         "status": "open"},
        {"id": "c", "name": "different printed values across statements",
         "meaning": "another statement prints different figures for the same year; the filings do not give a reason",
         "other_versions": others,
         "separating_fact": "the same year's figures in another statement, and a visual check of each printed page",
         "status": "open" if others else "open: no other statement for this year in the graph"},
    ]


def balance(G, rows=None, tolerance=TOLERANCE_PCT):
    """Every stream group in every version. Returns {"results": [...], "same_as_own": [...]}.
    Flagged results carry "explanations" (competing, no verdict) and "verdict": None."""
    vs, same = versions(G)
    results = []
    for v in vs:
        for s in STREAMS:
            r = balance_row(G, s, v, rows, tolerance)
            if r:
                results.append(r)
    for r in results:
        r["explanations"] = explanations(r, results, same, tolerance) if r["flagged"] else []
        r["verdict"] = None   # by design: the engine lists explanations and never selects one
    return {"results": results,
            "same_as_own": [{"fy": p[0], "statement_fy": p[1], "column": p[2], "same_as_statement_fy": o[1]}
                            for p, o in sorted(same.items())]}
