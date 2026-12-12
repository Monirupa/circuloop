# 3D twin viewer: contract

**The twin is a viewer only and computes nothing.** Every number it shows comes from `GET /api/sim/state`. It must
not calculate flows, stocks, balances or alerts itself. CircuLoop is advisory and has no live plant link, so the
view is a "simulation-based digital model prototype", not a digital twin connected to a plant.

## What the viewer does

1. Fetch `GET /api/sim/state` (JSON, schema `app/sim/state_schema.py`).
2. Load `models/plant.glb` (this folder; one file, built in Blender by the team).
3. For each node, find the GLB object whose name equals the node's `model_part` (exact, case-sensitive match).
   A node with no matching object is listed as "not in model", never guessed or drawn from `x, y, z`.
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

`model_part` names used so far (from `app/catalog/processes.yaml` and the fixture): `blast_furnace`,
`bof_converter`, `slag_yard`, `slag_granulation_unit`, `sinter_plant`, `pellet_plant`, `rolling_mill`, `scrap_yard`,
`gas_cleaning_plant`, `gas_holder`, `power_plant`, `reheating_furnace`, `waste_heat_recovery_unit`,
`water_treatment_plant`, `refractory_store`, `acid_regeneration_plant`, `chemical_store`, `coke_oven`.

## Blender export checklist

- [ ] One file: `models/plant.glb`.
- [ ] Format: **glTF Binary (.glb)** (File > Export > glTF 2.0, Format: glTF Binary).
- [ ] **Apply transforms** (location, rotation, scale) on every object before export.
- [ ] **Name each object exactly after its `model_part`** (e.g. `blast_furnace`), one object (or one parent
      empty) per part. Names are case-sensitive; no spaces, no ".001" suffixes.
- [ ] Y-up as exported by Blender's glTF exporter (default); 1 Blender unit = 1 m.
- [ ] Check after export: open the GLB and confirm every `model_part` above that the plant has is present.
