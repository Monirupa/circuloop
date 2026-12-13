// Provenance: drawer content and the full-width Provenance page. Fed by the lineage and "why" endpoints.
import { getJSON, enc } from "./api.js";
import { h, clear, Badge, BadgeFor, Card, DataTable, ErrorState, Skeleton, openDrawer, kv, SeverityPill } from "./components.js";
import { fmtQty, parseNote, isUnconfirmed } from "./format.js";

export function lineageView(L) {
  const facts = L.path.concat(L.dependents || []);
  return h("div", { class: "prov" },
    kv([
      ["Flow (fact id)", L.flow],
      ["Weakest basis on the path", Badge(L.weakest_basis_path, false)],
      ["Weakest basis of the source facts", Badge(L.weakest_basis_source_facts, false)],
      ["Rule", L.rule],
    ]),
    h("h4", {}, "Path back to the source facts"),
    DataTable([
      { key: "fact_id", label: "Fact" },
      { key: "relation", label: "Relation" },
      { key: "quantity", label: "Quantity", num: true, render: r => fmtQty(r.quantity, r.unit) },
      { key: "period", label: "Period" },
      { key: "source_doc", label: "Source document" },
      { key: "page", label: "PDF page" },
      { key: "basis", label: "Basis", render: r => BadgeFor(r) },
      { key: "reached_via", label: "Reached via" },
    ], L.path, { caption: "Lineage path" }),
    (L.dependents || []).length ? [h("h4", {}, "Figures that depend on this flow"),
      DataTable([
        { key: "fact_id", label: "Fact" }, { key: "relation", label: "Relation" },
        { key: "quantity", label: "Quantity", num: true, render: r => fmtQty(r.quantity, r.unit) },
        { key: "basis", label: "Basis", render: r => Badge(r.basis, isUnconfirmed(r)) },
        { key: "reached_via", label: "Reached via" }], L.dependents, { caption: "Dependents" })] : null);
}

// Printed page and printed text come from the fact note (GET /api/platform/uploads/{id}/facts); lineage rows carry no note.
const _notes = {}, _conf = {};
export async function notesFor(uploadId) {
  if (!_notes[uploadId]) {
    const F = await getJSON(`/api/platform/uploads/${enc(uploadId)}/facts`);
    _notes[uploadId] = Object.fromEntries(F.facts.map(f => [f.fact_id, f.note || ""]));
    _conf[uploadId] = Object.fromEntries(F.facts.filter(f => f.confirmation).map(f => [f.fact_id, f.confirmation]));
  }
  return _notes[uploadId];
}
export function confirmationOf(uploadId, factId) { return (_conf[uploadId] || {})[factId] || null; }

export async function openLineage(uploadId, flow) {
  const body = h("div", {}, Skeleton(4));
  openDrawer(`Provenance: ${flow}`, body);
  try {
    const [L, notes] = await Promise.all([getJSON(`/api/network/${enc(uploadId)}/lineage?flow=${enc(flow)}`), notesFor(uploadId)]);
    for (const r of L.path.concat(L.dependents || [])) {
      if (notes[r.fact_id] !== undefined) r.note = notes[r.fact_id];
      const c = confirmationOf(uploadId, r.fact_id);
      if (c) r.confirmation = c;
    }
    clear(body).append(sourceCard(L.path[0], L.path[0] && L.path[0].note), lineageView(L));
  } catch (e) { clear(body).append(ErrorState(e)); }
}

function sourceCard(f, note) {
  if (!f) return null;
  const n = parseNote(note);
  return Card("Source of this figure", kv([
    ["Quantity", fmtQty(f.quantity, f.unit)],
    ["Source document", f.source_doc],
    ["PDF page", f.page ?? "not given"],
    ["Printed page", n.printedPage ?? "not given in the record"],
    ["Printed text", n.printedText ?? "not given in the record"],
    ["Basis", BadgeFor({ basis: f.basis, note, confirmation: f.confirmation })],
    ["Check status", n.teamConfirmed ? "team confirmed" : (n.visualCheck ? `visual check ${n.visualCheck}; not team-confirmed` : "not team-confirmed")],
    ["Team confirmation", f.confirmation ? `${f.confirmation.status} by ${f.confirmation.by || "name not given"}${f.confirmation.date ? ` on ${f.confirmation.date}` : ""} (item ${f.confirmation.item_id})`
      : "no team result yet (see docs/verification/)"],
  ]));
}

export async function openWhy(uploadId, insightId) {
  const body = h("div", {}, Skeleton(5));
  openDrawer(`Why? ${insightId}`, body);
  try {
    const W = await getJSON(`/api/insights/${enc(uploadId)}/${enc(insightId)}/why`);
    const i = W.insight;
    clear(body).append(
      h("p", {}, SeverityPill(i.severity), " ", i.title),
      h("p", {}, i.statement),
      kv([
        ["Rule", `${W.rule.rule_id} (${W.rule.trigger})`],
        ["Basis for the rule", W.rule.basis_for_rule],
        ["Weakest basis", Badge(i.weakest_basis, (i.evidence || []).some(isUnconfirmed))],
        ["Status", W.status ? `${W.status.status}${W.status.by ? ` (by ${W.status.by}, ${W.status.at})` : ""}` : "open"],
      ]),
      h("h4", {}, "Numbers in the statement and where they come from"),
      DataTable([{ key: "text", label: "As written" }, { key: "path", label: "Computed at", render: r => (r.path || []).join(" / ") }],
        (W.inputs && W.inputs.source_values) || [], { empty: "This statement contains no numbers." }),
      h("h4", {}, "Evidence"),
      DataTable([
        { key: "type", label: "Type" }, { key: "fact_id", label: "Fact" },
        { key: "source_doc", label: "Source", render: r => r.source_doc || r.source || "—" },
        { key: "page", label: "PDF page" },
        { key: "basis", label: "Basis", render: r => BadgeFor(r) },
        { key: "open", label: "Lineage", render: r => r.fact_id && r.type === "fact"
            ? h("button", { class: "btn small", onclick: () => openLineage(uploadId, r.fact_id) }, "Open") : "—" },
      ], W.evidence || []),
      listBlock("Assumptions", i.assumptions), listBlock("Not claimed", i.not_claimed),
      listBlock("What would change this", i.what_would_change_this));
  } catch (e) { clear(body).append(ErrorState(e)); }
}

function listBlock(title, items) {
  if (!items || !items.length) return null;
  return [h("h4", {}, title), h("ul", {}, items.map(t => h("li", {}, t)))];
}

// Full-width Provenance page: every fact of the upload, each opening the drawer.
export async function renderProvenance(main, st) {
  main.append(h("h1", {}, "Provenance"),
    h("p", { class: "lead" }, "Every fact in this upload with its source and basis. Open a fact to trace it back."));
  const box = h("div", {}, Skeleton(6)); main.append(box);
  try {
    const [net, notes] = await Promise.all([getJSON(`/api/network/${enc(st.uploadId)}`), notesFor(st.uploadId)]);
    const rows = net.edges.filter(e => e.fact_id && (!st.period || e.period === st.period));
    clear(box).append(DataTable([
      { key: "fact_id", label: "Fact", sort: r => Number(String(r.fact_id).replace(/\D/g, "")) || r.fact_id },
      { key: "material", label: "Material" }, { key: "period", label: "Period" },
      { key: "quantity", label: "Quantity", num: true, render: r => fmtQty(r.quantity, r.unit) },
      { key: "source_doc", label: "Source document" }, { key: "page", label: "PDF page" },
      { key: "printed_page", label: "Printed page", render: r => parseNote(notes[r.fact_id]).printedPage ?? "—" },
      { key: "basis", label: "Basis", render: r => BadgeFor({ basis: r.basis, note: notes[r.fact_id], confirmation: confirmationOf(st.uploadId, r.fact_id) }) },
      { key: "open", label: "Trace", render: r => h("button", { class: "btn small", onclick: () => openLineage(st.uploadId, r.fact_id) }, "Open") },
    ], rows, { caption: "Facts and derived flows", empty: "No facts for this period." }));
  } catch (e) { clear(box).append(ErrorState(e)); }
}
