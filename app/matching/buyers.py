"""Potential buyers and industries for three by-product groups (page "Potential buyers" of /platform).

Joins two evidence sets: data/matching/pathways.csv (Phase 7 part 8; grouped by data/matching/buyer_roles.csv) and
data/matching/buyer_records.csv (public documents read on 2026-12-17). The matching rules of RESEARCH_NOTES M1 hold:
evidence class first, then alphabetical order; no score, no ranking, no price; a lead stays a name only. A record says that
a company uses or processes this KIND of material. Some records name a supplier plant or an agreement (for example the
MoUs in the April to September 2020 compliance report); they describe that period and are not proof of present demand.
"""
from . import engine as E

GROUPS = [
    {"id": "bf_slag", "title": "BF slag", "families": ["bf_slag"], "materials": ["bf_slag"],
     "gap": "Most documents do not name the steel plant the slag comes from."},
    {"id": "ld_slag", "title": "LD slag", "families": ["bof_slag"], "materials": ["ld_slag"],
     "gap": "Fewer outside users are documented than for BF slag. Several documents say steel slag without giving the type."},
    {"id": "iron_bearing", "title": "Dust, sludge and mill scale", "families": ["dust_sludge", "mill_scale"], "materials": None,
     "gap": "No outside company is named in the documents read. Steel plants mostly report using these materials themselves."},
]
ROLES = ["uses", "processes", "own_reuse"]
ROLE_TEXT = {"uses": "uses", "processes": "processes", "own_reuse": "reuses or processes its own"}
CLASS_TEXT = {"mill_scale": "mill scale", "dust_sludge": "dust and sludge"}
DISCLAIMER = ("Potential buyers are companies whose public documents show that they use or process this kind of material. "
              "Where a document names a steel plant or an agreement, it describes the period shown, not today. "
              "Demand, specification and distance must be checked with the company.")
PENDING = "pending (team)"


def sources():
    return {s["source_id"]: s for s in E._rows("buyer_sources.csv")}


def records():
    """All non-lead records of both evidence sets in one shape."""
    src, vis = sources(), E.visual_status()
    roles = {r["pathway_id"]: r for r in E._rows("buyer_roles.csv")}
    out = []
    for p in E.records():
        r = roles.get(p["pathway_id"])
        if r is None:
            continue                                                      # leads: names only, see leads()
        out.append({"record_id": p["pathway_id"], "group": r["group"], "industry": r["industry"], "role": r["role"],
                    "company": p["company"], "material_class": p["material_class"], "use": p["pathway"],
                    "evidence_class": p["evidence_class"], "evidence_period": r["evidence_period"],
                    "visual_check": vis.get(p["pathway_id"], PENDING),
                    **{k: p[k] for k in ("quote", "context_quote", "document", "url", "pdf_page", "printed_page",
                                         "retrieved_on", "sha256", "note")}})
    for b in E._rows("buyer_records.csv"):
        s = src[b["source_id"]]
        out.append({**{k: v for k, v in b.items() if k != "source_id"}, "document": s["title"], "url": s["url"],
                    "retrieved_on": s["retrieved_on"], "sha256": s["sha256"], "visual_check": PENDING})
    return out


def requirements():
    src = sources()
    return [{**{k: v for k, v in r.items() if k != "source_id"}, "document": src[r["source_id"]]["title"],
             "url": src[r["source_id"]]["url"]} for r in E._rows("buyer_requirements.csv")]


def leads():
    """Names with no evidence in either evidence set."""
    known = {r["company"] for r in records()}
    return sorted({r["company"] for r in E.records() if r["evidence_class"] == "UNVERIFIED_LEAD"} - known, key=str.lower)


def generated(G, group, period=None):
    """Generated quantities (direction out) of a group's materials in the latest period of the upload, or in the given
    period. Each reported value is listed as it stands: nothing is added up, because names can overlap."""
    rows = {}
    for _, v, e in G.edges(data=True):
        a = G.nodes[v]
        if a.get("kind") != "stream" or e.get("direction") != "out" or e.get("quantity") is None:
            continue
        if a.get("family") not in group["families"] or (group["materials"] and a.get("material_key") not in group["materials"]):
            continue
        if period and e.get("period") != period:
            continue
        key = (a["label"], e.get("period"), e["quantity"], e.get("unit"))
        rows.setdefault(key, {"name": a["label"], "period": e.get("period"), "quantity": e["quantity"], "unit": e.get("unit"),
                              "basis": e.get("basis"), "source_doc": e.get("source_doc"), "page": e.get("page"), "note": e.get("note"), "flow": e.get("fact_id")})
    if not rows:
        return []
    last = max(str(r["period"]) for r in rows.values())
    return sorted((r for r in rows.values() if str(r["period"]) == last), key=lambda r: (r["name"].lower(), r["quantity"]))


def _why(company, recs, names):
    best = recs[0]
    mat = CLASS_TEXT.get(best["material_class"], best["material_class"])
    if best["evidence_class"] == "POTENTIAL_RECIPIENT":
        said = f"{best['document']} lists {company} as a producer in a relevant industry, but does not say that it takes {mat}"
    else:
        said = f"{best['document']} shows that {company} {ROLE_TEXT[best['role']]} {mat} ({best['use']})"
    return said + (f". This upload contains {', '.join(names)}." if names else ". This upload has no material of this group.")


def buyers(G=None, period=None):
    recs, req, groups = records(), requirements(), []
    for g in GROUPS:
        names = sorted({a["label"] for _, a in G.nodes(data=True) if a.get("kind") == "stream" and a.get("family") in g["families"]
                        and (not g["materials"] or a.get("material_key") in g["materials"])}) if G is not None else []
        by = {}
        for r in recs:
            if r["group"] == g["id"]:
                by.setdefault((r["role"], r["company"]), []).append(r)
        companies = []
        for (role, company), rs in by.items():
            if any(r["evidence_class"] != "POTENTIAL_RECIPIENT" for r in rs):
                rs = [r for r in rs if r["evidence_class"] != "POTENTIAL_RECIPIENT"]      # a stronger document replaces it
            rs.sort(key=lambda r: (E.TIERS.index(r["evidence_class"]), r["record_id"]))
            companies.append({"company": company, "role": role, "industry": rs[0]["industry"], "evidence_class": rs[0]["evidence_class"],
                              "materials": sorted({CLASS_TEXT.get(r["material_class"], r["material_class"]) for r in rs}),
                              "uses": list(dict.fromkeys(r["use"] for r in rs)),
                              "evidence_periods": list(dict.fromkeys(r["evidence_period"] for r in rs)),
                              "why": _why(company, rs, names), "records": rs})
        companies.sort(key=lambda c: (ROLES.index(c["role"]), E.TIERS.index(c["evidence_class"]), c["company"].lower()))
        groups.append({"id": g["id"], "title": g["title"], "names_in_upload": names,
                       "generated": generated(G, g, period) if G is not None else [], "companies": companies,
                       "requirements": [r for r in req if r["group"] == g["id"]], "gap": g["gap"]})
    return {"groups": groups, "leads": leads(), "disclaimer": DISCLAIMER, "score": None,
            "order": "Ordered by strength of evidence, then alphabetically. Not a ranking of companies."}
