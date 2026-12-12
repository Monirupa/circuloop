"""Export the knowledge graph's quantity facts (data/kg.json) as an upload in the canonical schema.

Values, pages and bases are read from the graph, never retyped. One row per quantity fact:
    PRODUCES  unit -> stream  : process_id = unit node, material = stream name, direction = out
    ROUTED_TO stream -> use   : process_id = use node,  material = stream name, direction = in
    quantity, unit (t), basis, source_doc and page (PDF page) as stored on the fact; the note keeps the
    statement, column, printed page, printed text and visual-check status.
Facts without a quantity (HAS_UNIT, SUBTYPE_OF) are not exported.
Then the round trip is checked: the CSV is read back through the ingest mapping and compared fact by fact.

Run from the project folder:   .\\venv\\Scripts\\python.exe -I scripts\\make_sample_tata_upload.py
Writes data/samples/tata_formv_as_upload.csv.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import consistency as C  # noqa: E402
from ingest.mapping import apply_mapping, suggest_mapping  # noqa: E402
from ingest.schema import COLUMNS  # noqa: E402

OUT = ROOT / "data" / "samples" / "tata_formv_as_upload.csv"


def export():
    G = C.load_graph(ROOT / "data" / "kg.json")
    rows = []
    for u, v, k, e in G.edges(keys=True, data=True):
        if e.get("quantity_t") is None:
            continue
        if e["relation"] == "PRODUCES":
            proc, mat, d = u, G.nodes[v]["name"], "out"
        elif e["relation"] == "ROUTED_TO":
            proc, mat, d = v, G.nodes[u]["name"], "in"
        else:
            raise SystemExit(f"unexpected quantity relation {e['relation']}")
        note = (f"statement FY{e.get('statement_fy')} ({e.get('column')}-year column); file {e.get('source_file')}; "
                f"printed page {e.get('printed_page')}; printed text '{e.get('printed_text')}'; visual check {e.get('visual_check')}")
        rows.append({"period": e["fy"], "process_id": proc, "material": mat, "direction": d, "quantity": e["quantity_t"],
                     "unit": e.get("unit", "t"), "basis": e["basis"], "source_doc": e["source_doc"], "page": e["page"],
                     "note": note, "_id": C.fact_id(u, v, k)})
    rows.sort(key=lambda r: (r["period"], r["source_doc"], r["material"], r["direction"], r["process_id"]))
    return rows


if __name__ == "__main__":
    rows = export()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    # round trip: read the CSV back through the same mapping the platform uses
    with open(OUT, newline="", encoding="utf-8") as f:
        back = list(csv.DictReader(f))
    mapping = suggest_mapping(list(back[0].keys()))
    facts, rejected, assumed = apply_mapping(back, mapping)
    assert not rejected and not assumed, (rejected, assumed)
    assert len(facts) == len(rows), (len(facts), len(rows))
    for r, fct in zip(rows, facts):
        for col in COLUMNS:
            a, b = r[col], getattr(fct, col)
            if col == "quantity":
                assert float(a) == b, (r["_id"], col, a, b)
            elif col == "page":
                assert str(a) == b, (r["_id"], col, a, b)
            else:
                assert a == b, (r["_id"], col, a, b)
    print(f"wrote {OUT.relative_to(ROOT)}: {len(rows)} facts; round trip OK (all {len(COLUMNS)} columns equal, 0 rejected, 0 assumed)")
