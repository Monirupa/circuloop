// Potential buyers: companies and industries that public documents show using or processing each by-product, beside the
// tonnes of the selected upload. Company names arrive in API data only. Ordered by evidence, then A to Z; no ranking.
import { getJSON, enc } from "../api.js";
import { h, clear, Card, EmptyState, ErrorState, Skeleton, BadgeFor, openDrawer, kv } from "../components.js";
import { fmtQty } from "../format.js";

const ROLES = [
  ["uses", "Companies that use it", "Outside companies documented as using this kind of material in a product or a road."],
  ["processes", "Companies that process it", "Service companies that recover metal from it or grind it. They do not necessarily use it themselves."],
  ["own_reuse", "What steel plants do with it themselves", "Not buyers. These show what the plant could do in house before looking outside."],
];
const EVIDENCE = {
  CONFIRMED_PATHWAY: ["Documented", "crit-met", "A public document says this company uses this kind of material"],
  PROCESSING_PARTNER: ["Processor", "crit-met", "A public document says this company processes this kind of material"],
  POTENTIAL_RECIPIENT: ["Possible", "crit-unknown", "Relevant by its business; no document read says it takes this material"],
};
let group = "", industry = "", role = "";

export async function renderBuyers(main, st) {
  main.append(h("h1", {}, "Potential buyers and industries"));
  const box = h("div", {}, Skeleton(5)); main.append(box);
  let R;
  try { R = await getJSON(`/api/matching/buyers?upload_id=${enc(st.uploadId)}&period=${enc(st.period || "")}`); }
  catch (e) { clear(box).append(ErrorState(e)); return; }
  if (!R.groups.some(g => g.id === group)) group = (R.groups.find(g => g.names_in_upload.length) || R.groups[0]).id;
  const out = h("div", { "aria-live": "polite" });
  const tabs = h("div", { class: "strip", role: "group", "aria-label": "By-product" });
  const pick = id => { group = id; industry = ""; role = ""; draw(); };
  function draw() {
    clear(tabs).append(...R.groups.map(g => groupTile(g, pick)));
    clear(out).append(...groupView(R.groups.find(g => g.id === group), draw));
  }
  clear(box).append(h("p", { class: "banner banner-info buyers-note" }, R.disclaimer), tabs, out,
    h("details", { class: "card" }, h("summary", {}, `Names we could not confirm (${R.leads.length})`),
      h("p", { class: "muted" }, "These names were suggested, but the documents read do not show them using or processing these materials. Names only."),
      h("ul", {}, R.leads.map(n => h("li", {}, n)))),
    h("p", { class: "muted" }, R.order, " For the four matching criteria of one stream, see ", h("a", { href: "#/pathways" }, "Pathways"), "."));
  draw();
}

// distinct names: one company can both use and process a material
function outside(g) { return [...new Set(g.companies.filter(c => c.role !== "own_reuse").map(c => c.company))]; }

function groupTile(g, pick) {
  const n = outside(g).length;
  const q = g.generated;
  const sel = g.id === group;
  return h("button", { type: "button", class: `tile tile-btn${sel ? " selected" : ""}`, "aria-pressed": String(sel), onclick: () => {
    pick(g.id);
    const b = document.querySelector(".tile-btn.selected"); if (b) b.focus();   // the tiles are redrawn
  } },
    h("span", { class: "tile-v" }, g.title),
    h("span", { class: "tile-l" }, n ? `${n} outside compan${n === 1 ? "y" : "ies"} found` : "no outside company named"),
    h("span", { class: "tile-s muted" }, q.length === 1 ? `${fmtQty(q[0].quantity, q[0].unit)} generated, ${q[0].period}`
      : q.length ? `${q.length} reported quantities, ${q[0].period}` : g.names_in_upload.length ? "no generated quantity for this period" : "not in this upload"));
}

function groupView(g, redraw) {
  const list = g.companies.filter(c => (!industry || c.industry === industry) && (!role || c.role === role));
  const opts = (vals, cur, all) => [h("option", { value: "" }, all), ...vals.map(([v, t]) => h("option", { value: v, selected: v === cur }, t))];
  const ind = h("select", { id: "by-industry" }, opts([...new Set(g.companies.map(c => c.industry))].sort().map(x => [x, x]), industry, "All industries"));
  const rol = h("select", { id: "by-role" }, opts(ROLES.filter(([r]) => g.companies.some(c => c.role === r)).map(([r, t]) => [r, t]), role, "All"));
  ind.addEventListener("change", () => { industry = ind.value; redraw(); document.getElementById("by-industry").focus(); });
  rol.addEventListener("change", () => { role = rol.value; redraw(); document.getElementById("by-role").focus(); });
  const parts = [Card(`${g.title} in this upload`, quantities(g)),
    h("div", { class: "filters" }, h("label", { for: "by-industry" }, "Industry", ind), h("label", { for: "by-role" }, "Show", rol))];
  for (const [r, title, text] of ROLES) {
    const cs = list.filter(c => c.role === r);
    if (cs.length) parts.push(Card(`${title} (${cs.length})`, h("p", { class: "muted" }, text), companyTable(cs, `${title}: ${g.title}`)));
    else if (r === "uses" && !industry && !role) parts.push(Card(title, EmptyState("No outside company named", [g.gap])));
  }
  if (!list.length) parts.push(EmptyState("Nothing matches these filters", ["Choose another industry or show all."]));
  parts.push(Card("Documented requirements", g.requirements.length ? requirementTable(g)
    : EmptyState("None found", ["No document read gives a quality requirement for this group."])));
  if (outside(g).length) parts.push(h("p", { class: "muted" }, g.gap));
  return parts;
}

function quantities(g) {
  if (!g.generated.length)
    return h("p", {}, g.names_in_upload.length ? `Present as ${g.names_in_upload.join(", ")}, with no generated quantity for this period.` : "This upload has no material of this group. The companies below are still shown.");
  return h("div", {}, h("div", { class: "table-wrap" }, h("table", { class: "dt" }, h("caption", {}, `Generated quantities, ${g.generated[0].period}`),
    h("thead", {}, h("tr", {}, ["Name in the upload", "Quantity", "Basis", "Source"].map((t, i) => h("th", { scope: "col", class: i === 1 ? "num" : "" }, t)))),
    h("tbody", {}, g.generated.map(q => h("tr", {}, h("th", { scope: "row" }, q.name), h("td", { class: "num" }, fmtQty(q.quantity, q.unit)),
      h("td", {}, BadgeFor(q)), h("td", {}, q.source_doc || "not given", q.page ? `, page ${q.page}` : "")))))),
    h("p", { class: "muted" }, "Listed as reported and not added up, because names can overlap. This is what the plant generates, not what is free to sell."));
}

function companyTable(cs, caption) {
  return h("div", { class: "table-wrap" }, h("table", { class: "dt buyers" }, h("caption", {}, caption),
    h("thead", {}, h("tr", {}, ["Company", "Industry", "Material in the document", "What it is used for", "Evidence", "Period", "Details"].map(t => h("th", { scope: "col" }, t)))),
    h("tbody", {}, cs.map(c => {
      const [label, cls, tip] = EVIDENCE[c.evidence_class] || [c.evidence_class, "crit-unknown", ""];
      return h("tr", {}, h("th", { scope: "row" }, c.company), h("td", {}, c.industry), h("td", {}, c.materials.join("; ")), h("td", {}, c.uses.join("; ")),
        h("td", {}, h("span", { class: `crit ${cls}`, title: tip }, label)), h("td", {}, c.evidence_periods.join("; ")),
        h("td", {}, h("button", { type: "button", class: "btn small", "aria-label": `Why ${c.company}`, onclick: () => why(c) }, "Why")));
    }))));
}

function requirementTable(g) {
  return h("div", {}, h("div", { class: "table-wrap" }, h("table", { class: "dt" }, h("caption", {}, `What the documents say ${g.title} must meet`),
    h("thead", {}, h("tr", {}, ["Applies to", "Requirement or reported value", "Note", "Source"].map(t => h("th", { scope: "col" }, t)))),
    h("tbody", {}, g.requirements.map(r => h("tr", {}, h("th", { scope: "row" }, r.applies_to), h("td", {}, r.requirement), h("td", {}, r.note || "None"),
      h("td", {}, link(r.url, r.document), r.printed_page ? `, page ${r.printed_page}` : "")))))));
}

function link(url, text) { return h("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, text); }

function why(c) {
  openDrawer(`Why ${c.company}`, h("div", {}, h("p", {}, c.why), c.records.map(r => h("section", { class: "pathway" },
    h("blockquote", { class: "quote" }, `“${r.quote}”`),
    r.context_quote ? h("p", {}, "Also on this page: ", h("q", {}, r.context_quote)) : null,
    kv([["Document", link(r.url, r.document)], ["PDF page", r.pdf_page || "not a PDF"], ["Printed page", r.printed_page || "not given"],
      ["Period of the evidence", r.evidence_period], ["Retrieved on", r.retrieved_on], ["Visual check", r.visual_check === "pending (team)" ? "team visual check pending" : r.visual_check],
      ["SHA-256 of the file read", h("code", {}, r.sha256)], ["Note", r.note || "None"]])))));
}
