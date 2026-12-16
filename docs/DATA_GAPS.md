# Data gaps: families the dashboard keeps as "data needed"

Written 2026-12-16 (Phase 10, W4). Applies to by-product gas, waste heat, internal scrap and refractory. Water is covered
by W1–W3 (`data/samples/tata_formv_water.csv`, `data/samples/tata_company_esg.csv`; see RESEARCH_NOTES Phase 10), and
it still lacks the recycle route.

**What modelling needs** (`app/catalog/processes.yaml`, `app/sim/engine.py`): for each period, the quantity the family
generates **and** the quantity sent to each destination route. About five periods are needed: the first
max(3, ceil(0.4 n)) are used for calibration, and at least two remain for validation.

## How the search was done

Every source PDF on disk (the inventory `data/sources_files.csv`, duplicates excluded) was converted with `pdftotext
-layout` and searched page by page with these patterns (case-insensitive):

| Family | Pattern |
|---|---|
| By-product gases | `BF gas`, `blast furnace gas`, `coke oven gas`, `LD gas`, `converter gas`, `by-product gas` |
| Waste heat | `waste heat`, `heat recovery`, `WHR`, `top recovery turbine`, `TRT`, `coke dry quench`, `CDQ` |
| Internal scrap | `internal scrap`, `home scrap`, `revert scrap`, `steel scrap`, `scrap recycl` |
| Refractory | `refractor` |

Every line that matched and also held a number was read; those lines are summarised below. The PDFs searched:
- the Main Works Form V statements FY2019-20 to FY2025-26 (Parts B, D and E, and the annexed EC compliance reports:
  `form_v/*.pdf`, `form_v_fy2019-20/*.pdf`);
- the EC compliance report April–September 2020 (`tata_ec_apr_sep_2020/`);
- the Tata Steel Integrated Report 2022-23 (`tata_ir_2022_23/`);
- the Tata Steel IR 2024-25 ESG Factsheet (`tata_ir_2024_25_esg/`), including its energy rows (PDF page 6) and its
  scrap rows (PDF page 7);
- the JSW Cement prospectus and the slag guidelines (`jsw_cement_rhp/`, `ppcc_slag_guidelines/`), which are not about
  the plant's own streams and gave nothing relevant.

The search covers only these documents. Other public documents may exist.

## Findings

**In the documents searched, no public plant-level (Main Works) time series of generation plus destinations was found
for any of the four families.** The dashboard therefore keeps "data needed" for them. Isolated figures were found; none
is enough to model a family:

| Family | What is needed | What was found (document, PDF page) | Why it is not enough |
|---|---|---|---|
| By-product gases (BF, coke-oven, LD gas) | GJ generated per gas per year; GJ to the power plant and to reheating | Text only: "Byproduct gas is recovered and used for power generation in captive Powerhouse # 3, #4 & #5" (EC compliance reports, e.g. Apr–Sep 2021 p. 20, FY23 H2 p. 21). Gas-holder **capacities** (EC report FY25 H2 p. 138; volumes, not flows). IR 2022-23 p. 282: "LD Gas recovery of 105,089 Nm3/hr", "by-product gas utilisation of 97.48%", "LD gas recovery from 62.62% in FY2022 to 78.73% in FY2023" | Rates and percentages for one year, in Nm3/hr or %; no annual energy quantities and no split by destination |
| Waste heat | GJ of waste heat recovered; MWh generated, per year | Text: power generated in the top recovery turbines (TRT) at the G, H and I blast furnaces; CDQ commissioned at coke-oven batteries #10 and #11 (EC compliance reports). IR 2022-23 p. 282: "Increase in TRT power generation to 110354 MWh" | One year of one output (TRT electricity); no recovered-heat figure and no series |
| Internal scrap | t generated per year; t charged back to the converter | ESG Factsheet 2024-25 p. 7 and IR 2022-23 p. 65: "Steel scrap recycled (internal & external)", thousand tonnes, **Tata Steel Limited company level** (FY2020-21 to FY2024-25) | Internal and external scrap combined, company level (several sites), and no route; not the family's fields |
| Spent refractory | t generated per year; t reused | IR 2022-23 pp. 53, 135, 147: "successfully recycled 12,000 tonnes of used refractories" | One figure, company level, no generated quantity and no series |

### The factsheet's energy section
The ESG Factsheet's energy table (PDF page 6) gives **total** energy consumption (GJ) and energy intensity (GJ/tcs) for
Tata Steel Limited (company level), with no split by fuel, by-product gas or recovered heat. The year mapping of the
energy-consumption row is **ambiguous as printed**:
- the row prints **three** values (`44,43,89,343`, `49,39,97,681`, `52,90,18,000 #`) under **five** year headers
  (FY2020-21 to FY2024-25);
- in the text two values sit between the FY2022-23 and FY2023-24 columns and one to the right of FY2024-25.

The years of these values therefore cannot be assigned from the text, and they were not extracted. A visual check of
the rendered page would settle it. Either way, a total is not a by-product gas or waste-heat figure.

## What would close the gaps
Plant records from the energy department (gas balance; TRT, CDQ and waste-heat recovery), the steel melt shop and yard
(internal scrap generated and returned), and the refractory and environment departments, for at least five years. These
are the same people as the open "sold includes recycled" question in `docs/OPEN_ITEMS.md`. Such data must not be
committed to the public repository (CLAUDE.md rule 5).
