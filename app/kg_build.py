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

with open(FORM_V_CSV, newline="", encoding="utf-8") as f:
    FORM_V = list(csv.DictReader(f))


# The plant's units are named in Form V PART-A (iii), "Major units are: RMM, Blast Furnaces, Coke ovens,
# Sinter Plants, Pellet Plant, LD Shops, ...". Not part of the slag extraction, so the page is entered
# here; file name, URL and SHA-256 are taken from the extracted rows of the same file.
UNIT_FILE = "1-20230531_eccr_fy23h2_tsj-works.pdf"
UNIT_PAGE, UNIT_PRINTED_PAGE = 99, "1"


def unit_provenance(printed_text, match_note):
    meta = {(r["source_file"], r["source_url"], r["sha256"], r["located"]) for r in FORM_V if r["source_file"] == UNIT_FILE}
    if len(meta) != 1:
        raise SystemExit(f"expected one set of file details for {UNIT_FILE}, found {len(meta)}")
    file_, url, sha, located = meta.pop()
    return dict(source_doc=SRC, basis="OBSERVED", fy=FY, source_file=file_, source_url=url, source_sha256=sha,
                source_located=located, page=UNIT_PAGE, printed_page=UNIT_PRINTED_PAGE,
                printed_text=printed_text, match_note=match_note,
                visual_check="NO", visual_check_by="", visual_check_on="")


edge("Plant:JSR", "Unit:BF", "HAS_UNIT", **unit_provenance(
    "Blast Furnaces", "PART-A (iii) lists 'Blast Furnaces' (plural); the graph has one blast furnace node for all of them."))
edge("Plant:JSR", "Unit:BOF", "HAS_UNIT", **unit_provenance(
    "LD Shops", "PART-A (iii) lists 'LD Shops'; mapped to the node 'LD converter (BOF)' (LD = basic oxygen steelmaking)."))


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
    return row_provenance(r)


def row_provenance(r):
    return dict(fy=r["fy"], statement_fy=r["statement_fy"], column=r["column"],
                source_file=r["source_file"], source_url=r["source_url"], source_sha256=r["sha256"],
                source_located=r["located"], page=int(r["pdf_page"]), printed_page=r["printed_page"],
                printed_text=r["raw_text"], visual_check=r["human_checked"],
                visual_check_by=r.get("check_by", ""), visual_check_on=r.get("check_on", ""))


# The document a fact comes from is stored as "source_doc", not "source": networkx node-link JSON
# uses "source"/"target" for the edge's end nodes, so an attribute named "source" was overwritten.
# Unit: every Form V PART-E table used here states its quantities in tonnes in the column header
# ("Total Quantity ... (tonnes)" / "(Tonnes)"), so each quantity fact records unit="t".
UNIT = "t"


def fact(a, b, rel, t, item, measure):
    edge(a, b, rel, quantity_t=t, unit=UNIT, source_doc=SRC, basis="OBSERVED", **provenance(item, measure, t))

# The six FY2021-22 facts the dashboard uses. Values are typed here and checked against the Form V rows.
fact("Unit:BF", "Stream:BF_slag", "PRODUCES", 4351309, "BF Slag", "generated")
fact("Stream:BF_slag", "Use:Recycled", "ROUTED_TO", 14018, "BF Slag", "recycled_in_plant")
fact("Stream:BF_slag", "Use:Sold", "ROUTED_TO", 4305189, "BF Slag", "sold")
fact("Unit:BOF", "Stream:LD_slag", "PRODUCES", 1614344, "LD Slag", "generated")
fact("Stream:LD_slag", "Use:Recycled", "ROUTED_TO", 339308, "LD Slag", "recycled_in_plant")
fact("Stream:LD_slag", "Use:Sold", "ROUTED_TO", 1533948, "LD Slag", "sold")
TYPED = {(FY, STATEMENT_FY, "current", i, m) for i in ("BF Slag", "LD Slag") for m in ("generated", "recycled_in_plant", "sold")}

# ---------------------------------------------------------------- all other years from the Form V rows
# Entity matching across years: the item names change between statements. Each printed name is mapped
# to a stream node; the mapping is stored on the fact as match_note.
ITEM_TO_STREAM = {
    "BF Slag": ("Stream:BF_slag", "Unit:BF", ""),
    "LD Slag": ("Stream:LD_slag", "Unit:BOF", ""),
    "BOF LD Slag": ("Stream:LD_slag", "Unit:BOF", "printed 'BOF LD Slag' (FY2024-25 onward statements) matched to LD slag"),
    "Granulated BF Slag": ("Stream:BF_slag_granulated", "Unit:BF", "printed 'Granulated BF Slag': BF slag split by type from the FY2024-25 statement on"),
    "Air Cooled BF Slag": ("Stream:BF_slag_aircooled", "Unit:BF", "printed 'Air Cooled BF Slag': BF slag split by type from the FY2024-25 statement on"),
}
MEASURE_TO_USE = {"recycled_in_plant": "Use:Recycled", "sold": "Use:Sold"}

node("Stream:BF_slag_granulated", "Stream", name="Granulated BF slag")
node("Stream:BF_slag_aircooled", "Stream", name="Air-cooled BF slag")

# The split streams are kinds of BF slag. Sourced to the first statement that prints the split names.
first_split = next(r for r in FORM_V if r["item"] == "Granulated BF Slag")
for sub, printed in (("Stream:BF_slag_granulated", "Granulated BF Slag"), ("Stream:BF_slag_aircooled", "Air Cooled BF Slag")):
    r = next(x for x in FORM_V if x["item"] == printed and x["source_file"] == first_split["source_file"])
    prov = row_provenance(r)
    prov.update(fy="", column="", printed_text=printed, visual_check="NO", visual_check_by="", visual_check_on="")
    edge(sub, "Stream:BF_slag", "SUBTYPE_OF", source_doc=f"Tata Steel Jamshedpur Form V FY{r['statement_fy']}",
         basis="DERIVED", match_note=f"derived from the printed item name '{printed}'", **prov)

skipped = {"disposed": 0, "blank": 0}
for r in FORM_V:
    key = (r["fy"], r["statement_fy"], r["column"], r["item"], r["measure"])
    if key in TYPED:
        continue
    if r["measure"] == "disposed":      # no "disposed" use node yet; see RESEARCH_NOTES Phase 2 step 2d
        skipped["disposed"] += 1
        continue
    if r["quantity_t"] in ("", None):   # printed "-": meaning (zero or not reported) is unverified
        skipped["blank"] += 1
        continue
    stream, unit, note = ITEM_TO_STREAM[r["item"]]
    a, b, rel = (unit, stream, "PRODUCES") if r["measure"] == "generated" else (stream, MEASURE_TO_USE[r["measure"]], "ROUTED_TO")
    t = float(r["quantity_t"])
    edge(a, b, rel, quantity_t=int(t) if t.is_integer() else t, unit=UNIT, source_doc=f"Tata Steel Jamshedpur Form V FY{r['statement_fy']}",
         basis="OBSERVED", match_note=note, **row_provenance(r))
print("Form V rows not added:", skipped)

with open("data/kg.json", "w") as f:
    json.dump(json_graph.node_link_data(G), f, indent=2)
print("knowledge graph saved to data/kg.json:", G.number_of_nodes(), "nodes,", G.number_of_edges(), "edges")
