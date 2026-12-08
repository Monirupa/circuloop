# CircuLoop — instructions for Claude Code

## What this project is
CircuLoop is an advisory decision-support and monitoring web app for in-plant circular economy in Indian steel plants (RVCE CS team, Experiential Learning, AY 2026/27). It is being developed into an IEEE research paper. Advisory only: no closed-loop control, ever.

Layers: (1) process model, (2) knowledge graph with provenance, (3) ML prediction with physical checks, (4) circularity indicators, routing and impact modelling, (5) explainer/recommendation + dashboard.

Stack: FastAPI + uvicorn, pandas, scikit-learn (HistGradientBoostingRegressor), SHAP, networkx MultiDiGraph saved to data/kg.json, vanilla JS dashboard.

## Standing rules (do not break)
1. **Honesty over polish.** Never invent a savings figure, accuracy figure, citation, page number or dataset property. If unknown, write "UNVERIFIED" and say how to verify it.
2. **Provenance on every fact:** source, page, basis (OBSERVED / DERIVED / ASSUMED). Scenario outputs are ASSUMED and must be labelled so.
3. **Keep two data sources distinct in all text:** slag data = Tata Steel Jamshedpur Form V (annual); energy data = UCI Steel Industry Energy Consumption (DAEWOO Steel, Korea, CC BY 4.0). They are different plants. Never present them as one plant.
4. **Call the simulation a "simulation-based digital model/twin prototype"** (Kritzinger: Digital Model / Shadow / Twin). No live plant link exists.
5. **No real plant data in public repos.** Public filings with attribution are fine.
6. Complete replacement files, not partial snippets, when giving the user files. One step at a time when guiding the user.
7. Windows/PowerShell user: no `%VAR%`; run scripts with `powershell -ExecutionPolicy Bypass -File run.ps1 -Port 8001`.
8. **Log everything in RESEARCH_NOTES.md** (see below). Update it after every meaningful step, not at the end.

## Phases (work in this order, one at a time)
1. **Data:** multi-year Tata Form V (record page numbers); verify UCI CSV date range and interval (the UCI page does not state them).
2. **Knowledge graph:** semi-automatic extraction with human verification; PROV-style provenance; SHACL-style validators; lineage traversal; entity matching across years. No embeddings/GNNs at this size. Define 5–10 competency questions the graph must answer and use them as the evaluation.
3. **Record-consistency check:** deterministic rules (Reading A: recycled separate from sold; Reading B: recycled inside sold; TOLERANCE_PCT = 2.0). Evaluate by injecting known double counts and measuring detection rate. Over-100% utilisation can come from stock drawdown, so flags keep both explanations open.
4. **Forecasting:** walk-forward validation; baselines = persistence, linear, calendar-only; a variant with the base paper's feature set. Features: hour, dow, weekend, lag1, lag4, lag96, roll4; target Usage_kWh; exclude CO2, Load_Type, reactive power, power factor (leakage). Current MAE about 4.18 kWh (re-measure, do not trust). SHAP explanations. Add physical plausibility checks.
5. **Simulation (SimPy):** discrete-event model of BF / BOF slag and material flow; fit distributions to real records (compare lognormal vs normal); calibrate to published figures (Form V totals, Indian Minerals Yearbook 2018 slag factors: BF 300–540 kg/t pig iron; steel slag 150–200 kg/t liquid steel); report percentage error against the reference figures. Optional JaamSim cross-check.
6. **Dashboard:** add a simulation page; small usability study.

## Papers (use as stated; verify DOIs before citing)
- Pistorius (2024/25), Metals 15(1), 13 — anchor base paper: real EAF plant data, XGBoost + Shapley, process-knowledge features checked against physics.
- Diaconu (2025), Annals of "Constantin Brancusi" Univ. of Targu Jiu, Eng. Series No. 3 — same UCI dataset, time-aware validation; baseline to compare MAE against. Supporting only.
- Mubarak et al. (2023), Energies 16(21), 7252 — Stack-XGBoost, steel energy forecasting. Check which dataset it uses.
- Shao et al. (2024), doi:10.3390/ma17174352 — steelmaking-casting discrete-event simulation validated vs plant records; method base for the simulation.
- Liu & Lin (2024), Buildings 14(4), 1043 — digital twin architecture (steel construction, conceptual). Related work only.
- Thapa et al. (2025), KG4S workshop — KG for circular factory; related work (competency questions, SHACL).
- Özkurt (2026), Knowledge-Based Systems 340, 115700 — XAI + MCDM; related work.
- Schoeman et al. (2021), Case Studies in Chem. & Env. Eng. 3, 100097 — real slag data, South Africa.
- Novelty claim ("no prior work checks slag-record consistency from Form V-type filings") is UNVERIFIED. Do a literature search before the paper states it.

## Known weaknesses to keep stating
Different plants for slag vs energy; scenario outputs are assumptions; no plant-staff validation; page=None on some Form V facts; stockpile share not in Form V; energy data is replayed, not live; "agent-built" KG is a goal, not yet implemented; simulation has no live plant link.

## Notes logging
Maintain `RESEARCH_NOTES.md` at the repo root using its template. After each step add: what was done, why, files changed, numbers (with how they were produced), problems, decisions, and open questions. Record exact commands and results. Mark anything not verified as UNVERIFIED. These notes become the paper's methodology and results sections, so write them precisely.
