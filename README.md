# CircuLoop

CircuLoop is an **advisory decision-support and monitoring web app for in-plant circular economy in an Indian integrated
steel plant** (RVCE CS team, Experiential Learning, AY 2026/27), developed towards an IEEE paper. It traces where
by-products such as slag go, checks the published records for consistency, forecasts energy use, simulates what-if
changes, matches by-products to documented external uses, and explains everything with its evidence. **It only
advises. Nothing connects to plant equipment, and nothing here is a live digital twin.**

Two data sources are kept separate everywhere:
- **Slag and waste:** the public Tata Steel Jamshedpur (Main Works) Form V environmental statements, FY2019-20 to FY2025-26.
- **Energy:** the public UCI Steel Industry Energy Consumption dataset (DAEWOO Steel, Korea, 2018, CC BY 4.0).

**They are different plants and are never presented as one.** A SYNTHETIC test factory is used to test the code; it is
labelled on every page.

---

## For the paper: start here

| Read | What it gives you |
|---|---|
| [`RESEARCH_NOTES.md`](RESEARCH_NOTES.md), section "Paper brief" at the top | A guide to the work: phases, methods, headline results with their sources, decisions, limitations and where each detail is logged. The rest of the file is the dated log (methods, commands, numbers, problems), written as the work happened. |
| [`docs/FINAL_STATE.md`](docs/FINAL_STATE.md) | One page: what exists, what each module does, what is deliberately not claimed. |
| [`docs/paper/tables/`](docs/paper/tables/) | Every results table, generated from the results files by `scripts/build_paper_tables.py`. Each file names its source and SHA-256. **Cite these; do not retype numbers.** |
| [`docs/paper/claims_register.csv`](docs/paper/claims_register.csv) | Each claim the paper might make: status (supported / partly / unsupported / pending team check), evidence file and line, and wording to avoid. |
| [`docs/paper/TRACEABILITY_FOR_PAPER.md`](docs/paper/TRACEABILITY_FOR_PAPER.md) | Which design decision rests on which paper. **No paper has been read in full by the team yet**; fill the columns while reading. |
| [`docs/paper/figures.md`](docs/paper/figures.md) and [`docs/screens/`](docs/screens/) | Screenshots with captions stating the data source and whether it is SYNTHETIC. |
| [`docs/OPEN_ITEMS.md`](docs/OPEN_ITEMS.md), [`docs/DATA_GAPS.md`](docs/DATA_GAPS.md) | What is unverified or missing, and who must act. |
| [`CLAUDE.md`](CLAUDE.md) | The project's standing rules: honesty, provenance, naming, the two-plant rule, known weaknesses. |

**Rules the paper must keep** (from `CLAUDE.md` and the claims register):
- never invent a number, citation or page; mark anything unchecked UNVERIFIED;
- call the simulation a **"simulation-based digital model / twin prototype"** (Kritzinger: digital model), never a digital twin;
- **no savings, cost, price or tonnes-saved figure**;
- no company is said to buy or take the plant's material;
- the Form V values are text-extracted and **await the team's visual check** (`docs/verification/`);
- the novelty claim needs a literature search first.

---

## What the system does

| Module | Code | What it does |
|---|---|---|
| Data extraction | `scripts/extract_form_v*.py`, `scripts/extract_tata_esg.py` | Reads the public PDFs into CSV facts with source, PDF and printed page, printed text, basis (OBSERVED / DERIVED / ASSUMED) and SHA-256. Text-extraction only; every value goes on a visual-check list. |
| Knowledge graph | `app/kg_build.py`, `data/kg.json` | Slag facts with provenance; lineage back to the source page. |
| Record-consistency check | `app/consistency.py` | Balances produced against recycled and sold under two readings (recycled separate from, or inside, sold; tolerance 2 %). Flags rows for review; never calls them errors. |
| Upload and quality | `app/ingest/` | Any CSV / XLSX in a fixed column schema becomes canonical facts; unit checks; person-confirmed unit overrides. |
| Process network | `app/graph/` | Network from any upload; coverage per catalogue family; balances; lineage; Sankey data. |
| Process catalogue | `app/catalog/processes.yaml` | Ten circular-economy families of an integrated steel plant (BF slag, LD slag, dust and sludge, mill scale, internal scrap, by-product gases, waste heat, process water, refractory, spent chemicals), their data fields and typical reuse routes (ASSUMED). |
| Simulation | `app/sim/` | Simulation-based digital model prototype of by-product routing: fitted on calibration years, checked on held-out years against naive baselines, forecast with intervals, scenarios (ASSUMED) with couplings as direction only unless a coefficient is given. |
| Energy forecasting | `train.py`, `scripts/energy_walkforward.py`, `app/forecast/` | Gradient boosting on lag and calendar features, walk-forward validation against four baselines, SHAP explanations; simple forecasts for upload series. |
| Insight engine | `app/insights/` | 13 rules that turn results into advisory insights with evidence, severity caps and "what would change this". |
| Assistant | `app/assistant/` | Answers questions from the platform APIs only, with citations; proposals need a person's confirmation; works offline. |
| By-product matching | `app/matching/`, `data/matching/` | Documented external pathways for a stream (confirmed / processing partner / potential recipient / unverified lead), each with a short verified quote. No scores, no buyers. |
| Team verification | `app/verification.py`, `docs/verification/` | 305 visual-check items split across four people; confirmations change evidence status only. |
| Dashboards | `app/static/platform/` (`/platform`), `app/static/` (`/`) | The platform dashboard (pages listed below, including the Twin view) and the original single-plant dashboard. |
| Deployment safety | `app/hosting.py`, `docs/DEPLOY.md` | Hosted mode with uploads off by default, limits, cleanup, a health endpoint, a secrets scan. |

### The platform dashboard (`/platform`)
Actions; Flows (Sankey); Process families; Pathways; Scenario lab; **Twin view**; Forecast and alerts; Upload and
quality; Provenance; Assistant; and "What this system can and cannot tell you" (validation and limits).

**The Twin view** draws the simulation state (`GET /api/sim/state`) of the chosen upload as a plant:
- **Layout:** a plan view or a 3D view (drag to orbit), with illustrative industrial shapes on an illustrative steelworks layout (switchable to the catalogue positions).
- **Data shown:** flows coloured by evidence, stocks as heaps, alerts, and a timeline over calibration, validation and forecast years.
- **What-if:** a "Change the factory" panel reruns the simulation and highlights the changed flows.
- **Families with no data** are drawn grey and labelled "Needs data". The viewer computes nothing; every number comes from the API.

---

## Data used

| Data | Where | Basis |
|---|---|---|
| Form V slag, waste and water rows, Main Works, FY2019-20 to FY2025-26 | `data/samples/tata_formv_as_upload.csv`, `tata_formv_extended.csv`, `tata_formv_water.csv` | OBSERVED, text-extraction only, visual check pending |
| Tata Steel Limited company-level water and solid waste, FY2020-21 to FY2024-25 (IR 2024-25 ESG Factsheet) | `data/samples/tata_company_esg.csv` | OBSERVED (+ DERIVED unit conversions); **company level, not Main Works** |
| UCI Steel Industry Energy Consumption (DAEWOO Steel, Korea, 2018) | `data/raw/Steel_industry_data.csv` (not in git) | OBSERVED, CC BY 4.0, a different plant |
| Matching documents (JSW Cement prospectus, Sagar Cements report, slag guidelines, Tata reports) | `data/matching/`, sources in `data/sources_files.csv` | quotes of at most 25 words, verified against page text |
| SYNTHETIC factory | `data/samples/synthetic_factory.csv` | ASSUMED; test data only |

Every source file's URL, size and SHA-256 are in `data/sources_files.csv`. The PDFs themselves are not in git (see below).

---

## Run it

On a computer where the project is already set up:

```powershell
cd C:\Users\Monirupa\Downloads\circuloop_v3\circuloop
```

```powershell
venv\Scripts\python.exe -m uvicorn main:app --app-dir app --port 8000
```

Open http://127.0.0.1:8000/platform (new dashboard) or http://127.0.0.1:8000/ (original dashboard). Pick a sample in
the **Upload** menu. Keep the window open while you use it; stop with Ctrl+C.

## First run from a fresh checkout (Windows PowerShell)

A fresh `git clone` lacks four git-ignored things: the UCI energy CSV, the trained model, `data/kg.json` and the
walk-forward fold models. Checked in a fresh clone on 2026-12-13 (RESEARCH_NOTES Phase 8F). Run these from the
`circuloop` folder:

```powershell
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
```

1. Put `Steel_industry_data.csv` (UCI Steel Industry Energy Consumption, CC BY 4.0) into `data\raw\`.
2. Create the model and the knowledge graph (about 10 seconds):

```powershell
venv\Scripts\python.exe train.py; venv\Scripts\python.exe app\kg_build.py
```

3. Create the walk-forward fold models used by the SHAP panel (about 2 minutes). This also rewrites three result files
   with a new date and model hashes but identical numbers; restore them afterwards:

```powershell
venv\Scripts\python.exe -I scripts\energy_walkforward.py; git checkout -- results/energy_walkforward.md results/energy_walkforward_folds.json results/energy_walkforward.csv
```

4. Run the tests. A retrained model has the same metrics but different file bytes, so tell the tests to check its holdout
   MAE against `results/energy_holdout.csv` instead of the original file's SHA-256:

```powershell
$env:CIRCULOOP_RETRAINED_MODEL = "1"; venv\Scripts\python.exe -m unittest discover -s tests
```

The project's own start script does the venv, install, training and knowledge-graph steps and starts the original
dashboard: `powershell -ExecutionPolicy Bypass -File run.ps1 -Port 8001`.

## Source PDFs (not in git)

The public filings and reports sit in `data/sources/`, which is git-ignored. To get them back, download each URL into
the path in the `file` column of `data/sources_files.csv`, then check the hash. In PowerShell, from the project folder:

```powershell
Import-Csv data\sources_files.csv | ForEach-Object { New-Item -ItemType Directory -Force (Split-Path $_.file) | Out-Null; Invoke-WebRequest -Uri $_.source_url -OutFile $_.file }
```

```powershell
Import-Csv data\sources_files.csv | ForEach-Object { $h = (Get-FileHash $_.file -Algorithm SHA256).Hash.ToLower(); "{0}  {1}" -f ($(if ($h -eq $_.sha256) {"OK  "} else {"DIFF"})), $_.file }
```

Every line should say `OK`. A `DIFF` means the publisher now serves a different file at that URL: do not use it for the
existing facts, and record the difference in `RESEARCH_NOTES.md`. Two files (`es-fy25-tsj-main-works-s.pdf` and
`es_fy25_tsj-main-works_s.pdf`) are byte-identical copies. `endef5-1.pdf` is the Galudih slag site, not Main Works.

## Tests and checks

| Check | Command |
|---|---|
| All tests (built-in unittest) | `venv\Scripts\python.exe -m unittest discover -s tests` |
| Browser smoke test (headless Edge, all pages, 3 samples, 1024 px, keyboard walk, XSS) | `venv\Scripts\python.exe -I scripts\ui_smoke.py --base http://127.0.0.1:8000` |
| Secrets scan over the git history | `venv\Scripts\python.exe -I scripts\scan_secrets.py` |
| Paper tables from the results files | `venv\Scripts\python.exe -I scripts\build_paper_tables.py` |
| Quote verification for the matching records | `venv\Scripts\python.exe -I scripts\verify_pathway_quotes.py` |

A 23-response regression snapshot of the original dashboard (16 GET endpoints and 7 chat answers), taken before the Phase 7 branch began, was kept byte-identical through every later phase (procedure in
the notes).

## Repository layout

| Folder | Contents |
|---|---|
| `app/` | FastAPI backend and both dashboards (`static/platform/` is the new one; `static/twin/` holds the viewer contract) |
| `data/` | Samples, extraction CSVs, visual-check lists, matching records, source inventory (`sources/` and `raw/` are not in git) |
| `scripts/` | Extraction, evaluation, report, pack-building and check scripts |
| `results/` | Published evaluation results (do not edit by hand) |
| `docs/` | Design, traceability, paper pack, verification pack, screenshots, deployment, open items |
| `tests/` | Unit and integration tests |

## Deploying

See [`docs/DEPLOY.md`](docs/DEPLOY.md). In hosted mode uploads are off by default and the assistant is offline unless
both an API key and an access code are set. Never commit a key or any real plant data (CLAUDE.md rule 5).

## Limits to state in any report

- **Two plants:** the slag data (one Indian plant's public annual filings) and the energy data (one Korean plant, one year, replayed) are different plants.
- **Nothing is validated at a live plant**, and no plant staff have used the tool yet.
- **Simulation:** some routing models are worse than naive baselines (the LD routing model among them). Scenario outputs are ASSUMED.
- **Form V values** are text-extracted, with a team visual check pending.
- **Families without data:** by-product gas, waste heat, internal scrap, refractory and others have no public plant-level data. They show "Needs data" (see `docs/DATA_GAPS.md`).
- **Water:** shows coverage from company-level rows only, and is not simulated until the plant provides recycled-water figures.
