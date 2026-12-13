// Upload and quality: file upload, editable suggested mapping, unit-override confirmation, quality report,
// unmatched and unclassified names, and a coverage matrix (families x periods) with text labels.
import { getJSON, postJSON, postFile, enc } from "../api.js";
import { h, clear, Badge, Card, DataTable, EmptyState, ErrorState, Skeleton, askName, kv } from "../components.js";
import { fmtNum } from "../format.js";

export async function renderUpload(main, st) {
  main.append(h("h1", {}, "Upload and quality"),
    h("p", { class: "lead" }, "Add a CSV or XLSX file, check how its columns map to the fields, then read the quality report."));
  const work = h("div");
  main.append(Card("Add a file", dropZone(work, st)), work);
  if (st.uploadId) await showUpload(work, st, st.uploadId);
}

function dropZone(work, st) {
  const input = h("input", { type: "file", id: "file-in", accept: ".csv,.xlsx", class: "visually-file" });
  const zone = h("div", { class: "drop", tabindex: "0", role: "button", "aria-describedby": "drop-help" },
    h("p", {}, "Drag a CSV or XLSX file here, or "), h("label", { for: "file-in", class: "btn primary" }, "Choose a file"), input,
    h("p", { id: "drop-help", class: "muted" }, "The file is stored on this server under uploads/ (not in git). Nothing is sent elsewhere."));
  const go = async f => {
    if (!f) return;
    clear(work).append(Skeleton(5));
    try {
      const r = await postFile("/api/upload", f);
      clear(work).append(mappingEditor(work, st, r));
    } catch (e) { clear(work).append(ErrorState(e)); }
  };
  input.addEventListener("change", () => go(input.files[0]));
  zone.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); } });
  zone.addEventListener("dragover", e => { e.preventDefault(); zone.classList.add("over"); });
  zone.addEventListener("dragleave", () => zone.classList.remove("over"));
  zone.addEventListener("drop", e => { e.preventDefault(); zone.classList.remove("over"); go(e.dataTransfer.files[0]); });
  return zone;
}

// Editable mapping table: one row per field; column select or a constant.
function mappingEditor(work, st, up, overrides = {}) {
  const fields = up.suggested_mapping.fields;
  const state = {};
  const rows = Object.entries(fields).map(([f, m]) => {
    state[f] = { column: m.column, constant: m.constant };
    const sel = h("select", { "aria-label": `Column for ${f}` }, h("option", { value: "" }, "(no column)"),
      up.columns.map(c => h("option", { value: c, selected: c === m.column }, c)));
    sel.addEventListener("change", () => { state[f].column = sel.value || null; });
    const con = h("input", { "aria-label": `Constant for ${f}`, value: m.constant ?? "", placeholder: "constant (optional)" });
    con.addEventListener("input", () => { state[f].constant = con.value === "" ? null : con.value; });
    return h("tr", {}, h("th", { scope: "row" }, f), h("td", {}, sel), h("td", {}, con),
      h("td", {}, m.confidence || "—"), h("td", { class: "muted" }, m.reason || ""));
  });
  const table = h("div", { class: "table-wrap" }, h("table", { class: "dt" }, h("caption", {}, "Suggested mapping (editable)"),
    h("thead", {}, h("tr", {}, ["Field", "Column", "Constant", "Confidence", "Why suggested"].map(t => h("th", { scope: "col" }, t)))),
    h("tbody", {}, rows)));
  const out = h("div");
  const apply = h("button", { class: "btn primary", type: "button" }, "Apply mapping");
  apply.addEventListener("click", async () => {
    clear(out).append(Skeleton(4));
    const body = { fields: Object.fromEntries(Object.entries(state).map(([k, v]) => [k, { column: v.column, constant: v.constant }])) };
    if (Object.keys(overrides).length) body.unit_overrides = overrides;
    try {
      await postJSON(`/api/upload/${enc(up.id)}/mapping`, body);
      await st.onUploaded(up.id);   // selects the upload and re-renders this page with the report
    } catch (e) { clear(out).append(ErrorState(e)); }
  });
  const preview = up.preview && up.preview.length ? DataTable(up.columns.map(c => ({ key: c, label: c })), up.preview, { caption: "First rows of the file" }) : null;
  return h("div", {},
    Card(`File: ${up.filename}`, kv([["Upload id", up.id], ["Rows", fmtNum(up.rows, 0)], ["Columns", fmtNum(up.columns.length, 0)]]), preview),
    Card("Column mapping", table, h("p", {}, apply), out));
}

async function showUpload(work, st, id) {
  clear(work).append(Skeleton(6));
  let D;
  try { D = await getJSON(`/api/platform/uploads/${enc(id)}`); } catch (e) { clear(work).append(ErrorState(e)); return; }
  clear(work);
  if (!D.mapped) {
    work.append(h("p", {}, "The mapping has not been applied to this upload yet."),
      mappingEditor(work, st, { ...D.meta, id: D.id, suggested_mapping: D.suggested_mapping, preview: [] }));
    return;
  }
  const R = D.report;
  const units = await getJSON("/api/platform/units").catch(() => null);
  const ambiguous = (R.violations || []).filter(v => /ambiguous/i.test(v.message || ""));
  work.append(Card(`Quality report: ${D.filename}`,
    kv([
      ["Rows in the upload", fmtNum(R.rows_in_upload, 0)],
      ["Facts accepted", fmtNum(R.facts_accepted, 0)],
      ["Rows rejected", fmtNum(R.rows_rejected, 0)],
      ["Rows with provenance assumed (missing)", fmtNum(R.rows_assumed_missing_provenance, 0)],
      ["Facts by basis", h("span", {}, Object.entries(R.basis_counts || {}).map(([b, n]) => h("span", {}, Badge(b), ` ${fmtNum(n, 0)}  `)))],
      ["Balance rows flagged for review", fmtNum(R.balance_flagged, 0)],
      ["Tolerance used", R.thresholds ? `${fmtNum(R.thresholds.tolerance_pct)} %` : null],
    ]),
    h("h4", {}, "Checks by validator"),
    DataTable([{ key: "v", label: "Validator" }, { key: "n", label: "Findings", num: true }],
      Object.entries(R.violations_by_validator || {}).map(([v, n]) => ({ v, n }))),
    h("h4", {}, "Findings and reasons"),
    DataTable([{ key: "validator", label: "Validator" }, { key: "severity", label: "Severity" }, { key: "message", label: "Reason" }],
      R.violations || [], { empty: "No findings." }),
    (R.notes || []).length ? h("ul", { class: "muted" }, R.notes.map(n => h("li", {}, n))) : null,
    ambiguous.length && units ? unitOverride(work, st, D, units) : null,
    (R.unit_overrides || []).length ? [h("h4", {}, "Unit overrides recorded"),
      DataTable([{ key: "printed", label: "Printed unit" }, { key: "to", label: "Read as" }, { key: "confirmed_by", label: "Confirmed by" },
        { key: "assumption", label: "Assumption" }], R.unit_overrides)] : null));
  try {
    const [net, cov] = await Promise.all([getJSON(`/api/network/${enc(id)}`), getJSON(`/api/network/${enc(id)}/coverage`)]);
    work.append(Card("Names the catalogue did not recognise",
      h("p", { class: "muted" }, net.note),
      DataTable([{ key: "kind", label: "Kind" }, { key: "name", label: "Name as written in the upload" }],
        [...(net.unmatched.materials || []).map(n => ({ kind: "material", name: typeof n === "string" ? n : JSON.stringify(n) })),
         ...(net.unmatched.process_ids || []).map(n => ({ kind: "process id", name: typeof n === "string" ? n : JSON.stringify(n) })),
         ...(net.unclassified || []).map(n => ({ kind: "unclassified", name: typeof n === "string" ? n : (n.material || n.name || JSON.stringify(n)) }))],
        { empty: "Every name matched a catalogue entry." })));
    work.append(Card("Coverage: families by period", coverageMatrix(cov.families)));
  } catch (e) { work.append(ErrorState(e)); }
}

export function cellStatus(f, p) {
  if (f.data_needed && !(f.periods_covered || []).length) return "data needed";
  if ((f.periods_with_all_fields || []).includes(p)) return "complete";
  if ((f.periods_covered || []).includes(p)) return "partial";
  return "none";
}

export function coverageMatrix(families) {
  const ps = [...new Set(families.flatMap(f => f.periods_covered || []))].sort((a, b) => a.localeCompare(b, "en", { numeric: true }));
  if (!ps.length) return EmptyState("Data needed", ["No family has data in any period."]);
  return h("div", {},
    h("div", { class: "legend" }, "Cell text: ", ["complete", "partial", "none", "data needed"].map(s =>
      h("span", { class: `cell c-${s.replace(" ", "-")}`, style: "padding:0 6px" }, s)),
      h("span", { class: "muted" }, "complete = every needed field present; partial = some present; none = nothing in that period; data needed = no data at all.")),
    h("div", { class: "table-wrap" }, h("table", { class: "dt cov" }, h("caption", {}, "Coverage matrix"),
      h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Family"), ps.map(p => h("th", { scope: "col" }, p)))),
      h("tbody", {}, families.map(f => h("tr", {},
        h("th", { scope: "row" }, h("a", { href: `#/family/${enc(f.family)}` }, f.name || f.family)),
        ps.map(p => { const s = cellStatus(f, p); return h("td", { class: `cell c-${s.replace(" ", "-")}` }, s); })))))));
}

function unitOverride(work, st, D, units) {
  const btn = h("button", { class: "btn primary", type: "button" }, "Confirm how to read an ambiguous unit");
  btn.addEventListener("click", async () => {
    const keys = Object.keys(units.ambiguous);
    const r = await askName("Confirm an ambiguous unit",
      ["Some rows were rejected because their unit is ambiguous.", units.short_ton_statement,
       "Confirm only if you know which unit the file means. The choice is stored with your name and marked UNVERIFIED in the report."],
      [{ key: "printed", label: "Unit as printed in the file", options: keys },
       { key: "to", label: "Read it as", options: units.canonical_units },
       { key: "assumption", label: "Why (for example: the supplier confirmed metric tonnes)", value: "" }]);
    if (!r) return;
    const body = { fields: Object.fromEntries(Object.entries(D.mapping.fields || D.mapping).map(([k, v]) => [k, { column: v.column, constant: v.constant }])),
                   unit_overrides: { [r.printed]: { to: r.to, assumption: r.assumption, confirmed_by: r.name } } };
    try { await postJSON(`/api/upload/${enc(D.id)}/mapping`, body); await st.onUploaded(D.id); }
    catch (e) { work.prepend(ErrorState(e)); }
  });
  return h("div", { class: "card" }, h("h4", {}, "Ambiguous units"), h("p", {}, units.short_ton_statement), btn);
}
