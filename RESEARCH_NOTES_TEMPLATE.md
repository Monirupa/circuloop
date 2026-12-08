# CircuLoop — Research Notes (running log)

Purpose: a factual record of everything done, so the IEEE paper's methodology, results and limitations can be written later. Claude Code updates this after every meaningful step. Do not rewrite history; append.

## How to write an entry
Copy the template at the bottom. Be specific: exact numbers, file names, commands, versions. Mark anything unchecked as **UNVERIFIED**.

---

## 0. Project facts (fixed)
- Team: Monirupa D Purkayastha, Adarsh Rao, Brajesh Pai, Mallikarjun (RVCE CS, AY 2026/27)
- Repo: https://github.com/Monirupa/circuloop.git
- Advisory only; no closed-loop control.

## 1. Datasets
| Dataset | Source / URL | Licence | Retrieved on | Rows / years | Verified properties |
|---|---|---|---|---|---|
| UCI Steel Industry Energy Consumption | | CC BY 4.0 | | 35,040 rows | date range and interval: UNVERIFIED (check CSV) |
| Tata Steel Form V (FY ...) | | public filing | | | page numbers: |

## 2. Methods log (by phase)
### Phase 1 — Data
### Phase 2 — Knowledge graph
(extraction method, schema, nodes/edges count, provenance fields, validators, competency questions and answers)
### Phase 3 — Record-consistency check
(rules, tolerance, test cases, injected-error detection results)
### Phase 4 — Forecasting
(features, split, baselines, metrics table with MAE/RMSE/R², walk-forward folds, SHAP findings, physical-check results)
### Phase 5 — Simulation
(entities, distributions fitted, calibration targets, percentage error vs reference, runs/seeds)
### Phase 6 — Dashboard / usability study

## 3. Results tables (paste final numbers here, with the command or script that produced them)

## 4. Decisions and reasons
| Date | Decision | Alternatives considered | Reason |
|---|---|---|---|

## 5. Problems and fixes
| Date | Problem | Cause | Fix |
|---|---|---|---|

## 6. Literature
| Paper | DOI | Used for | Verified full text? | Notes |
|---|---|---|---|---|
| Pistorius 2024/25 | 10.3390/met15010013 | anchor ML base paper | | |
| Shao et al. 2024 | 10.3390/ma17174352 | simulation method | | |
| Diaconu 2025 | | UCI baseline | | |
| Mubarak et al. 2023 | | steel energy forecasting | | dataset used: UNVERIFIED |
| Liu & Lin 2024 | 10.3390/buildings14041043 | DT architecture | | |
| Thapa et al. 2025 | | KG related work | | |
| Özkurt 2026 | 10.1016/j.knosys.2026.115700 | XAI related work | | |
| Schoeman et al. 2021 | 10.1016/j.cscee.2021.100097 | real slag data | | |

Novelty search log (queries run, dates, what was found): 

## 7. Limitations (keep honest)
- Slag and energy data come from different plants.
- Scenario outputs are ASSUMED.
- No plant-staff validation.
- Energy data replayed, not live.
- Simulation has no live plant link.
- (add more as found)

## 8. Open questions / to-do
- [ ] Confirm UCI CSV date range and interval
- [ ] Extract multi-year Form V slag figures with page numbers
- [ ] Literature search to confirm novelty
- [ ] Decide whether the extraction agent may call an LLM API
- [ ] Report `git push -u origin main` result

---

## Entry template
### [YYYY-MM-DD HH:MM] Phase N — short title
- **Goal:**
- **What was done:**
- **Files changed:**
- **Commands run / output:**
- **Numbers (and how produced):**
- **Problems / decisions:**
- **UNVERIFIED items:**
- **Next step:**
