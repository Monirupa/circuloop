# Design traceability: modules, design decisions and sources

Which source each design decision leans on, and what for. Rules for this table:

- Only sources already listed in `RESEARCH_NOTES.md` section 6, plus Tamhane & Mah 1985, Ozyurt & Pike 2004,
  Kopec et al., Kritzinger et al., W3C PROV and SHACL (added on the user's instruction, 2026-12-12).
- **Title, authors, year, venue and DOI are given only as logged** in `RESEARCH_NOTES.md` section 6 or
  `CLAUDE.md` ("Papers"). Where nothing is logged the cell says "not logged". Nothing is filled in from memory.
- **No DOI here has been checked** against the publisher. Every DOI is marked UNVERIFIED.
- The "intended use" column says what the team plans to use a source for. It does not say what the source
  shows: no full text has been read by the team so far.
- "Full text read by team" defaults to **NO** and changes only when a team member has read it and logged that.

| Module | Design decision | Source (title; authors; year; venue / DOI as logged) | Intended use | Full text read by team | Status |
|---|---|---|---|---|---|
| Forecast | Gradient-boosted model with Shapley explanations; features checked against process physics | Title not logged; Pistorius; 2024/25; *Metals* 15(1), 13; DOI 10.3390/met15010013 (UNVERIFIED) | Anchor base paper for the forecasting design and for physics-checked features (as summarised in CLAUDE.md) | NO | In use as stated anchor; full text not read |
| Forecast | Time-ordered validation on the UCI energy data; compare MAE with a published baseline | Title not logged; Diaconu; 2025; Annals of "Constantin Brancusi" Univ. of Targu Jiu, Eng. Series No. 3; DOI not logged | Baseline to compare MAE against (supporting only, per CLAUDE.md) | NO | Planned comparison; not done |
| Forecast | Related work on steel-plant energy forecasting | Title not logged; Mubarak et al.; 2023; *Energies* 16(21), 7252; DOI not logged | Related work; which dataset it uses is UNVERIFIED | NO | Related work only |
| Simulation | Discrete-event / flow simulation checked against plant records | Title not logged; Shao et al.; 2024; DOI 10.3390/ma17174352 (UNVERIFIED) | Method base for the simulation and its validation against records | NO | Planned method base; current prototype is a Monte Carlo on annual totals (RESEARCH_NOTES Phase 5) |
| Simulation, 3D twin viewer | Call the model a "simulation-based digital model/twin prototype"; no live plant link | Title not logged; Kritzinger et al.; year not logged; DOI not logged | Terminology: digital model vs digital shadow vs digital twin (per CLAUDE.md rule 4) | NO | In use as a labelling rule |
| 3D twin viewer | Layered digital-twin architecture (data, model, viewer) | Title not logged; Liu & Lin; 2024; *Buildings* 14(4), 1043; DOI 10.3390/buildings14041043 (UNVERIFIED) | Related work on digital-twin architecture (steel construction, conceptual; per CLAUDE.md) | NO | Related work only |
| Ingest, Knowledge graph | Provenance fields on every fact (`source_doc`, `page`, `basis`); lineage from a result back to its source facts | W3C PROV; authors not logged; year not logged; specification URL not logged | Vocabulary and model for provenance and lineage ("PROV-style provenance", CLAUDE.md Phase 2) | NO | PROV-style fields in use; not a formal PROV serialisation |
| Ingest, Knowledge graph, Insights | Validators that return violations as data (required fields, value ranges, units, balance) | SHACL; authors not logged; year not logged; specification URL not logged | Pattern for shape-style constraints and violation reports ("SHACL-style validators", CLAUDE.md Phase 2) | NO | SHACL-style validators in use; not a formal SHACL engine |
| Knowledge graph | Competency questions as the graph's evaluation; constraint checks | Title not logged; Thapa et al.; 2025; KG4S workshop; DOI not logged | Related work on knowledge graphs for circular factories (competency questions, SHACL; per CLAUDE.md) | NO | Related work only |
| Insights | Flow-conservation (mass-balance) checks with tolerance; detection of gross errors in recorded flows | Title not logged; Tamhane & Mah; 1985; venue not logged; DOI not logged | Method background for balance checks and gross-error detection | NO | Planned citation; method in use is a simple tolerance check, not formal data reconciliation |
| Insights | Simultaneous data reconciliation and gross-error detection | Title not logged; Ozyurt & Pike; 2004; venue not logged; DOI not logged | Method background for extending the balance checks | NO | Planned citation; not implemented |
| (not assigned) | (not recorded) | Title not logged; Kopec et al.; year not logged; venue not logged; DOI not logged | **Not recorded in the notes**; the team to state the intended use | NO | Added on instruction; purpose to be logged |
| Insights, Agents / chat | Explainable recommendations combined with multi-criteria decision support | Title not logged; Özkurt; 2026; *Knowledge-Based Systems* 340, 115700; DOI 10.1016/j.knosys.2026.115700 (UNVERIFIED) | Related work on XAI with MCDM | NO | Related work only |
| Process catalogue, Insights | Real slag records as a comparison point | Title not logged; Schoeman et al.; 2021; *Case Studies in Chem. & Env. Eng.* 3, 100097; DOI 10.1016/j.cscee.2021.100097 (UNVERIFIED) | Related work with real slag data (South Africa) | NO | Related work only |

| Forecast (`scripts/energy_walkforward.py`, `app/forecast/`; Phase 7 part 5) | Expanding-window walk-forward; hyperparameters chosen inside each fold by time-ordered inner validation; persistence, seasonal-naive, linear and calendar baselines | Title not logged; Diaconu; 2025; Annals of "Constantin Brancusi" Univ. of Targu Jiu, Eng. Series No. 3; DOI not logged | Intended use only: time-ordered validation on the UCI energy data as a design reference | NO | Implemented; the published MAE has not been compared (full text not read) |
| Forecast (`app/forecast/explain.py`; Phase 7 part 5) | Gradient boosting explained with SHAP on held-out folds; plausibility checks from the data's own columns | Title not logged; Pistorius; 2024/25; *Metals* 15(1), 13; DOI 10.3390/met15010013 (UNVERIFIED) | Intended use only: gradient-boosted model with Shapley explanations and physics-checked features | NO | Implemented; checks limited to relationships the data supports |
| Forecast (`app/forecast/generic.py`; Phase 7 part 5) | Method chosen by series length; simple methods by rolling-origin error for short series; boosting only above 200 points | (none: team design rule, ASSUMED) | Rule fixed in RESEARCH_NOTES before the code | n/a | Implemented; not from a paper |
| Simulation (`app/sim/engine.py`, `scenarios.py`, `validate.py`; Phase 7 part 3) | Monte Carlo routing model on any upload; calibration / held-out validation against printed records; declared couplings direction-only | Title not logged; Shao et al.; 2024; DOI 10.3390/ma17174352 (UNVERIFIED) | Intended use only: method base for simulation checked against plant records | NO | Implemented as Monte Carlo on annual totals, not discrete-event; full text not read |
| Insights (`app/insights/`; Phase 7 part 6), rules R2 and R3 | Balance-review and reading-question rules with tolerance | Title not logged; Tamhane & Mah; 1985; venue not logged; DOI not logged | Intended use only: flow-conservation (mass-balance) checks with tolerance | NO | Implemented as a simple tolerance rule; no formal data reconciliation |
| Insights (`app/insights/`; Phase 7 part 6), all other rules | Data gaps, stock build-up, scenario routing, forecast outlook, short series, persistent anomaly (4 consecutive flags), model weakness, unclassified names, unit assumption | (none: team heuristic, ASSUMED) | Rules R1, R4–R12 are team heuristics | n/a | Implemented; not from a paper |
| Insights (`app/insights/`; Phase 7 part 6) | Evidence-labelled, explainable recommendations | Title not logged; Özkurt; 2026; *Knowledge-Based Systems* 340, 115700; DOI 10.1016/j.knosys.2026.115700 (UNVERIFIED) | Related work only (XAI with decision support); no rule claims support from it | NO | Related work only |
| By-product matching (`app/matching/`, `data/matching/`; Phase 7 part 8) | Evidence-classed external pathways for a stream (CONFIRMED_PATHWAY / PROCESSING_PARTNER / POTENTIAL_RECIPIENT / UNVERIFIED_LEAD); criteria met / not met / unknown; no score | Documents read (named page ±2 and keyword passages only): Tata Steel Main Works Environmental Statement 2024-25 (Form V); JSW Cement Limited Red Herring Prospectus (2026); Sagar Cements Integrated Annual Report 2024-25 (HTML page); Tata Steel Integrated Report 2022-23 (pages 135-139); Tata Steel Works Jamshedpur half-yearly EC compliance report April-September 2020 (pages 39-43); Guidelines on Management of Pyro-metallurgical Slags - Iron & Steel Slags (as served by Puducherry PCC). URLs and SHA-256 in `data/sources_files.csv`. | Intended use only: public statements that a company uses or processes a kind of slag, and documented material-to-use rules; never evidence that a company takes a particular plant's material | NO | Implemented; every quote awaits the team's visual check (`data/matching/pathway_visual_checks.csv`) |

## To complete before any of these is cited in the paper

1. Log title, full author list, year, venue and DOI for each source, taken from the source itself.
2. Check every DOI resolves to the logged title (all are UNVERIFIED now).
3. Record who read the full text, and change "Full text read by team" only then.
4. Record the intended use of Kopec et al.
5. Add the exact W3C PROV and SHACL documents (title, status, date, URL) used.

Other sources the project already cites (Indian Minerals Yearbook 2018; the Form V format in the Environment
(Protection) Rules 1986) are data or reference sources, not design papers; they are logged in `RESEARCH_NOTES.md`
Phases 3 and 5.
