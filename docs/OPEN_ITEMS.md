# Open items (end of Phase 8)

Every UNVERIFIED item and known limitation recorded in `RESEARCH_NOTES.md`, grouped by who must act. The notes use the
word UNVERIFIED 127 times; most occurrences are repeats of the items below. Search the notes for "UNVERIFIED" for the
exact context of each.

## Team
- **Visual checks (250 items):** fill `docs/verification/checker_1.csv` to `checker_4.csv` (72, 81, 66 and 56 rows) and import
  them with `scripts/import_confirmations.py`. Until then every Form V value and every pathway quote is UNCONFIRMED. This
  covers:
  - the 20 Phase 1 slag values and the FY2023-24 restated values;
  - the 213 extended values (all text-extraction only), with priority 1 first: the LD slag "Total Quantity Sold" FY2019-20,
    which appears only in the FY2020-21 statement's previous-year column;
  - the 17 pathway quotes;
  - the agreement on the 25-item overlap sample.
- **Paper reading:** fill `docs/paper/TRACEABILITY_FOR_PAPER.md` while reading each paper in full. Every DOI in
  CLAUDE.md is UNVERIFIED until checked, and no paper is marked as read.
- **Literature search** before any novelty claim ("no prior work checks slag-record consistency from Form V-type
  filings" is UNVERIFIED).
- **Classify the 9 unclassified names** (domain expert): BOD Sludge, BOT Sludge, Chrome Sludge, Iron Hydroxide Sludge,
  Iron Oxide, Mill Scale & Mill Sludge, Mill Sludge, Zinc dust Ash, and "Zinc fines or dust or ash or skimming in dispersible form".
- **Review the questions Claude wrote:**
  - the knowledge-graph and network competency questions;
  - the assistant evaluation questions (one known expectation error, I02);
  - the "LD Shops" → BOF mapping;
  - the assumed audience roles.
- **Pathway readings:**
  - Sagar Cements' "Contract Manufacturing (GGBS)" reading;
  - the slag type in Sagar's "Slag consumed";
  - whether "Dalmia Cement" is the lead "Dalmia Bharat";
  - the full name of "JSW Bengal";
  - whether a cement producer counts as a potential recipient.
- **Usability study** with plant staff (none yet); screen-reader check of the dashboard.

## Owner
- **API key and deployment:** whether to set `ANTHROPIC_API_KEY` and `CIRCULOOP_CHAT_ACCESS_CODE` on a public deployment
  (cost), whether to allow uploads there (`CIRCULOOP_ALLOW_UPLOAD`), and whether to commit `data/raw/Steel_industry_data.csv`
  and `models/energy_model.joblib` for the Render build (licence: UCI CC BY 4.0). See `docs/DEPLOY.md`.
- **Git:**
  - whether and when to push or merge `phase7-platform` (nothing has been pushed);
  - the `git push -u origin main` result requested in Phase 0 was never reported;
  - whether the extraction agent may call an LLM API.
- **Downloads:** the remaining matching leads in `docs/candidate_sources.md` (the Ministry of Steel page, the JSW Steel
  2024-25 waste page). The JSW Raigarh EC report link returned 404 (2026-12-13).

## Plant contact
- **Sold includes recycled?** For each stream and year, does Form V's "sold" include the recycled tonnes (reading B) or
  not (reading A)? Without this, most balance rows stay "no verdict" (11 of 16 rows flag on clean data).
- **The unsent Form V query** (`docs/drafts/form_v_query_draft.md`, to JSPCB or Tata Steel): the team decides whether to send
  it. Log any reply with its source and date before using it.
- **Recycled water (decision 2026-12-16: wait for plant data):** yearly quantities of treated effluent sent back for reuse
  (the `water_recycle` route), ideally with Main Works fresh water and effluent volumes in m3, for at least five years. Until
  then process water shows coverage (company-level ESG Factsheet rows) but is not simulated; no ASSUMED recycle share is
  used. See `docs/DATA_GAPS.md`.
- **Stockpiles:** Form V reports no stock levels, so over-100 % utilisation (FY2020-21, FY2021-22) cannot be settled.

## Engineering
- **Unsourced raw-material figures in `/api/flow`:** `app/main.py` hard-codes iron ore 1,644, coking coal 621,
  limestone 319 and dolomite 130 kg/t steel as OBSERVED, with no source. UNVERIFIED: find the source (with page) or relabel.
  Not fixed, because it would change an endpoint in the regression snapshot.
- **The meaning of 00:00 in the UCI data:** the next day's midnight or the same day's start? The walk-forward sensitivity shows
  a 1.0 % difference in mean MAE and the same model ranking. The UCI documentation still needs checking.
- ~~**Catalogue route name cut by a comma**~~: fixed 2026-12-13 (string quoted in `app/catalog/processes.yaml`; parts manifest regenerated).
- **Fresh install:** checked in Phase 8F. The knowledge graph and the walk-forward numbers reproduce exactly. A retrained
  energy model has identical metrics but different pickle bytes, so the tests use `CIRCULOOP_RETRAINED_MODEL=1` on a
  fresh checkout (README "First run"). To make the model file byte-reproducible, or to share the original file with the
  team, is an open choice.
- **The legacy single-split forecast MAE** (4.18 kWh) comes from one 80/20 split. Cite the walk-forward results instead.
- **Simulation:** crude-steel production is printed for few years, so generation is an input, not validated. The LD routing
  model is worse than the naive baseline (MAPE 148–155 % vs 62 %). There are only 3 calibration years.
- **Dashboard limits:**
  - the scenario chart shows generated tonnes and flows, not stock levels (the API has none);
  - the forecast is one step ahead;
  - the Sankey layout is simple;
  - the assistant's proposal cards were not exercised in the browser (offline mode produced none);
  - screenshots show the top of each page only.
- **Pack key collisions:** 7 verification items share a (file, page, column, value) key; a result for one applies to all.

## Known limitations to keep stating (CLAUDE.md)
- The slag data (Tata Steel Jamshedpur Form V) and the energy data (UCI DAEWOO Steel, Korea) come from different plants.
- Scenario outputs are ASSUMED; there is no plant-staff validation.
- The energy data is replayed, not live; the simulation is a digital model prototype with no live plant link.
- The "agent-built" knowledge graph is a goal, not yet implemented.
