# CircuLoop platform dashboard: design rules and page map

Status: written and committed before any UI code (Phase 7A, sub-step 7A-1).
Location: `/platform`, static files in `app/static/platform/`. The old dashboard at `/` is unchanged; its
`index.html` and `style.css` are not edited. The only change to the old dashboard is a "Platform" link added in `app.js`.

## 1. Audience and question

Plant staff who decide what to do with by-products and process streams. Every page answers
**"what should I look at today, why, and how sure are we"**, not "what are the charts".
The dashboard is advisory decision support. It is not connected to plant control and never will be.

## 2. Page map (navigation grouped by task)

| Group | Page | Route (hash) | Main APIs |
|---|---|---|---|
| Today | Actions | `#/actions` | `GET /api/insights/{id}` (filters `family`, `severity`, `audience`), `GET /api/insights/{id}/{iid}/why`, `POST /api/insights/{id}/{iid}/status` |
| Materials | Flows | `#/flows` | `GET /api/network/{id}/sankey?unit=&period=`, `GET /api/network/{id}/coverage`, `GET /api/network/{id}/lineage?flow=` |
| Materials | Process families | `#/families`, `#/family/{family}`, `#/family/_unclassified` | `GET /api/platform/catalogue`, `GET /api/network/{id}/coverage`, `GET /api/network/{id}/balance`, `GET /api/network/{id}`, `GET /api/insights/{id}?family=`, lineage |
| Data | Upload and quality | `#/upload` | `POST /api/upload`, `POST /api/upload/{id}/mapping`, `GET /api/platform/uploads/{id}`, `GET /api/platform/units`, coverage, `GET /api/network/{id}` (unmatched / unclassified) |
| Data | Provenance | `#/provenance` | lineage and "why" endpoints; the same component as the right-hand drawer, opened full width |
| Plan | Scenario lab | `#/scenarios` | `GET /api/sim/scenarios?upload_id=`, `POST /api/sim/run`, `GET /api/sim/model-parts?upload_id=`, `POST /api/platform/uploads/{id}/scenario-notes` |
| Plan | Forecast and alerts | `#/forecast` | `GET /api/forecast/{id}/series`, `GET /api/forecast/{id}?series=`, `GET /api/forecast/explain?index=`, `GET /api/platform/energy-walkforward`, `GET /api/insights/{id}?` (rule R8 only for alerts) |
| Plan | Pathways | `#/pathways` | `GET /api/matching/sources`, `GET /api/matching/{id}?stream=&iron=&free_lime=&quantity=&lat=&lon=`, `GET /api/matching/{id}/why?pathway_id=` |
| Materials | Potential buyers | `#/buyers` | `GET /api/matching/buyers?upload_id=&period=` (companies and industries per by-product group: BF slag; LD slag; dust, sludge and mill scale) |
| Help | Assistant (page `#/assistant` and a dock on every page) | `#/assistant` | `GET /api/assistant/status`, `POST /api/assistant/chat`, `POST /api/assistant/proposals/{id}/confirm`, `GET /api/platform/eval-questions` |
| Help | What this system can and cannot tell you | `#/validation` | `GET /api/sim/validation?upload_id=`, `GET /api/platform/validation-summary`, `GET /api/platform/energy-walkforward`, coverage |

Top bar on every page: upload selector (`GET /api/platform/uploads`, which lists uploads and the three samples;
a sample is loaded with `POST /api/platform/samples/{name}`), period selector (periods come from the coverage API),
assistant mode badge (`GET /api/assistant/status` → `mode`).

### New read-only helper endpoints (added; no existing endpoint changes)

The existing APIs have no way to list uploads, list the catalogue's families or describe ambiguous units before a
mapping is applied, and the network and lineage responses carry no fact notes. The dashboard needs these, so six small endpoints are added in `app/platform_api.py`:

| Endpoint | Returns | Source |
|---|---|---|
| `GET /api/platform/uploads` | uploads on disk (id, file name, time, mapped or not, SYNTHETIC flag) and the sample names | `uploads/*/meta.json`, `data/samples/*.csv` |
| `POST /api/platform/samples/{name}` | a new upload made from a sample with its suggested mapping applied | existing `save_upload` + `apply_upload_mapping` |
| `GET /api/platform/uploads/{id}` | stored meta, suggested mapping and quality report | `uploads/<id>/` |
| `GET /api/platform/uploads/{id}/facts` | canonical facts with `fact_id` (r1, r2, … as the network numbers them) and notes, so the drawer can show printed page and printed text | `uploads/<id>/canonical.csv` |
| `GET /api/platform/catalogue` | families (id, name, fields needed, reuse routes with basis) and declared couplings with the text "effect: {direction} {affects}, not quantified" when the coefficient is null, as `app/sim/scenarios.py` states it | `app/catalog/processes.yaml` |
| `GET /api/platform/units` | the ambiguous-unit messages, the canonical units and the short-ton statement | `app/ingest/schema.py`, `app/ingest/quality.py` (`SHORT_TON_T`) |
| `GET /api/platform/energy-walkforward` (7B) | walk-forward fold table and baselines (`results/energy_walkforward.csv`), fold flag rates and the last fold's test block range (for SHAP) from `results/energy_walkforward_folds.json` | results files, read only |
| `GET /api/platform/validation-summary` (7B) | injected-error detection summary, definitions and limitations (`results/consistency_evaluation.json`), and the "Limitations" list of `RESEARCH_NOTES.md` §7 | results and notes, read only |
| `GET /api/platform/eval-questions` (7B) | the committed evaluation questions (id, kind, question text only) for example prompts | `scripts/assistant_eval_questions.json` |
| `POST /api/platform/uploads/{id}/scenario-notes` (7B) | stores who entered scenario coefficients and why, in `uploads/<id>/scenario_notes/<name>.json` (not in `scenarios/`, which the simulation reads); the scenario API itself accepts only name, levers and coefficients | uploads/, git-ignored |

SYNTHETIC flag rule: an upload is SYNTHETIC when any fact's `source_doc` or `note` contains the word "SYNTHETIC".

## 3. Content rules

1. **Every number comes from an API call.** No number, name or plant fact is hard-coded in the UI. Family names,
   periods, units, statuses, thresholds and counts all come from responses. Test fixtures appear only in tests.
2. **Units always shown.** No scientific notation. Thousands separators (en-IN grouping is not used: plain
   `1,234,567` style, so that figures read the same as the API text). Intervals are written
   "median (5th to 95th percentile)". One helper (`format.js`) does all formatting, with tests.
3. **Evidence is always visible.** Every figure that comes from a fact carries a Badge with the text
   OBSERVED, DERIVED or ASSUMED. A second marker **UNCONFIRMED** is added when the check is not team-confirmed
   or the value rests on text extraction only (for example a note "visual check NO"). Colour is never the only
   signal: the text label is always shown.
4. **Honesty on screen.**
   - A permanent slim banner: "Advisory decision support. Not connected to plant control."
   - Uploads flagged SYNTHETIC show a prominent SYNTHETIC banner on every page.
   - A family with no data shows a "Data needed" card listing the missing fields, never an empty chart.
   - Failures are shown as plainly as successes (for example a balance that cannot be evaluated, readings that
     disagree with "no verdict", a model worse than a baseline in the next release).
5. **No savings, cost or percent-improvement figure anywhere.**
6. **Untrusted text.** All text from uploads or APIs is rendered with `textContent` or the `esc()` helper, never
   `innerHTML` with raw values. A test uploads a material name containing `<script>` and an HTML tag and checks
   that it shows as text.

## 4. Design language

- Restrained industrial look: dark slate sidebar, light content area, one accent colour (steel blue).
- Severity palette (info, review, action), each with a text label; text and background pairs chosen for
  WCAG AA contrast (4.5:1 or more for body text).
- System font stack; no external fonts, no CDN. Tabular numerals (`font-variant-numeric: tabular-nums`) for figures.
- 8 px spacing grid; cards with subtle 1 px borders.
- Accessibility: keyboard navigable, visible focus ring, semantic landmarks (`header`, `nav`, `main`, `aside`),
  `<th scope>` header cells in every table, usable from tablet width (768 px) upwards.

## 5. Components

Badge (basis + UNCONFIRMED), SeverityPill, Card, DataTable (sortable by click or Enter/Space on the header,
`aria-sort`), Drawer (right-hand, Escape closes, focus returns), Banner, EmptyState ("Data needed" with the missing
fields), Skeleton (loading), ErrorState (plain messages with the next action):

| Status | Message | Next action |
|---|---|---|
| 404 | That upload or item was not found. | Choose another upload in the top bar. |
| 409 | The column mapping has not been applied to this upload yet. | Open Upload and quality and apply the mapping. |
| 400 | The request was missing something or a value was not valid (the server's reason is shown). | Correct the value and try again. |
| 422 | The server could not read the request. | Check the file or the form fields. |
| 429 | Too many requests or the daily limit was reached. | Wait and try again later. |
| other | Something went wrong (status shown). | Reload the page. |

Provenance drawer: opened from any figure; fed by `lineage` and the insight `why` endpoint. Shows source document,
PDF page, printed page and printed text (parsed from the fact's note when present), basis, check status and the
weakest basis on the path.

## 6. Libraries

Only vendored files under `app/static/vendor/`, recorded in `docs/VENDOR.md` with version, licence and SHA-256.
No CDN at runtime; the dashboard works offline. Allowed: d3 and d3-sankey. Everything else is plain JavaScript
modules with no build step. Decision (7A-2): nothing is vendored; the Sankey layout is a small plain-JS module
(`js/sankey.js`), so no third-party download was needed.

"Data needed" rule: a family is drawn as "data needed" (hatched box, Data needed card) only when it has no data in
any period. The coverage API's `data_needed` flag is true for every family that is not complete; families that are
partial show their coverage and a "Missing fields" list instead.

## 7. Pages added in 7B (rules for each)

- **Friendly names (all pages):** ids such as `bf_slag:bf_slag`, `Unit:BF`, `Use:Sold` and fact ids are shown as the
  catalogue name or a plain label built from API fields; the raw id stays in the tooltip and in the Provenance drawer.
  Fact buttons read "Trace source 1", "Trace source 2", …
- **Actions:** a summary strip (counts by severity, families with data vs data needed, balance rows needing review,
  facts awaiting team confirmation), then insights grouped by rule and family with a count and an expandable list.
- **Scenario lab:** levers with their documented range, disabled with the API's reason; user coefficients require a
  name and are labelled "user-entered, ASSUMED"; results as baseline vs scenario, "median (5th to 95th percentile)";
  the conservation check; couplings exactly as the engine's text; a plain SVG line chart over the forecast periods;
  required and missing 3D model parts; a disabled-looking "Open in 3D twin view" link. Every output labelled ASSUMED,
  and UNVALIDATED when the API's validation status is not "validated".
- **Forecast and alerts:** series list (length, method, "too short to trust"); history plus forecast with the 90 %
  band, floored at 0 with the note "forecast was negative; shown as 0"; an energy panel labelled "different plant from
  the slag data" (UCI DAEWOO, Korea) with the walk-forward table, baselines and SHAP bars with the sentence that SHAP
  shows what the model uses, not what causes energy use. Alerts only from insight rule R8 (persistence); raw anomaly
  flags are never shown; the fold flag-rate range is shown as a caveat (values from the API).
- **Pathways:** "Pathways concern this kind of material, not this plant's. No company is shown as a buyer." Optional
  properties with "unknown stays unknown"; results by evidence class then alphabetical; four criteria as
  met / not met / unknown with reasons; evidence drawer (quote, document, URL, PDF and printed page, retrieval date,
  "team visual check pending"); UNVERIFIED_LEAD names only, in a collapsed "Names we could not confirm".
- **Assistant:** page plus a dock on every page; example questions from the committed evaluation set; citations open
  the Provenance drawer; "How I got this" lists role, tool and result id; proposals as cards with a confirm dialog that
  requires a name; mode badge and remaining budget; the withheld-answer notice when the API says so. Assistant text
  is always rendered as text.
- **What this system can and cannot tell you (Validation):** the calibration/validation split rule, MAPE against
  baselines (a model worse than its baseline is shown as such), coverage, the injected-error detection table
  including undetectable cases, the walk-forward energy results, and the limitations list from the notes.
- **Widths:** checked at 1024×768 and 1366×900; no horizontal page scroll at 1024.

## 8. Out of scope

Nothing further is planned in this document; all pages listed above are built in 7A and 7B.
