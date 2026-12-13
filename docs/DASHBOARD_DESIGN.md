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
| next release (disabled) | Scenario lab, Forecast and alerts, Pathways, Assistant, Validation | — | shown in the navigation as disabled "next release" items; not built in this release |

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

## 7. Out of scope in this release

Scenario lab, Forecast and alerts, Pathways, Assistant and Validation pages (next prompt). They appear in the
navigation as disabled items labelled "next release".
