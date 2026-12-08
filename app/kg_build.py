import csv
import json
import os
import networkx as nx
from networkx.readwrite import json_graph

os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

SRC = "Tata Steel Jamshedpur Form V FY2021-22"
# Provenance for each fact comes from the rows extracted from the Form V PDFs (scripts/extract_form_v.py).
FORM_V_CSV = "data/form_v_slag_extracted.csv"
FY = "2021-22"            # the year the facts describe
STATEMENT_FY = "2021-22"  # the statement whose current-year column backs them

G = nx.MultiDiGraph()

def node(i, typ, **kw): G.add_node(i, type=typ, **kw)
def edge(a, b, rel, **kw): G.add_edge(a, b, relation=rel, **kw)

node("Plant:JSR", "Plant", name="Tata Steel Jamshedpur")
node("Unit:BF", "ProcessUnit", name="Blast furnace")
node("Unit:BOF", "ProcessUnit", name="LD converter (BOF)")
node("Stream:BF_slag", "Stream", name="BF slag")
node("Stream:LD_slag", "Stream", name="LD (steel) slag")
node("Use:Recycled", "Use", name="Recycled in plant")
node("Use:Sold", "Use", name="Sold / dispatched")

edge("Plant:JSR", "Unit:BF", "HAS_UNIT")
edge("Plant:JSR", "Unit:BOF", "HAS_UNIT")

with open(FORM_V_CSV, newline="", encoding="utf-8") as f:
    FORM_V = list(csv.DictReader(f))


def provenance(item, measure, t):
    """Find the one Form V row behind a fact and return its provenance.
    Stops if the row is missing or its value differs from the value entered here."""
    rows = [r for r in FORM_V if r["fy"] == FY and r["statement_fy"] == STATEMENT_FY
            and r["column"] == "current" and r["item"] == item and r["measure"] == measure]
    if len(rows) != 1:
        raise SystemExit(f"expected 1 Form V row for {item} {measure} FY{FY}, found {len(rows)}")
    r = rows[0]
    if float(r["quantity_t"]) != t:
        raise SystemExit(f"{item} {measure}: value {t} differs from Form V {r['quantity_t']} ({r['source_file']} p{r['pdf_page']})")
    return dict(fy=FY, source_file=r["source_file"], source_url=r["source_url"], source_sha256=r["sha256"],
                source_located=r["located"], page=int(r["pdf_page"]), printed_page=r["printed_page"],
                printed_text=r["raw_text"], visual_check=r["human_checked"],
                visual_check_by=r.get("check_by", ""), visual_check_on=r.get("check_on", ""))


# The document a fact comes from is stored as "source_doc", not "source": networkx node-link JSON
# uses "source"/"target" for the edge's end nodes, so an attribute named "source" was overwritten.
def fact(a, b, rel, t, item, measure):
    edge(a, b, rel, quantity_t=t, source_doc=SRC, basis="OBSERVED", **provenance(item, measure, t))

fact("Unit:BF", "Stream:BF_slag", "PRODUCES", 4351309, "BF Slag", "generated")
fact("Stream:BF_slag", "Use:Recycled", "ROUTED_TO", 14018, "BF Slag", "recycled_in_plant")
fact("Stream:BF_slag", "Use:Sold", "ROUTED_TO", 4305189, "BF Slag", "sold")
fact("Unit:BOF", "Stream:LD_slag", "PRODUCES", 1614344, "LD Slag", "generated")
fact("Stream:LD_slag", "Use:Recycled", "ROUTED_TO", 339308, "LD Slag", "recycled_in_plant")
fact("Stream:LD_slag", "Use:Sold", "ROUTED_TO", 1533948, "LD Slag", "sold")

with open("data/kg.json", "w") as f:
    json.dump(json_graph.node_link_data(G), f, indent=2)
print("knowledge graph saved to data/kg.json:", G.number_of_nodes(), "nodes,", G.number_of_edges(), "edges")
