# CircuLoop

Advisory dashboard for in-plant circular economy in a steel plant. It shows where by-products (slag) go, checks the records against a knowledge graph, forecasts energy use with a plain-language explanation, lets staff test what-if changes, records their decisions, and answers questions in a chat panel.

The slag tonnes are the Tata Steel Jamshedpur Form V figures for FY2021-22. The energy readings are the open UCI steel-plant dataset (2018), replayed in sequence. They come from different plants. Nothing is connected to plant equipment, and the app only advises.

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

The source PDFs in `data/sources/` are not in git. Tests that need them are skipped with a reason; download them from the
URLs in `data/sources_files.csv` and check each SHA-256 there.

## Run it in VS Code or Antigravity (Windows)

1. Unzip the folder and open it (**File > Open Folder**, choose the `circuloop` folder that contains `app`, `data` and `train.py`).
2. Copy `Steel_industry_data.csv` into `data\raw\`.
3. Open a terminal and run:

```
powershell -ExecutionPolicy Bypass -File run.ps1
```

4. Open http://127.0.0.1:8000. If port 8000 is busy, add `-Port 8001` to the command and open that port instead.

`run.ps1` creates the virtual environment, installs the libraries, trains the model on the first run, builds the knowledge graph and starts the server. Stop it with Ctrl+C.

### Or step by step

```
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
python train.py
python app\kg_build.py
uvicorn main:app --reload --app-dir app
```

## What is in the dashboard

| Page | What it shows |
|---|---|
| Overview | Plain-language insights, routing donuts for each slag stream, an energy gauge, the 24-hour chart, daily load profile, and the actions waiting for a decision. |
| Circular flow | An interactive map of the plant. Select any stage to see what happens, how it is circular and what to decide. Band widths show recorded tonnes. |
| Blast furnace, LD converter | Process text, where the slag is recorded to go, circularity figures, record check, actions with step-by-step guidance. |
| Plant energy | Forecast gauge, hover chart, typical daily load, model performance, SHAP explanation, actions. |
| Scenario lab | Sliders for output change, buyers lost and extra in-plant recovery, with side-by-side donuts and a flow diagram. All assumptions are labelled. |
| Decisions | Open actions and a time-stamped decision log (kept in the browser window only). |
| Records & sources | Data sources, the knowledge graph drawn as a diagram, and every fact with its source and basis. |

The status bar at the top is always visible. The **Ask CircuLoop** button opens the question assistant.

## The question assistant

`app/chat.py` matches each question to the closest example question using TF-IDF and cosine similarity (scikit-learn), picks out the stream and any percentage, and fills the answer from the live values. It uses no external service and cannot invent a number. It is not a generative model. To use a language model later, keep `classify()` and replace `answer()` with a call that is given the same values.

## What each file does

| File | Purpose |
|---|---|
| `app/prep.py` | Loads the energy CSV and builds the model inputs. |
| `train.py` | Trains the gradient boosting model, compares it with two baselines on a time-ordered test set, saves `models/energy_model.joblib`. |
| `app/narrate.py` | Turns SHAP contributions into a sentence. |
| `app/kg_build.py` | Builds the knowledge graph with source and basis on every fact, saves `data/kg.json`. |
| `app/content.py` | All dashboard wording: section text, step-by-step guidance, the flow map and its stage details. |
| `app/chat.py` | The question assistant. |
| `app/main.py` | FastAPI backend: record checks, indicators, scenarios, predictions, explanations, actions. |
| `app/static/index.html`, `style.css`, `app.js` | The dashboard. Colours are tokens at the top of `style.css`. |

## Extending it

- **More facts:** add `fact(...)` lines in `app/kg_build.py` (dust, scale, more plants). Fill in the `page` field from the PDF.
- **Live values later:** replace the replay with readings from your plant system by changing what `series` and `explain` in `app/main.py` read from.
- **Flow map:** edit `FLOW_NODES`, `FLOW_EDGES` and `FLOW_DETAIL` in `app/content.py`.
- **Thresholds:** `TOLERANCE_PCT` and `DEVIATION_X` in `app/main.py`.
- **Agents:** an agent that extracts facts from PDFs into the graph would replace the hand-entered `fact(...)` lines. Not built yet.

## Source PDFs (not in git)

The Tata Steel filings used for the slag and waste data sit in `data/sources/`, which is git-ignored. Each file's
download URL, size and SHA-256 are listed in `data/sources_files.csv`. To get them back, download each URL into the
folder shown in the `file` column, then check the hash. In PowerShell, from the project folder:

```powershell
New-Item -ItemType Directory -Force data\sources\form_v, data\sources\form_v_fy2019-20 | Out-Null
Import-Csv data\sources_files.csv | ForEach-Object { Invoke-WebRequest -Uri $_.source_url -OutFile $_.file }
Import-Csv data\sources_files.csv | ForEach-Object { $h = (Get-FileHash $_.file -Algorithm SHA256).Hash.ToLower(); "{0}  {1}" -f ($(if ($h -eq $_.sha256) {"OK  "} else {"DIFF"})), $_.file }
```

Every line should say `OK`. A `DIFF` means the publisher now serves a different file at that URL: do not use it for the
existing facts, and record the difference in `RESEARCH_NOTES.md`. Two files (`es-fy25-tsj-main-works-s.pdf` and
`es_fy25_tsj-main-works_s.pdf`) are byte-identical copies. `endef5-1.pdf` is the Galudih slag site, not Main Works.

## Deploying (later)

Push the folder to GitHub (include `data/raw/Steel_industry_data.csv` and `models/energy_model.joblib` only if the dataset licence allows it), then create a Render web service from the repo. `render.yaml` holds the build and start commands.

## Limits to state in your report

- One plant's energy data for one year and one plant's annual slag filing. Nothing is validated at a live plant.
- The flow map shows quantities only where Form V gives them. Other routes describe typical practice.
- Recommendations and chat answers are rule-based. Scenario numbers are assumptions, not predictions.
