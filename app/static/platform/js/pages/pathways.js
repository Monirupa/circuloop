// Pathways: documented external pathways for a stream, grouped by evidence class then alphabetically; four criteria as
// met / not met / unknown with reasons; an evidence drawer; UNVERIFIED_LEAD names only, collapsed. No scores, no buyers.
import { getJSON, enc } from "../api.js";
import { h, clear, Card, EmptyState, ErrorState, Skeleton, openDrawer, kv } from "../components.js";
import { loadNames, famName } from "../names.js";

const TIER_TEXT = {
  CONFIRMED_PATHWAY: "Confirmed pathway: a public document says this company uses this kind of material",
  PROCESSING_PARTNER: "Processing partner: a public document says this company processes this kind of material",
  POTENTIAL_RECIPIENT: "Potential recipient: relevant by its business, but no document read says it takes this material",
};
const props = { iron: "", free_lime: "", quantity: "", lat: "", lon: "" };
let streamChoice = "";

export async function renderPathways(main, st) {
  main.append(h("h1", {}, "Pathways"),
    h("p", { class: "banner banner-info" }, "Pathways concern this kind of material, not this plant's. No company is shown as a buyer."));
  const box = h("div", {}, Skeleton(4)); main.append(box);
  let cov, net, src;
  try {
    await loadNames();
    [cov, net, src] = await Promise.all([getJSON(`/api/network/${enc(st.uploadId)}/coverage`), getJSON(`/api/network/${enc(st.uploadId)}`),
      getJSON("/api/matching/sources")]);
  } catch (e) { clear(box).append(ErrorState(e)); return; }
  const fams = cov.families.filter(f => (f.periods_covered || []).length);
  const printed = [...new Set(net.nodes.filter(n => n.kind === "stream").map(n => n.label))].sort();
  if (!streamChoice || ![...fams.map(f => f.family), ...printed].includes(streamChoice)) streamChoice = fams[0] ? fams[0].family : printed[0] || "";
  const sel = h("select", { id: "pw-stream" },
    h("optgroup", { label: "Families with data" }, fams.map(f => h("option", { value: f.family, selected: f.family === streamChoice }, f.name || famName(f.family)))),
    h("optgroup", { label: "Names as printed in the upload" }, printed.map(n => h("option", { value: n, selected: n === streamChoice }, n))));
  const inputs = [["iron", "Iron content (%)"], ["free_lime", "Free lime (%)"], ["quantity", "Quantity (t)"], ["lat", "Latitude"], ["lon", "Longitude"]].map(([k, label]) => {
    const inp = h("input", { id: `pw-${k}`, inputmode: "decimal", value: props[k], placeholder: "unknown" });
    inp.addEventListener("input", () => { props[k] = inp.value.trim(); });
    return h("label", { for: `pw-${k}` }, label, inp);
  });
  const out = h("div", { "aria-live": "polite" });
  const go = h("button", { type: "button", class: "btn primary" }, "Show pathways");
  go.addEventListener("click", () => { streamChoice = sel.value; run(out, st, src); });
  clear(box).append(Card("Stream and optional properties",
    h("div", { class: "filters" }, h("label", { for: "pw-stream" }, "Stream", sel), ...inputs, go),
    h("p", { class: "muted" }, "Properties are optional. Anything you leave empty stays unknown: nothing is looked up, guessed or filled in. Coordinates count only when both the plant's and a recipient's are documented.")), out);
  if (streamChoice) run(out, st, src);
}

async function run(out, st, src) {
  clear(out).append(Skeleton(5));
  const q = Object.entries(props).filter(([, v]) => v !== "").map(([k, v]) => `&${k}=${enc(v)}`).join("");
  let R;
  try { R = await getJSON(`/api/matching/${enc(st.uploadId)}?stream=${enc(streamChoice)}${q}`); }
  catch (e) { clear(out).append(ErrorState(e)); return; }
  const byId = Object.fromEntries((src.records || []).map(r => [r.pathway_id, r]));
  clear(out).append(h("p", { class: "muted" }, `Material classes of this stream: ${(R.material_classes || []).join(", ") || "none recognised"}. `,
    `Printed names: ${(R.printed_names || []).join(", ")}. `, R.disclaimer || "", " ", R.note || ""));
  const leads = [];
  for (const t of R.tiers) {
    if (t.evidence_class === "UNVERIFIED_LEAD") { leads.push(...t.pathways); continue; }
    const ps = t.pathways.slice().sort((a, b) => a.company.localeCompare(b.company));
    out.append(Card(TIER_TEXT[t.evidence_class] || t.evidence_class,
      ps.length ? ps.map(p => pathwayCard(p, byId[p.pathway_id])) : EmptyState("None", ["No record of this class for this stream."])));
  }
  out.append(h("details", { class: "card" }, h("summary", {}, `Names we could not confirm (${leads.length})`),
    h("p", { class: "muted" }, "These names came up as leads, but the documents read do not show them using or processing this material. Names only. ",
      "Later documents cover some of them: see ", h("a", { href: "#/buyers" }, "Potential buyers"), "."),
    h("ul", {}, leads.slice().sort((a, b) => a.company.localeCompare(b.company)).map(p => h("li", {}, p.company)))));
}

function pathwayCard(p, rec) {
  const st = { met: "MET", "not met": "NOT MET", unknown: "UNKNOWN" };
  return h("article", { class: "pathway" },
    h("h4", {}, p.company, h("span", { class: "muted" }, ` — ${p.pathway} (${p.material_class})`)),
    h("div", { class: "table-wrap" }, h("table", { class: "dt" }, h("caption", {}, `Criteria for ${p.company}`),
      h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Criterion"), h("th", { scope: "col" }, "Status"), h("th", { scope: "col" }, "Reason"))),
      h("tbody", {}, p.criteria.map(c => h("tr", {}, h("th", { scope: "row" }, c.criterion),
        h("td", {}, h("span", { class: `crit crit-${c.status.replace(" ", "-")}` }, st[c.status] || c.status.toUpperCase())), h("td", {}, c.reason)))))),
    h("button", { type: "button", class: "btn small", onclick: () => evidence(p, rec) }, "Show evidence"));
}

function evidence(p, rec) {
  const e = p.evidence || {};
  const link = e.url ? h("a", { href: e.url, target: "_blank", rel: "noopener noreferrer" }, e.url) : "not given";
  openDrawer(`Evidence: ${p.company}`, h("div", {},
    h("blockquote", { class: "quote" }, `“${e.quote || ""}”`),
    rec && rec.context_quote ? h("p", {}, "Same sentence on the page: ", h("q", {}, rec.context_quote)) : null,
    kv([["Document", e.document], ["URL", link], ["PDF page", e.pdf_page || "not a PDF"], ["Printed page", e.printed_page || "not given"],
        ["Retrieved on", e.retrieved_on], ["SHA-256 of the file read", h("code", {}, e.sha256 || "not given")],
        ["Visual check", p.visual_check === "pending (team)" ? "team visual check pending" : p.visual_check],
        ["Evidence class", p.evidence_class], ["Note", e.note]]),
    h("p", { class: "muted" }, p.explanation || "")));
}
