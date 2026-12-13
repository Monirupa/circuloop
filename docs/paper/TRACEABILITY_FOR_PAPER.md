Source: `docs/DESIGN_TRACEABILITY.md` (SHA-256 `65fbd8842a3576dc9d89ffd9458dafcf789804d91407eea0618d0a4f3bbe0f58`)

# Traceability for the paper

**Instruction for the team:** while reading each paper in full, fill the two right-hand columns: your name and the
date, and one sentence on what the paper actually supports. Leave a row blank until the full text has been read;
an abstract is not enough. Nothing here is marked as read by this script.

| Module | Design decision | Source (as logged) | Intended use | Full text read by team (as logged) | Read by (name, date): team fills | What the paper may cite it for: team fills |
|---|---|---|---|---|---|---|
| Forecast | Gradient-boosted model with Shapley explanations; features checked against process physics | Title not logged; Pistorius; 2024/25; *Metals* 15(1), 13; DOI 10.3390/met15010013 (UNVERIFIED) | Anchor base paper for the forecasting design and for physics-checked features (as summarised in CLAUDE.md) | NO |  |  |
| Forecast | Time-ordered validation on the UCI energy data; compare MAE with a published baseline | Title not logged; Diaconu; 2025; Annals of "Constantin Brancusi" Univ. of Targu Jiu, Eng. Series No. 3; DOI not logged | Baseline to compare MAE against (supporting only, per CLAUDE.md) | NO |  |  |
| Forecast | Related work on steel-plant energy forecasting | Title not logged; Mubarak et al.; 2023; *Energies* 16(21), 7252; DOI not logged | Related work; which dataset it uses is UNVERIFIED | NO |  |  |
| Simulation | Discrete-event / flow simulation checked against plant records | Title not logged; Shao et al.; 2024; DOI 10.3390/ma17174352 (UNVERIFIED) | Method base for the simulation and its validation against records | NO |  |  |
| Simulation, 3D twin viewer | Call the model a "simulation-based digital model/twin prototype"; no live plant link | Title not logged; Kritzinger et al.; year not logged; DOI not logged | Terminology: digital model vs digital shadow vs digital twin (per CLAUDE.md rule 4) | NO |  |  |
| 3D twin viewer | Layered digital-twin architecture (data, model, viewer) | Title not logged; Liu & Lin; 2024; *Buildings* 14(4), 1043; DOI 10.3390/buildings14041043 (UNVERIFIED) | Related work on digital-twin architecture (steel construction, conceptual; per CLAUDE.md) | NO |  |  |
| Ingest, Knowledge graph | Provenance fields on every fact (`source_doc`, `page`, `basis`); lineage from a result back to its source facts | W3C PROV; authors not logged; year not logged; specification URL not logged | Vocabulary and model for provenance and lineage ("PROV-style provenance", CLAUDE.md Phase 2) | NO |  |  |
| Ingest, Knowledge graph, Insights | Validators that return violations as data (required fields, value ranges, units, balance) | SHACL; authors not logged; year not logged; specification URL not logged | Pattern for shape-style constraints and violation reports ("SHACL-style validators", CLAUDE.md Phase 2) | NO |  |  |
| Knowledge graph | Competency questions as the graph's evaluation; constraint checks | Title not logged; Thapa et al.; 2025; KG4S workshop; DOI not logged | Related work on knowledge graphs for circular factories (competency questions, SHACL; per CLAUDE.md) | NO |  |  |
| Insights | Flow-conservation (mass-balance) checks with tolerance; detection of gross errors in recorded flows | Title not logged; Tamhane & Mah; 1985; venue not logged; DOI not logged | Method background for balance checks and gross-error detection | NO |  |  |
| Insights | Simultaneous data reconciliation and gross-error detection | Title not logged; Ozyurt & Pike; 2004; venue not logged; DOI not logged | Method background for extending the balance checks | NO |  |  |
| (not assigned) | (not recorded) | Title not logged; Kopec et al.; year not logged; venue not logged; DOI not logged | **Not recorded in the notes**; the team to state the intended use | NO |  |  |
| Insights, Agents / chat | Explainable recommendations combined with multi-criteria decision support | Title not logged; Özkurt; 2026; *Knowledge-Based Systems* 340, 115700; DOI 10.1016/j.knosys.2026.115700 (UNVERIFIED) | Related work on XAI with MCDM | NO |  |  |
| Process catalogue, Insights | Real slag records as a comparison point | Title not logged; Schoeman et al.; 2021; *Case Studies in Chem. & Env. Eng.* 3, 100097; DOI 10.1016/j.cscee.2021.100097 (UNVERIFIED) | Related work with real slag data (South Africa) | NO |  |  |
