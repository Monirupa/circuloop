# Vendored front-end libraries

Rule (docs/DASHBOARD_DESIGN.md §6): only files under `app/static/vendor/`, each recorded here with version, licence
and SHA-256. No CDN at runtime.

| Library | Version | Licence | File | SHA-256 |
|---|---|---|---|---|
| (none) | — | — | — | — |

**Status (Phase 7A, 2026-12-13):** nothing is vendored. d3 and d3-sankey were allowed but not needed. The Flows page
uses a small Sankey layout written for this project (`app/static/platform/js/sankey.js`, plain JavaScript, no build
step), so no third-party file was downloaded. `tests/test_platform_ui.py` checks that no HTML, JS or CSS file under
`app/static/platform/` contains an external URL. If d3 is added later, record it in the table above before use.
