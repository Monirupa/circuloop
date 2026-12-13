// Flows: Sankey of one period and one unit from GET /api/network/{id}/sankey, with a table view of the same data.
// Link colour by basis plus a dash pattern and text for ASSUMED, so basis is never shown by colour alone.
import { getJSON, enc } from "../api.js";
import { h, clear, Badge, Card, DataTable, EmptyState, ErrorState, Skeleton } from "../components.js";
import { fmtQty } from "../format.js";
import { layoutSankey } from "../sankey.js";
import { openLineage } from "../provenance.js";
import { loadNames, nodeName, BOUNDARY_NOTE } from "../names.js";

const NS = "http://www.w3.org/2000/svg";
const COLOR = { OBSERVED: "#1d5c2e", DERIVED: "#2e3a7a", ASSUMED: "#a2531a" };
let view = "diagram", unitChoice = null;

function s(tag, attrs = {}, ...kids) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== null && v !== undefined) el.setAttribute(k, String(v));
  kids.flat().forEach(k => el.append(k instanceof Node ? k : document.createTextNode(String(k))));
  return el;
}

export async function renderFlows(main, st) {
  main.append(h("h1", {}, "Material flows"));
  const box = h("div", {}, Skeleton(6)); main.append(box);
  let all, cov;
  try {
    await loadNames();
    [all, cov] = await Promise.all([getJSON(`/api/network/${enc(st.uploadId)}/sankey`), getJSON(`/api/network/${enc(st.uploadId)}/coverage`)]);
  } catch (e) { clear(box).append(ErrorState(e)); return; }
  const periods = [...new Set(all.links.map(l => l.period).filter(Boolean))].sort((a, b) => a.localeCompare(b, "en", { numeric: true }));
  const period = st.period && periods.includes(st.period) ? st.period : periods[periods.length - 1];
  const inPeriod = all.links.filter(l => l.period === period && l.unit);
  const units = [...new Set(inPeriod.map(l => l.unit))].sort();
  const nOf = u => inPeriod.filter(l => l.unit === u).length;
  // default: the unit with the most flows in this period (no unit is hard-coded)
  const unit = units.includes(unitChoice) ? unitChoice : units.slice().sort((a, b) => nOf(b) - nOf(a))[0];
  clear(box);
  if (!period || !unit) { box.append(EmptyState("Data needed", ["This upload has no flows with a quantity."])); return; }
  let data;
  try { data = await getJSON(`/api/network/${enc(st.uploadId)}/sankey?period=${enc(period)}&unit=${enc(unit)}`); }
  catch (e) { box.append(ErrorState(e)); return; }
  data.nodes.forEach(n => { n.raw = n.label; n.label = nodeName(n.id, n.label); });

  const unitSel = h("select", { id: "unit-sel" }, units.map(u => h("option", { value: u, selected: u === unit }, u)));
  unitSel.addEventListener("change", () => { unitChoice = unitSel.value; clear(main); renderFlows(main, st); });
  const tabs = h("div", { class: "tabs", role: "group", "aria-label": "View" },
    ["diagram", "table"].map(v => h("button", { type: "button", class: "btn", "aria-pressed": String(view === v),
      onclick: () => { view = v; clear(main); renderFlows(main, st); } }, v === "diagram" ? "Diagram" : "Table")));
  box.append(h("p", { class: "lead" }, `Period ${period}${st.period ? "" : " (the latest; choose another in the top bar)"}. `,
      `Unit ${unit}. One unit per diagram, because flows in different units cannot share one Sankey.`),
    h("div", { class: "filters" }, h("label", { for: "unit-sel" }, "Unit", unitSel), tabs));
  // no data in any period (the coverage flag data_needed also covers partial families, which do have flows)
  const missing = cov.families.filter(f => !(f.periods_covered || []).length);
  if (view === "table") box.append(table(st, data, missing));
  else box.append(diagram(st, data, missing), legend());
}

function legend() {
  return h("div", { class: "legend" }, "Links: ",
    h("span", {}, Badge("OBSERVED"), " solid"), h("span", {}, Badge("DERIVED"), " solid"),
    h("span", {}, Badge("ASSUMED"), " dashed centre line; the link tooltip and the table also say ASSUMED"),
    h("span", {}, "Hatched box = family with no data (data needed)."),
    h("span", {}, BOUNDARY_NOTE),
    h("span", { class: "muted" }, "Select a link (click, or Tab then Enter) to open its provenance."));
}

function diagram(st, data, missing) {
  if (!data.links.length) return EmptyState("Data needed", ["No flows for this period and unit."]);
  const W = 1100, H = Math.max(360, data.nodes.length * 26);
  const lay = layoutSankey(data.nodes, data.links, { width: W - 460, height: H, extraCol: missing.length > 0 });
  const svg = s("svg", { width: "100%", style: `max-width:${W}px`, viewBox: `-10 -10 ${W} ${lay.height + 20}`, role: "img",
    "aria-label": `Sankey diagram of ${data.links.length} flows. A table view of the same data is available.` });
  svg.append(s("defs", {}, s("pattern", { id: "hatch", width: 8, height: 8, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" },
    s("rect", { width: 8, height: 8, fill: "#ffffff" }), s("line", { x1: 0, y1: 0, x2: 0, y2: 8, stroke: "#4f5d6b", "stroke-width": 3 }))));
  const gl = s("g");
  lay.links.forEach(l => {
    const label = `${l.s.label} to ${l.t.label}: ${fmtQty(l.value, l.unit)}, ${l.material || ""}, basis ${l.basis || "not given"}${l.basis === "ASSUMED" ? " (ASSUMED)" : ""}, fact ${l.flow}`;
    const p = s("path", { d: l.d, class: "link", stroke: COLOR[l.basis] || "#4f5d6b", "stroke-width": l.w,
      tabindex: 0, role: "button", "aria-label": label }, s("title", {}, label));
    const open = () => openLineage(st.uploadId, l.flow);
    p.addEventListener("click", open);
    p.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
    gl.append(p);
    // ASSUMED: a dashed centre line on the band (pattern, not colour only) plus the text label below
    if (l.basis === "ASSUMED") gl.append(s("path", { d: l.d, fill: "none", stroke: "#ffffff", "stroke-width": Math.min(2, l.w / 3),
      "stroke-dasharray": "6 5", "pointer-events": "none", "aria-hidden": "true" }));
    // ASSUMED is marked by the dashed centre line, the link tooltip and the legend (no in-band text: it collided with labels)
  });
  const gn = s("g");
  // labels: one column at a time, pushed apart to at least 15 px, with a leader line when moved; long labels capped
  const MAXC = 28;
  const byCol = {};
  lay.nodes.forEach(n => {
    gn.append(s("rect", { x: n.x0, y: n.y0, width: n.x1 - n.x0, height: n.h, fill: n.kind === "process" ? "#1f5f99" : "#4f5d6b" },
      s("title", {}, `${n.label} (${n.kind}; id ${n.id}): ${fmtQty(n.value, data.links[0] && data.links[0].unit)}`)));
    (byCol[n.x0] = byCol[n.x0] || []).push(n);
  });
  Object.values(byCol).forEach(col => {
    col.sort((a, b) => (a.y0 + a.h / 2) - (b.y0 + b.h / 2));
    let last = -Infinity;
    col.forEach(n => {
      const want = n.y0 + n.h / 2 + 4;
      const y = Math.max(want, last + 15);
      last = y;
      const txt = n.label.length > MAXC ? n.label.slice(0, MAXC - 1) + "\u2026" : n.label;
      if (y - want > 3) gn.append(s("path", { d: `M${n.x1},${n.y0 + n.h / 2}L${n.x1 + 4},${y - 4}`, stroke: "#4f5d6b", fill: "none", "stroke-width": 1 }));
      gn.append(s("text", { x: n.x1 + 6, y }, txt, s("title", {}, `${n.label} (id ${n.id})`)));
    });
  });
  // families with no data: hatched boxes in an extra column, labelled "data needed"
  const xm = (lay.cols - 1) * lay.dx;
  missing.forEach((f, i) => {
    const y = i * 34;
    gn.append(s("rect", { x: xm, y, width: 14, height: 24, fill: "url(#hatch)", stroke: "#4f5d6b" }));
    gn.append(s("text", { x: xm + 20, y: y + 16 }, `${f.name || f.family}: data needed`));
  });
  svg.append(gl, gn);
  return h("div", { class: "sankey-wrap" }, svg);
}

function table(st, data, missing) {
  const rows = data.links.map(l => ({ ...l, from: data.nodes[l.source].label, to: data.nodes[l.target].label }));
  return h("div", {},
    DataTable([
      { key: "from", label: "From" }, { key: "to", label: "To" }, { key: "material", label: "Material" },
      { key: "value", label: "Quantity", num: true, render: r => fmtQty(r.value, r.unit) },
      { key: "basis", label: "Basis", render: r => Badge(r.basis) },
      { key: "flow", label: "Provenance", render: r => h("button", { class: "btn small", title: `fact ${r.flow}`, onclick: () => openLineage(st.uploadId, r.flow) }, "Trace source") },
    ], rows, { caption: "Flows (same data as the diagram)" }),
    missing.length ? Card("Families with no data", h("ul", {}, missing.map(f => h("li", {}, `${f.name || f.family}: data needed`)))) : null);
}
