# 3D twin viewer: contract

**The twin is a viewer only and computes nothing.** Every number it shows comes from `GET /api/sim/state`. It must
not calculate flows, stocks, balances or alerts itself. CircuLoop is advisory and has no live plant link, so the
view is a "simulation-based digital model prototype", not a digital twin connected to a plant.

## What the viewer does

1. Fetch `GET /api/sim/state` (JSON, schema `app/sim/state_schema.py`).
2. Load `models/plant.glb` (this folder; one file, built in Blender by the team).
3. For each node, find the GLB object whose name equals the node's `model_part` (exact, case-sensitive match).
   **Fallback (Phase 7 step 3e):** a node whose `model_part` is missing from `plant.glb` (or when there is no
   `plant.glb` yet) is drawn as a **labelled generic box** at its `x, y, z`, with its `label` and `model_part` shown,
   and listed as "not in model". It is never matched to another object by a similar name. The state lists these parts
   in `missing_model_parts`.
4. Draw each flow between its two nodes' objects; step through `timeline` to animate flows, stocks and alerts.
5. Show each flow's evidence (OBSERVED / DERIVED / ASSUMED), and show `data_label` prominently. While the state
   is the fixture it says SYNTHETIC.

## Fields of `/api/sim/state`

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | integer | Contract version (now 1). |
| `synthetic` | boolean | `true` if the data is synthetic; then `data_label` contains "SYNTHETIC". |
| `data_label` | string | Human-readable description of the data; show it on screen. |
| `units` | object | Units of numbers, e.g. `{"flows": "t per step", "stocks": "t"}`. |
| `nodes[]` | list | Plant parts. |
| `nodes[].id` | string | Unique node id, used by flows, stocks and alerts. |
| `nodes[].label` | string | Display name. |
| `nodes[].type` | string | e.g. process, route, storage. |
| `nodes[].model_part` | string | **Exact object name in `plant.glb`** (lower case, digits, underscores). |
| `nodes[].x`, `.y`, `.z` | number 0-100 | Drawing hints only (fallback layout, labels). Never used in any calculation. |
| `flows[]` | list | Material movements. |
| `flows[].id` | string | Unique flow id. |
| `flows[].from`, `flows[].to` | string | Node ids. |
| `flows[].material` | string | Material name. |
| `timeline[]` | list | Steps in increasing `t`. |
| `timeline[].t` | integer | Step number. |
| `timeline[].period` | string | Period label. |
| `timeline[].flows` | object | `{flow id: tonnes}` for every flow id. |
| `timeline[].stocks` | object | `{node id: tonnes}` for nodes that hold stock. |
| `timeline[].alerts[]` | list | `{node, message, level}`, level one of info, warning, alarm. |
| `evidence` | object | `{flow id: "OBSERVED" \| "DERIVED" \| "ASSUMED"}` for every flow id. |
| `timeline[].kind` | string, optional | calibration, validation or forecast (simulation runs only). |
| `timeline[].intervals` | object, optional | Forecast steps: `{flow id: {median, lo, hi}}`, 90 % interval. |
| `upload_id`, `scenario`, `run_id`, `generated_at` | optional | Which upload and scenario produced the state (simulation runs only). |
| `validated` | optional | `true` = checked against held-out periods (not "passed"), `false`, or `"unvalidated"`. |
| `version_set`, `distribution` | optional | Which printed version set and share distribution the state shows; others exist and none is preferred. |
| `required_model_parts`, `missing_model_parts` | optional | Parts this state needs, and those not found in `plant.glb` (drawn as generic boxes). |
| `not_modelled` | optional | Families or streams not modelled, with the reason ("not modelled: data needed") and missing fields. |
| `notes` | optional | Plain-language caveats to show with the state. |

Since step 3e the units are per stream: `units["stream:<id>"]` (t, MWh, GJ or m3).
With no query parameters `GET /api/sim/state` still returns the SYNTHETIC fixture, unchanged.

`model_part` names used so far (from `app/catalog/processes.yaml` and the fixture): `blast_furnace`,
`bof_converter`, `slag_yard`, `slag_granulation_unit`, `sinter_plant`, `pellet_plant`, `rolling_mill`, `scrap_yard`,
`gas_cleaning_plant`, `gas_holder`, `power_plant`, `reheating_furnace`, `waste_heat_recovery_unit`,
`water_treatment_plant`, `refractory_store`, `acid_regeneration_plant`, `chemical_store`, `coke_oven`.
The full list, with the catalogue process or route each part belongs to, is generated from the catalogue into
`models/parts_manifest.json` (18 parts). Stock nodes and destinations that are not catalogue routes get generic
part names (e.g. `stock_bf_slag_bf_slag`, `use_sold`): they are expected to be missing and are drawn as boxes.

## Blender export checklist

- [ ] One file: `models/plant.glb`.
- [ ] Format: **glTF Binary (.glb)** (File > Export > glTF 2.0, Format: glTF Binary).
- [ ] **Apply transforms** (location, rotation, scale) on every object before export.
- [ ] **Name each object exactly after its `model_part`** (e.g. `blast_furnace`), one object (or one parent
      empty) per part. Names are case-sensitive; no spaces, no ".001" suffixes.
- [ ] Y-up as exported by Blender's glTF exporter (default); 1 Blender unit = 1 m.
- [ ] Check after export: open the GLB and confirm every `model_part` above that the plant has is present.

## The viewer as built (2026-12-16)

The viewer is the **Twin view** page of the platform dashboard (`/platform#/twin`, `app/static/platform/js/pages/twin.js`).
`/static/twin/index.html` forwards there, passing `upload_id` and `scenario` from its query string.

- **Data:** `GET /api/sim/state` only: the fixture when no upload is chosen, else `?upload_id=&scenario=&distribution=`.
  Upload and scenario choices come from `/api/platform/uploads` and `/api/sim/scenarios`. The viewer computes no flow,
  stock, balance or alert. It only scales drawing sizes (line width, fill height) to the largest value of the same unit
  in the state.
- **Drawing:** no 3D library and no download. An isometric projection in plain SVG, rotatable in 90-degree steps. While
  `plant.glb` does not exist, **every node is a labelled generic box** at its `x, y, z` (the fallback above), with its
  `model_part` in the tooltip and a "not in model" list. Box height depends on the node type only (process, route,
  storage), never on data.
- **Flows:** a curve between the two boxes, width by tonnes (per unit), and colour by evidence: OBSERVED, DERIVED or
  ASSUMED, with ASSUMED also dashed. Moving dots show the direction. A zero flow is drawn thin and grey. Forecast steps
  show the 90 % interval in the side panel.
- **Stocks:** storage boxes fill to the step's level relative to their largest level in the timeline, with the tonnes
  in text. Opening stock is unknown; the API's own note says so.
- **Alerts:** the step's alerts ring their node (amber for warning, red for alarm) and are listed in the side panel.
- **Time:** a slider and a play button step through `timeline`. Each step shows its period and kind (calibration,
  validation or forecast).
- **Honesty on screen:** `data_label`, the SYNTHETIC banner when `synthetic`, `validated` status, the notes and the
  not-modelled list are always shown. The page title says "simulation-based digital model prototype (no live plant
  link)". The word "digital twin" is not used as a claim.
- **Accessibility:** a table of the current step's flows and stocks gives the same data as the drawing, and the
  controls work with the keyboard.

### Additions (2026-12-16, later the same day)
- **Shapes:** `js/twin3d.js` draws simple industrial shapes by `model_part` name, or by node type when the name has no
  shape: blast furnace with stoves, converter, mill and furnace halls, coke-oven battery, sinter and pellet halls, power
  plant with stacks and a cooling tower, gas holder, water-treatment tanks, slag, scrap and refractory heaps (heap height
  shows the stock level relative to that part's own highest level). The shapes are illustrative; the positions are the
  catalogue's drawing hints, not the plant's real layout. The page says so.
- **Views:** a plan view (isometric, 4 rotations) and a 3D view (perspective; drag to orbit, scroll or buttons to zoom,
  buttons to tilt). No 3D library: flat-shaded polygons in SVG, drawn far to near.
- **Change the factory (what-if):** the Scenario lab's levers, inside the Twin view. Apply runs `POST /api/sim/run` as
  the scenario `twin_whatif` (overwritten each time), then redraws from `GET /api/sim/state` for that scenario. Flows
  that changed glow, labelled with the change against the baseline taken from the run's `differences` (median, 5th to
  95th percentile; ASSUMED). Choosing a saved scenario re-runs it to get its differences (paired with the baseline, so
  the result is the same). Scenarios change the forecast steps only.
