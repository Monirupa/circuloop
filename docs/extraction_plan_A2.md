# Step A2 — Extraction plan for approval (nothing extracted yet)

Written 2026-12-12 by Claude from the pdftotext layout text of the files in `data/sources/form_v/` (inventory:
`data/sources_inventory.csv`, `data/sources_files.csv`). **No page has been visually checked by Claude.** Numbers seen
while planning are not quoted here: values are extracted only in step A3, by a script, after your approval.

All candidate tables are in the Tata Steel Jamshedpur **Main Works** Form V (Environmental Statement) for six
financial years. Each statement prints two columns: the previous and the current financial year. Copies of the same
statement sit in two files for FY2021-22, FY2022-23, FY2023-24 and FY2024-25. The Galudih Form V (`endef5-1.pdf`) is a
different site and is **not** proposed.

Statements and where their Form V sits (PDF page → printed page):

| Statement | File (first copy) | Form V pages | Second copy |
|---|---|---|---|
| FY2020-21 | `ec-compliance-…-april-2021-to-september-2021.pdf` | PDF 85–94 → printed 1–10 | — |
| FY2021-22 | `1-ec-compliance-…-apr-2022-to-sep-2022_r1.pdf` | PDF 86–94 → printed 1–9 | `1-20230531_eccr_fy23h2_tsj-works.pdf` PDF 99–107 |
| FY2022-23 | `1-20231128_eccr_tsj-works_fy24h1.pdf` | PDF 107–112 → printed 2–7 | `1-20240530_eccr_tsj-works_fy24h2.pdf` PDF 101–106 |
| FY2023-24 | `1-20240927_main-works-tsj_es_fy24.pdf` | PDF 3–7 → printed 2–6 | `eccr-tsj-works-fy25h2.pdf` PDF 89–93 |
| FY2024-25 | `es-fy25-tsj-main-works-s.pdf` (identical bytes: `es_fy25_…`) | PDF 3–7 → printed 2–6 | `eccr-tsj-works-fy26h2.pdf` PDF 239–243 |
| FY2025-26 | `es_fy26_tsj-main-works_s.pdf` | PDF 3–7 → printed 2–6 | — |

## Candidate tables

| # | Table | Family | Document / PDF page (printed page) | What it reports | Unit as printed | Years covered | Ambiguities found in the text |
|---|---|---|---|---|---|---|---|
| T1 | Mill scale | **mill_scale** | FY2020-21 p90 (6); FY2021-22 p90 (5) [copy p103 (5)]: **PART-D hazardous waste** row. FY2022-23 p109–110 (4–5) [copy p103–104]; FY2023-24 p5–6 (4–5) [copy p91–92]; FY2024-25 p5 (4) [copy p241]; FY2025-26 p5 (4): **PART-E** rows | FY2020-21, FY2021-22: generated only. From FY2022-23: generated, recycled or re-utilised within the unit, sold, disposed | Tonnes | 2019-20 to 2025-26 (two years per statement) | (a) In the first two statements mill scale is listed under hazardous waste, later under solid waste. (b) "Sold" for mill scale is blank or "-" in several statements: "-" must be recorded as printed, not as 0. (c) FY2022-23 and FY2023-24 PART-E text is out of row order (needs the visual check to assign values to rows). (d) FY2023-24 "Disposed" header prints "(2021-22) (2022-23)"; FY2021-22 "Disposed" header prints "(2020-21)" for both columns. |
| T2 | Dust and sludge | **dust_sludge** | PART-D on the same pages as T1 (FY2020-21 … FY2025-26); FY2024-25 and FY2025-26 also PART-E "Mill Sludge" | Generated quantities: kiln dust, GCP sludge (*"includes sludges from LD shops and blast furnaces"*), mill sludge, zinc dust ash, APCE dust, BOD sludge; from FY2024-25 the categories are renamed to the 2016 Rules list ("Exhaust air or gas cleaning residue", "Zinc fines or dust…", "APCE Dust" under pollution control facilities). Mill sludge (FY2024-25 on): generated, recycled, sold | Tonnes ("Tons" in FY2024-25 and FY2025-26) | 2019-20 to 2025-26 | (a) **Category change between FY2023-24 and FY2024-25:** the previous-year column of the FY2024-25 statement does not repeat the FY2023-24 statement's item names, so a series match needs a decision (do not guess). (b) In the FY2024-25 statement the APCE dust figures for 2023-24 look very different from the FY2023-24 statement's APCE dust for the same year: this could be two printed versions or a category change. To be checked, not resolved. (c) Pollution-control subtotal lines are out of order in the text. (d) Part D gives generation only (no recycled / sold split), so no stream balance is possible for these items. |
| T3 | Spent chemicals and residues | **spent_chemicals** | PART-D (all statements); PART-E "Iron Oxide" in FY2024-25, FY2025-26 | Used / waste oil, waste grease, tar sludge ("Decanter tank tar sludge" from FY2024-25), chrome sludge, iron hydroxide sludge, spent pickling liquor (FY2025-26 only), inorganic acid / mixed chemical (FY2024-25 on); iron oxide: Part D generation in FY2020-21 and FY2021-22, Part E generated, recycled, sold from FY2024-25 | Tonnes / Tons | 2019-20 to 2025-26 | (a) Name changes as in T2. (b) Spent pickling liquor prints "-" for 2024-25. (c) **Mapping iron oxide to spent_chemicals is a judgement** (an acid-regeneration product); the catalogue has no "iron oxide" alias, so it will show as unmatched in A5 unless you decide otherwise. (d) "Spent pickling liquor" is not in the catalogue match list ("spent pickle liquor" is): A5 will list it as unmatched; the catalogue is not to be changed in this task. |
| T4 | Water consumption | **process_water** | PART-B: FY2020-21 p86 (2); FY2021-22 p87 (2) [copy p100]; FY2022-23 p107 (2); FY2023-24 p3 (2); FY2024-25 p3 (2); FY2025-26 p3 (2) | Water consumption: "Industrial consumption (inside Works as makeup water)" and domestic (to FY2021-22); "Process & Cooling" and domestic (later); specific process water per tonne of crude steel | m³/day; m³/tcs | Two years per statement for m³/tcs; m³/day two years in early statements, current year only later | (a) **The canonical schema cannot hold a rate:** m³/day and m³/tcs are not in the unit table, so they would be rejected at upload. Turning m³/day into m³ per year needs a day count (DERIVED, ASSUMED); this plan does not propose it. (b) The category name changes ("makeup water" → "Process & Cooling"), so these may not be the same measure. (c) No effluent volume is printed (PART-C gives pollutant mass and concentration only). |
| T5 | Other solid wastes with no catalogue family | none | PART-E: lime fines, Fe-bearing muck (to FY2023-24); PART-D: muck waste, zinc, glass wool, etc. | Generated, and for lime fines and Fe-bearing muck also recycled and sold | Tonnes | 2019-20 to 2023-24 | They would appear as unmatched in A5. Listed so you can decide; extracting them adds data but no family coverage. |
| T6 | Slag "disposed" (observation) | bf_slag, bof_slag | FY2020-21 p91 (7) PART-E (c)(3); later statements' "Disposed" rows | Disposed quantity of BF and LD slag | Tonnes | 2019-20 onwards | Not in the Phase 1 slag facts. Extracting it into the **new** extended sample changes no existing result, but it would add a destination to the slag streams in that sample only. Proposed as optional. |
| T7 | Raw material consumption | none | PART-B (all statements) | kg per tonne of crude steel for iron ore, coal, coke, limestone, dolomite, zinc, pellet purchased, others | kg/ton of crude steel | Two years per statement | Specific consumption, not a family flow; names and numbers are in separate text blocks (the order must be visually checked). Not proposed. |

Not proposed: compliance-report prose and half-yearly status tables outside Form V (e.g. the solid-waste utilisation
status in ECCR FY24H1 p113, the specific water and energy series on pp. 28, 99, 102). These are half-yearly or
specific values and a different kind of record; they can be planned separately if you want them.

**No document on disk has a quantity table for by-product gases, waste heat, internal scrap or refractory.** These stay
"data needed" unless step A4 finds a public source.

## Decisions needed from you

1. Which of T1–T7 to extract (my suggestion: T1, T2, T3; T6 optional; T4 not extractable into the canonical schema as is).
2. For T2/T3: keep each printed item name as its own material (no merging across the FY2024-25 category change)? This is my suggestion, since merging would be a guess.
3. Previous-year columns: extract both columns of every statement (as Phase 1 did for slag), so that copies and differing versions stay visible?
4. Whether `data/sources/` should be git-ignored or committed on purpose (89 MB, one duplicate file, one Galudih file).

## Addendum (2026-12-12 17:08): FY2019-20 Main Works statement (candidate #6, downloaded with approval)

File `data/sources/form_v_fy2019-20/environmental-statement-form-5-tata-steel-limited-main-works-jamshedpur-yearly-april-2019-to-march-2020.pdf`
(718,480 bytes, SHA-256 `9d12d1998f4ac1ea…949a`, 13 PDF pages; source
https://www.tatasteel.com/media/12685/environmental-statement-form-5-tata-steel-limited-main-works-jamshedpur-yearly-april-2019-to-march-2020.pdf).
Form V at PDF pages 3–13 (printed 1–11); PART-D and PART-E at **PDF pp. 8–9 (printed 6–7)**. Columns: 2018-19 (previous)
and 2019-20 (current); unit "Tonnes" / "tonnes". Read with `pdftotext -table`; **not visually checked**.

This statement uses an **older layout** than the FY2020-21 … FY2025-26 statements:

| Item as printed | Where | Measures printed | Proposed table | Ambiguity |
|---|---|---|---|---|
| Waste Oil, Tar Sludge, Zinc dust Ash, Iron Oxide, Iron Hydroxide Sludge, Chrome Sludge, Waste Grease | PART-D (a) | generated | T3 (zinc dust ash: T2) | none beyond A3 |
| GCP Sludge* | PART-D (b) pollution control; PART-E recycled and sold | generated, **recycled, sold** | T2 | first statement with a destination split for a dust / sludge item |
| "BOT Sludge" | PART-D (b) | generated | T2 | printed "BOT"; later statements print "BOD Sludge". Recorded as printed, flagged; not merged |
| "Mill Scale & Mill Sludge" | PART-E (a) | generated (**combined**) | T1 / T2 | generation is printed for the two together, recycling separately ("Mill Scale", "Mill Sludge"), so no single-item balance is possible |
| Mill Scale; Mill Sludge | PART-E (c)(1) | recycled | T1; T2 | see above |
| Dolo & Kiln Dust | PART-E (a), (c)(1) | generated, recycled | T2 | name differs from later "Kiln Dust" |
| Process Dust | PART-E (b) | generated | T2 | the FY2020-21 statement's "APCE Dust" for 2019-20 has the same figure in the text; a name change is likely but not established |
| Flue Dust | PART-E (c)(1) | recycled | T2 | no generation row |

Observations that touch the existing slag data (**no existing result is changed**):
- PART-E "Sold" lists BF slag, lime fines and GCP sludge, but **no LD slag row**. The existing LD slag "sold" figure for 2019-20
  comes from the FY2020-21 statement's previous-year column. To be checked on the rendered page.
- PART-E "Disposed" prints BF slag and LD slag for 2019-20 (the same figures as the FY2020-21 statement's "Disposed" table) and
  LD slag disposed for 2018-19; BF slag recycled for 2018-19 is printed "-".

Decision needed: extract the T1–T3 items above from this statement (both columns) into `tata_formv_extended.csv`, keeping
each printed name (including "BOT Sludge" and the combined "Mill Scale & Mill Sludge") as its own material?
