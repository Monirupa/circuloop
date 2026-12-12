"""Coverage of the catalogue process families by an upload's network (computed at runtime, never stored).

For each family: status complete / partial / none, the data fields present and missing, the periods covered, and
the weakest basis among the facts used (OBSERVED > DERIVED > ASSUMED, the project's rule from app/consistency.py).
Families with no data keep their (empty) family node in the network, marked status "none" and "data needed".
"""
from catalog import UNIT_OF_KIND, load_catalog
from consistency import weakest_basis

FACT_RELATIONS = {"PRODUCES": "out", "RECEIVES": "in", "SUPPLIES": "in", "EXPORTS": "in", "STOCK_CHANGE": "stock"}


def _field_facts(G, family, key, direction, unit):
    hits = []
    for u, v, k, e in G.edges(keys=True, data=True):
        if not e.get("printed") or e.get("direction") != direction or e.get("unit") != unit:
            continue
        mat = G.nodes.get(f"mat:{e['material']}", {})
        if mat.get("family") == family and mat.get("material_key") == key:
            hits.append(e)
    return hits


def network_coverage(G, catalog=None, mark_nodes=True):
    cat = catalog or load_catalog()
    out = []
    for p in cat.processes:
        present, missing, used, periods = [], [], [], set()
        for fld in p.data_fields_needed:
            unit = UNIT_OF_KIND[fld.unit_kind]
            hits = _field_facts(G, p.id, fld.material, fld.direction, unit)
            item = {"material": fld.material, "direction": fld.direction, "unit": unit}
            if hits:
                fper = sorted({h["period"] for h in hits})
                present.append({**item, "facts": len(hits), "periods": fper})
                used += hits
                periods |= set(fper)
            else:
                missing.append(item)
        status = "complete" if not missing else "none" if not present else "partial"
        row = {"family": p.id, "name": p.name, "status": status,
               "fields_present": present, "fields_missing": missing,
               "periods_covered": sorted(periods),
               "periods_with_all_fields": sorted(set.intersection(*[set(x["periods"]) for x in present])) if status == "complete" else [],
               "weakest_basis": weakest_basis([{"basis": h["basis"]} for h in used]) if used else None,
               "facts_used": len(used), "data_needed": status != "complete",
               "family_only_materials": sorted(a.get("label") for _, a in G.nodes(data=True)
                                               if a.get("kind") == "stream" and a.get("family") == p.id and a.get("family_only_alias"))}
        out.append(row)
        if mark_nodes and f"family:{p.id}" in G:
            G.nodes[f"family:{p.id}"].update(status=status, data_needed=status != "complete",
                                             label_status="data needed" if status == "none" else status)
    return out
