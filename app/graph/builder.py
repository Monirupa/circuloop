"""Build the process flow network from canonical facts (any upload; nothing plant-specific in this code).

build_network(facts) -> networkx.MultiDiGraph

Nodes (attribute "kind"):
  process   one per upload process_id ("proc:<process_id>"); kind "route" if it matches a catalogue reuse route
  stream    one per material ("mat:<material>")
  boundary  explicit source or sink for flows crossing the plant boundary ("boundary:<name>")
  stock     stock held at a process ("stock:<process_id>")
  family    one per catalogue process family ("family:<id>"), present even when the upload has no data for it

Edges: one per fact (printed=True), carrying quantity, unit, period, basis, source_doc, page, note and the row
number in the canonical facts (row 1 = first fact). Derived values are separate edges with basis DERIVED and
derived_from = the fact ids they were computed from. Structural edges (BELONGS_TO) carry no quantity.

  direction out at a process            proc -> mat        PRODUCES
  direction in  at a process            mat  -> proc       RECEIVES
  direction in  declared as boundary    boundary -> proc   SUPPLIES   (catalogue data field with boundary: source,
                                                                       or process_id written as "boundary:<name>")
  direction out at "boundary:<name>"    boundary -> mat    SUPPLIES   (material enters from outside)
  direction in  at "boundary:<name>"    mat -> boundary    EXPORTS    (material leaves the plant)
  direction stock                       proc -> stock      STOCK_CHANGE
  DERIVED gap per (source, period, material, unit), when the stream has producers and receivers:
      produced > received:  mat -> boundary:unaccounted          UNACCOUNTED      (gap)
      produced < received:  boundary:unexplained_excess -> mat   UNEXPLAINED_EXCESS (-gap)

Entity matching is rule-based and explicit: a material matches a catalogue material when its normalised name is in
that material's "match" list; a process_id matches when its normalised form equals a catalogue process or route id.
Everything else is returned in graph["unmatched"]; nothing is matched by similarity. An "in" fact with no producer
of that material and no boundary declaration is listed in graph["unexplained_inputs"], not assigned anywhere.

Receiving-process roles for the slag two-reading check (recycled / sold) come from explicit keyword rules on the
process_id (ROLE_RULES); every assignment and its rule is returned in graph["roles"].

The builder never writes to data/kg.json; for an upload the network is saved under uploads/<id>/network.json.
"""
import csv
import json
import re
from collections import defaultdict

import networkx as nx
from networkx.readwrite import json_graph

from catalog import load_catalog

ROLE_RULES = {   # role -> whole words (after normalising) that mark a receiving process with that role
    "recycled": ["recycled", "recycling", "recycle", "reused", "reuse", "reutilised", "reutilized", "re utilised", "re utilized", "in plant"],
    "sold": ["sold", "sale", "sales", "dispatched", "dispatch", "exported", "export"],
}


def norm(s):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", str(s).lower()).split())


def _as_dict(f):
    d = f if isinstance(f, dict) else f.model_dump()
    d = dict(d)
    d["quantity"] = float(d["quantity"])
    return d


def load_canonical_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r["quantity"] = float(r["quantity"])
        for k in ("page", "note"):
            r[k] = r.get(k) or None
    return rows


def role_of(process_id):
    n = f" {norm(process_id)} "
    for role, words in ROLE_RULES.items():
        for w in words:
            if f" {w} " in n:
                return role, f"process_id contains '{w}'"
    return None, None


def build_network(facts, catalog=None):
    cat = catalog or load_catalog()
    facts = [_as_dict(f) for f in facts]
    G = nx.MultiDiGraph()
    fam_ids = {p.id for p in cat.processes}
    route_to_family = {r.id: p.id for p in cat.processes for r in p.reuse_routes}
    mat_index = {}                       # normalised name -> (family id, material key)
    for p in cat.processes:
        for key, names in p.match.items():
            for n in names:
                mat_index.setdefault(norm(n), (p.id, key))
    fam_alias = {norm(a): p.id for p in cat.processes for a in p.family_aliases}   # family-only: no material key
    boundary_fields = {}                 # (family, material key, direction) -> (source|sink, name)
    for p in cat.processes:
        for fld in p.data_fields_needed:
            if fld.boundary:
                boundary_fields[(p.id, fld.material, fld.direction)] = (fld.boundary, fld.boundary_name or fld.material)

    for p in cat.processes:              # family nodes exist whether or not the upload has data for them
        G.add_node(f"family:{p.id}", kind="family", label=p.name, family=p.id, viz=p.viz.model_dump())

    unmatched = {"materials": set(), "process_ids": set()}
    roles, unexplained = {}, []

    def add_node(nid, **attrs):
        if nid not in G:
            G.add_node(nid, **attrs)

    def material_node(m):
        nid = f"mat:{m}"
        hit = mat_index.get(norm(m))
        if nid not in G:
            fam_only = None if hit else fam_alias.get(norm(m))
            G.add_node(nid, kind="stream", label=m, family=hit[0] if hit else fam_only, material_key=hit[1] if hit else None,
                       family_only_alias=bool(fam_only))
            if hit:
                G.add_edge(nid, f"family:{hit[0]}", relation="BELONGS_TO", basis="DERIVED", printed=False,
                           rule="material name in the catalogue match list")
            elif fam_only:
                G.add_edge(nid, f"family:{fam_only}", relation="BELONGS_TO", basis="DERIVED", printed=False,
                           rule="family-only alias in the catalogue: same family, not the same item; its own series")
            else:
                unmatched["materials"].add(m)
                # shown as one "unclassified" group: not dropped, not given a family (user decision 2026-12-12;
                # a domain expert should classify these names)
                if "group:unclassified" not in G:
                    G.add_node("group:unclassified", kind="group", label="unclassified (no catalogue family; needs a domain expert)")
                G.add_edge(nid, "group:unclassified", relation="IN_GROUP", basis="DERIVED", printed=False,
                           rule="material name matches no catalogue name or family alias")
        return nid

    def process_node(pid):
        nid = f"proc:{pid}"
        if nid not in G:
            n = norm(pid).replace(" ", "_")
            fam = n if n in fam_ids else route_to_family.get(n)
            kind = "route" if n in route_to_family else "process"
            role, rule = role_of(pid)
            G.add_node(nid, kind=kind, label=pid, family=fam, catalogue_id=n if (n in fam_ids or n in route_to_family) else None, role=role)
            if role:
                roles[pid] = {"role": role, "rule": rule}
            if fam is None:
                unmatched["process_ids"].add(pid)
            else:
                G.add_edge(nid, f"family:{fam}", relation="BELONGS_TO", basis="DERIVED", printed=False,
                           rule="process_id equals a catalogue process or route id")
        return nid

    producers = defaultdict(set)         # (period, material) with an "out" fact somewhere
    for f in facts:
        if f["direction"] == "out":
            producers[(f["period"], f["material"])].add(f["process_id"])

    for i, f in enumerate(facts, start=1):
        fid = f"r{i}"
        attrs = dict(fact_id=fid, row=i, printed=True, material=f["material"], direction=f["direction"],
                     quantity=f["quantity"], unit=f["unit"], period=f["period"], basis=f["basis"],
                     source_doc=f["source_doc"], page=f.get("page"), note=f.get("note"), process_id=f["process_id"])
        pid, d = f["process_id"], f["direction"]
        if pid.startswith("boundary:"):
            b = f"boundary:{pid.split(':', 1)[1] or 'unnamed'}"
            add_node(b, kind="boundary", label=pid, declared_by="upload process_id")
            m = material_node(f["material"])
            if d == "out":
                G.add_edge(b, m, key=fid, relation="SUPPLIES", **attrs)
            elif d == "in":
                G.add_edge(m, b, key=fid, relation="EXPORTS", **attrs)
            else:
                G.add_edge(b, f"stock:{pid}", key=fid, relation="STOCK_CHANGE", **attrs)
                add_node(f"stock:{pid}", kind="stock", label=f"stock at {pid}")
            continue
        p = process_node(pid)
        if d == "out":
            G.add_edge(p, material_node(f["material"]), key=fid, relation="PRODUCES", **attrs)
        elif d == "stock":
            s = f"stock:{pid}"
            add_node(s, kind="stock", label=f"stock at {pid}")
            G.add_edge(p, s, key=fid, relation="STOCK_CHANGE", **attrs)
        else:   # in
            hit = mat_index.get(norm(f["material"]))
            decl = boundary_fields.get((hit[0], hit[1], "in")) if hit else None
            m = material_node(f["material"])
            if decl and decl[0] == "source":
                b = f"boundary:{decl[1]}"
                add_node(b, kind="boundary", label=decl[1], declared_by=f"catalogue data field {hit[0]}/{hit[1]}")
                G.add_edge(b, p, key=fid, relation="SUPPLIES", **attrs)
            else:
                G.add_edge(m, p, key=fid, relation="RECEIVES", **attrs)
                if (f["period"], f["material"]) not in producers:
                    unexplained.append({"fact_id": fid, "row": i, "period": f["period"], "material": f["material"],
                                        "process_id": pid, "reason": "received, but no process produces this material in this "
                                        "period and no boundary is declared for it"})

    _add_derived_gaps(G)
    G.graph.update(unmatched={k: sorted(v) for k, v in unmatched.items()}, roles=roles,
                   unclassified=sorted(unmatched["materials"]),
                   unexplained_inputs=unexplained, facts=len(facts),
                   note="Entity matching is exact on normalised names; anything else is listed as unmatched.")
    return G


def _add_derived_gaps(G):
    groups = defaultdict(lambda: {"out": [], "in": [], "stock": []})
    for u, v, k, e in G.edges(keys=True, data=True):
        if not e.get("printed") or e["relation"] not in ("PRODUCES", "RECEIVES", "EXPORTS"):
            continue
        side = "out" if e["relation"] == "PRODUCES" else "in"
        groups[(e["source_doc"], e["period"], e["material"], e["unit"])][side].append((k, e["quantity"]))
    for (src, period, material, unit), g in groups.items():
        if not g["out"] or not g["in"]:
            continue
        gap = sum(q for _, q in g["out"]) - sum(q for _, q in g["in"])
        if gap == 0:
            continue
        m = f"mat:{material}"
        attrs = dict(printed=False, basis="DERIVED", quantity=abs(gap), unit=unit, period=period, material=material,
                     source_doc=src, derived_from=[k for k, _ in g["out"] + g["in"]],
                     rule="produced minus received for this source, period and material")
        key = f"d:{src}|{period}|{material}|{unit}"
        if gap > 0:
            G.add_node("boundary:unaccounted", kind="boundary", label="unaccounted (DERIVED)", declared_by="builder")
            G.add_edge(m, "boundary:unaccounted", key=key, relation="UNACCOUNTED", fact_id=key, **attrs)
        else:
            G.add_node("boundary:unexplained_excess", kind="boundary", label="recorded beyond production (DERIVED)", declared_by="builder")
            G.add_edge("boundary:unexplained_excess", m, key=key, relation="UNEXPLAINED_EXCESS", fact_id=key, **attrs)


def to_json(G):
    return json_graph.node_link_data(G, edges="edges")


def from_json(d):
    return json_graph.node_link_graph(d, multigraph=True, directed=True, edges="edges")


def save_network(G, path):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(to_json(G), fh, indent=1)
