"""By-product matching (Phase 7 part 8, M4). Rules: RESEARCH_NOTES M1. Advisory and evidence-based.

For a stream of an upload, return documented pathways (data/matching/pathways.csv) grouped by evidence class, then
alphabetically, each with the four criteria as met / not met / unknown and the reason, the evidence record, and an
explanation built only from record fields. No numeric score, no weights, no ranking of companies, no price or purchase
language. Properties the user did not supply stay unknown; nothing is filled from defaults. Coordinates are never
looked up. It is never claimed that a company takes a particular plant's material.
"""
import csv
from pathlib import Path

from graph.builder import norm

ROOT = Path(__file__).resolve().parent.parent.parent
M = ROOT / "data" / "matching"
TIERS = ["CONFIRMED_PATHWAY", "PROCESSING_PARTNER", "POTENTIAL_RECIPIENT", "UNVERIFIED_LEAD"]
DISCLAIMER = ("Advisory and evidence-based: a documented pathway says that a company uses or processes this KIND of material. "
              "It does not say that the company takes this plant's material.")


def _rows(name):
    with open(M / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def records():
    return _rows("pathways.csv")


def specs():
    return _rows("specs.csv")


def rules():
    return _rows("material_pathway_rules.csv")


def visual_status():
    return {r["pathway_id"]: r["visual_check"] for r in _rows("pathway_visual_checks.csv")}


def material_classes(G, stream):
    """Material classes of a stream, from the catalogue family and the printed item names. stream may be a printed
    material name, a catalogue material key or a family id. Returns (classes, printed names) or None if not in upload."""
    names = [a["label"] for _, a in G.nodes(data=True) if a.get("kind") == "stream" and
             (a["label"] == stream or a.get("material_key") == stream or a.get("family") == stream)]
    if not names:
        return None
    classes = set()
    for n in names:
        a = G.nodes[f"mat:{n}"]
        k = norm(n)
        if a.get("family") == "bf_slag" and a.get("material_key") == "bf_slag":
            classes.add("BF slag")
            if "granulated" in k:
                classes.add("granulated BF slag")
            if "air cooled" in k:
                classes.add("air-cooled BF slag")
        elif a.get("family") == "bof_slag" and a.get("material_key") == "ld_slag":
            classes.add("LD (BOF) slag")
        elif a.get("family"):
            classes.add(a["family"])
        else:
            classes.add(f"unclassified: {n}")
    return sorted(classes), sorted(names)


def _is_slag(classes):
    return any("slag" in c.lower() for c in classes)


def criteria(rec, classes, props):
    """Four criteria; each met / not met / unknown with its reason. No number is produced."""
    mc = rec["material_class"]
    if rec["evidence_class"] == "UNVERIFIED_LEAD":
        comp = ("unknown", "lead only: not found in documents read, so no material is documented")
    elif rec["evidence_class"] == "POTENTIAL_RECIPIENT" and mc in classes:
        comp = ("unknown", "a relevant process is documented, but no document read says this company takes this material")
    elif mc in classes:
        comp = ("met", f"the cited document links {mc} to {rec['pathway']}, and this stream includes {mc}")
    elif mc == "slag (type not stated)" and _is_slag(classes):
        comp = ("unknown", "the document does not state which slag type is used")
    else:
        comp = ("not met", f"the cited document covers {mc}, not this stream's material ({', '.join(classes)})")
    sp = [s for s in specs() if s["material"] in {mc} | set(classes) or ("LD" in s["material"] and "LD (BOF) slag" in classes)
          or ("BOF" in s["material"] and "LD (BOF) slag" in classes)]
    if sp:
        req = "; ".join(f"{s['requirement']} ({s['source']}, PDF p. {s['pdf_page']})" for s in sp)
        proc = ("unknown", f"documented requirement: {req}; no numeric limit is documented, so this material cannot be compared"
                + ("" if props.get("free_lime") is None else " (a free-lime value was supplied but there is no documented limit to compare it with)"))
    else:
        proc = ("unknown", "no documented recipient requirement for this material in the documents read")
    if props.get("lat") is not None and props.get("lon") is not None:
        logi = ("unknown", "generator coordinates supplied, but no document read gives the recipient's coordinates; none is looked up or guessed")
    else:
        logi = ("unknown", "coordinates not supplied for both generator and recipient; none is looked up or guessed")
    qty = ("unknown", "no recipient capacity for this material is documented in the documents read")
    return [{"criterion": n, "status": s, "reason": r} for n, (s, r) in
            zip(("material compatibility", "processing requirements", "logistics", "quantity"), (comp, proc, logi, qty))]


def explanation(rec, crit):
    if rec["evidence_class"] == "UNVERIFIED_LEAD":
        return f"{rec['company']} ({rec['evidence_class']}): {rec['note'].rstrip('.')}."
    where = f"{rec['document']}" + (f", PDF page {rec['pdf_page']} (printed {rec['printed_page']})" if rec["pdf_page"] else " (HTML page)")
    return (f"{rec['company']} ({rec['evidence_class']}) for {rec['pathway']}: {where} says \"{rec['quote']}\". "
            f"Material compatibility: {crit[0]['status']}.")


def match(G, stream, props=None):
    props = {k: v for k, v in (props or {}).items() if v is not None}
    mc = material_classes(G, stream)
    if mc is None:
        raise KeyError(f"stream {stream!r} is not in this upload")
    classes, names = mc
    vis = visual_status()
    groups = {t: [] for t in TIERS}
    for rec in records():
        crit = criteria(rec, classes, props)
        if rec["evidence_class"] != "UNVERIFIED_LEAD" and crit[0]["status"] == "not met":
            continue                                                  # other materials are not listed for this stream
        groups[rec["evidence_class"]].append({
            "pathway_id": rec["pathway_id"], "company": rec["company"], "evidence_class": rec["evidence_class"],
            "material_class": rec["material_class"], "pathway": rec["pathway"], "criteria": crit,
            "evidence": {k: rec[k] for k in ("quote", "document", "url", "pdf_page", "printed_page", "retrieved_on", "sha256", "note")},
            "visual_check": vis.get(rec["pathway_id"], "not applicable (lead)"), "explanation": explanation(rec, crit)})
    for t in TIERS:
        groups[t].sort(key=lambda x: (x["company"].lower(), x["pathway_id"]))
    return {"stream": stream, "printed_names": names, "material_classes": classes,
            "properties_supplied": sorted(props), "tiers": [{"evidence_class": t, "pathways": groups[t]} for t in TIERS],
            "rules": [r for r in rules() if r["material_class"] in classes],
            "disclaimer": DISCLAIMER, "score": None,
            "note": "No numeric match score, no weights, no ranking of companies; unknown criteria stay unknown."}


def why(G, stream, pathway_id, props=None):
    res = match(G, stream, props)
    for t in res["tiers"]:
        for p in t["pathways"]:
            if p["pathway_id"] == pathway_id:
                return {"stream": stream, "pathway": p, "tier_reason": f"shown in tier {p['evidence_class']} because its evidence "
                        f"class is {p['evidence_class']}; within a tier, entries are alphabetical (no ranking)",
                        "rules": res["rules"], "disclaimer": DISCLAIMER}
    raise KeyError(f"pathway {pathway_id!r} is not listed for stream {stream!r}")
