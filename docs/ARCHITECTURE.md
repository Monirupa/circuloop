# CircuLoop platform architecture (design)

Status: **design for Phase 7 onward**. This document describes what will be built. It does not claim that any
module below exists or works; each module's status is tracked in `RESEARCH_NOTES.md`.

CircuLoop is an advisory decision-support platform. A user uploads a factory dataset, and every later module is
built from that upload. Rules that hold for every module:

- **Nothing plant-specific is hard-coded in new code.** Plant names, process lists, quantities and bands come from
  the upload or from the process catalogue (with a cited source), never from constants in code.
- **Every fact carries provenance**: `source_doc`, `page`, and `basis` (OBSERVED / DERIVED / ASSUMED).
  Missing provenance is allowed only as `basis = ASSUMED`, `source_doc = "user upload"`, and is reported.
- **Advisory only.** No module writes to plant equipment. The 3D twin is a viewer and computes nothing.
- **Data availability is computed, never stored.** Whether a catalogue process has data is derived from the
  current upload at request time.
- **Drawing positions never feed a model.** Catalogue `viz` blocks are display hints only.

## Data flow

```
upload (CSV / XLSX)
  -> 1 ingest: column mapping -> canonical long-format facts -> quality report
  -> 2 knowledge graph + process catalogue (coverage computed from the upload)
  -> 3 simulation (state, flows, timeline)
  -> 4 forecast (per material and period, with baselines and held-out errors)
  -> 5 insights (consistency checks, validators, competing explanations, no verdicts)
  -> 6 agents / chat (answers grounded in facts and insights)
  -> 7 dashboard (pages reading the endpoints above)
  -> 8 3D twin viewer (reads simulation state; renders a Blender GLB)
```

Each upload gets an id. All derived artefacts for an upload live under `uploads/<id>/` (git-ignored).

## Modules

### 1. Ingest

| | |
|---|---|
| **Inputs** | A CSV or XLSX file uploaded by the user; the user's confirmed column mapping. |
| **Outputs** | Canonical long-format facts (one row per fact: `period, process_id, material, direction, quantity, unit, basis, source_doc, page, note`), quantities normalised to t, MWh, m3 or GJ; a suggested mapping (JSON); a quality report (JSON) from the validators. |
| **Files** | `app/ingest/schema.py` (Pydantic models, unit conversion table), `app/ingest/mapping.py` (rule-based mapping suggestion), `app/ingest/store.py` (save upload, apply mapping, build report); storage `uploads/<id>/`. |
| **Endpoints** | `POST /api/upload` (save file, return id and suggested mapping); `POST /api/upload/{id}/mapping` (apply a confirmed or edited mapping, return canonical facts summary and quality report). |
| **Rules** | Unknown units are rejected, not guessed. Negative quantities are rejected. No LLM call. |

### 2. Knowledge graph and process catalogue

| | |
|---|---|
| **Inputs** | Canonical facts of an upload; `app/catalog/processes.yaml`. |
| **Outputs** | A graph per upload: process and material nodes, flow edges carrying the fact's provenance; per catalogue process, `data_available` computed from the upload's facts. |
| **Files** | `app/catalog/processes.yaml` (process families, inputs, outputs, reuse routes, data fields needed, cited bands or `null`, `viz` hints); a catalogue loader and graph builder (to be written). |
| **Endpoints** | `GET /api/catalog` (catalogue); `GET /api/upload/{id}/graph`; `GET /api/upload/{id}/coverage` (data_available per process). |

### 3. Simulation

| | |
|---|---|
| **Inputs** | Graph facts of an upload (flows per process, material and period). |
| **Outputs** | A simulation state: nodes, flows, a timeline (flows, stocks, alerts per step) and an evidence map from each flow to OBSERVED / DERIVED / ASSUMED, conforming to `app/sim/state_schema.py`. |
| **Files** | `app/sim/state_schema.py` (Pydantic contract shared with the twin viewer); a simulation engine (to be written); fixture `data/samples/sim_state_example.json` (SYNTHETIC) until the engine exists. |
| **Endpoints** | `GET /api/sim/state` (fixture for now; later `?upload=<id>`). |

### 4. Forecast

| | |
|---|---|
| **Inputs** | Time series of a material and process from the canonical facts. |
| **Outputs** | Forecasts with intervals; errors on a held-out final block against persistence and calendar-only baselines. |
| **Files** | A forecasting module (to be written) generalising the existing energy forecaster to any uploaded series. |
| **Endpoints** | `GET /api/upload/{id}/forecast`. |

### 5. Insights

| | |
|---|---|
| **Inputs** | Graph and simulation of an upload. |
| **Outputs** | Flow-conservation results per process and period (two readings where routing is ambiguous), validator violations, competing explanations with the fact that would separate them. Never a single verdict. |
| **Files** | Generalised from `app/consistency.py` (to be refactored so no process name is fixed in code). |
| **Endpoints** | `GET /api/upload/{id}/insights`. |

### 6. Agents and chat

| | |
|---|---|
| **Inputs** | Facts, insights and their provenance for an upload. |
| **Outputs** | Answers that cite the facts they use; no number that is not in the facts or derived from them. |
| **Files** | Generalised from `app/chat.py`. Whether an LLM may be called is an open decision (`RESEARCH_NOTES.md` section 8). |
| **Endpoints** | `POST /api/upload/{id}/chat`. |

### 7. Dashboard

| | |
|---|---|
| **Inputs** | The endpoints above. |
| **Outputs** | Pages: upload and mapping, quality report, catalogue coverage, graph, simulation, forecast, insights, chat; link to the twin viewer. |
| **Files** | `app/static/` (vanilla JS). |
| **Endpoints** | None of its own; it only reads. |

### 8. 3D twin viewer

| | |
|---|---|
| **Inputs** | `GET /api/sim/state`; `app/static/twin/models/plant.glb` (built later by the team in Blender). |
| **Outputs** | A 3D view: each state node is matched to the GLB object whose name equals its `model_part`; flows and alerts are drawn from the timeline. |
| **Files** | `app/static/twin/index.html` (placeholder until built), `app/static/twin/README.md` (contract and Blender export checklist), `app/static/twin/models/`. |
| **Endpoints** | None of its own; it only reads `/api/sim/state`. |
| **Rule** | The viewer computes nothing. All numbers come from the state endpoint. |

## Implementation status (Phase 7 parts 3, 5 and 6, added 2026-12-12)

Intended use only; papers named here are design references whose full text the team has not read (see
`docs/DESIGN_TRACEABILITY.md`; every DOI UNVERIFIED unless the notes verified it).

- **Simulation** (`app/sim/engine.py`, `scenarios.py`, `validate.py`, `state.py`, `routes.py`): simulation-based digital
  model prototype on any upload (no live plant link). Calibration / held-out validation with fixed rules; scenarios
  are ASSUMED differences against a paired baseline; couplings without a sourced coefficient give direction only;
  series are summed only through a declared catalogue `part_of`.
- **Forecast** (`app/forecast/explain.py`, `generic.py`, `routes.py`; `scripts/energy_walkforward.py`,
  `energy_physical_checks.py`): walk-forward evaluation of the UCI energy model (fold models in `models/walkforward/`,
  not used by the app); SHAP for the last fold; forecasts for upload series by a length rule, every output ASSUMED.
- **Insights** (`app/insights/rules.yaml`, `engine.py`, `routes.py`): declarative rules over the platform outputs;
  every number in an insight is traced to a source value; severity capped at review for ASSUMED or unconfirmed
  evidence; no savings, cost or price figures; audience roles are ASSUMED labels.

- **By-product matching** (`app/matching/engine.py`, `routes.py`; data in `data/matching/`): for a stream of an upload,
  documented external pathways grouped by evidence class (confirmed pathway, processing partner, potential recipient,
  unverified lead), then alphabetically; four criteria shown as met / not met / unknown with reasons; no score, no
  weights, no prices, no ranking of companies, and no claim that a company takes a particular plant's material. Quotes
  are verified against the cited page text by `scripts/verify_pathway_quotes.py` and await the team's visual check.
  Feeds insight rule R13 and the assistant's read-only `get_pathways` tool.

- **Platform dashboard** (`/platform`, `app/static/platform/`; helper endpoints in `app/platform_api.py`): a
  plain-JavaScript dashboard for plant staff built on the platform APIs only (Actions, Flows, Process families,
  Upload and quality, Provenance; later pages shown as "next release"). Every figure carries a basis badge and an
  UNCONFIRMED marker when not team-confirmed; SYNTHETIC uploads show a banner on every page; text from uploads is
  rendered as text. Design rules in `docs/DASHBOARD_DESIGN.md`; browser smoke test `scripts/ui_smoke.py`.

## Relation to the existing single-plant app

The existing dashboard (Form V slag records, UCI energy data) keeps running unchanged while the platform is built.
Its endpoints and results are covered by the 23-response regression snapshot and must stay byte-identical.
