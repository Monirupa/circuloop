// Process families: an index from the catalogue and one page per family (coverage, balance with both readings,
// lineage, insights, declared couplings as the API states them, data needed). The unclassified group has its own page.
import { getJSON, enc } from "../api.js";
import { h, clear, Badge, Card, DataTable, EmptyState, ErrorState, Skeleton, SeverityPill, kv } from "../components.js";
import { fmtQty, fmtPct, isUnconfirmed } from "../format.js";
import { openLineage, openWhy } from "../provenance.js";
import { coverageMatrix } from "./upload.js";
import { loadNames, nodeName } from "../names.js";

let catCache = null;
async function catalogue() { return catCache || (catCache = await getJSON("/api/platform/catalogue")); }

export async function renderFamilies(main, st) {
  main.append(h("h1", {}, "Process families"),
    h("p", { class: "lead" }, "Families come from the process catalogue. Open one to see its coverage, balance, insights and couplings."));
  const box = h("div", {}, Skeleton(6)); main.append(box);
  try {
    const [cat, cov, net] = await Promise.all([catalogue(), getJSON(`/api/network/${enc(st.uploadId)}/coverage`), getJSON(`/api/network/${enc(st.uploadId)}`)]);
    const byId = Object.fromEntries(cov.families.map(f => [f.family, f]));
    clear(box).append(h("div", { class: "grid" },
      cat.families.map(f => {
        const c = byId[f.id];
        return h("section", { class: "card" }, h("h3", {}, h("a", { href: `#/family/${enc(f.id)}` }, f.name)),
          c ? kv([["Coverage", c.status], ["Periods with data", String((c.periods_covered || []).length)],
                  ["Weakest basis", c.weakest_basis ? Badge(c.weakest_basis) : "no data"]])
            : h("p", { class: "muted" }, "Not in the coverage response."),
          c && (c.fields_missing || []).length ? h("p", {}, h("strong", {}, "Data needed: "), `${c.fields_missing.length} field(s) missing`) : null);
      }),
      h("section", { class: "card" }, h("h3", {}, h("a", { href: "#/family/_unclassified" }, "Unclassified")),
        h("p", {}, `${(net.unclassified || []).length} unclassified name(s); `,
          `${(net.unmatched.materials || []).length} unmatched material(s); ${(net.unmatched.process_ids || []).length} unmatched process id(s).`))));
  } catch (e) { clear(box).append(ErrorState(e)); }
}

function familyOfNodes(net) {
  const m = {};
  net.nodes.forEach(n => { if (n.family) m[n.id] = n.family; });
  return m;
}

export async function renderFamily(main, st, fid) {
  if (fid === "_unclassified") return renderUnclassified(main, st);
  const box = h("div", {}, Skeleton(8)); main.append(box);
  let cat, cov, bal, net, ins;
  try {
    await loadNames();
    [cat, cov, bal, net, ins] = await Promise.all([catalogue(), getJSON(`/api/network/${enc(st.uploadId)}/coverage`),
      getJSON(`/api/network/${enc(st.uploadId)}/balance`), getJSON(`/api/network/${enc(st.uploadId)}`),
      getJSON(`/api/insights/${enc(st.uploadId)}?family=${enc(fid)}`)]);
  } catch (e) { clear(box).append(ErrorState(e)); return; }
  const fam = cat.families.find(f => f.id === fid);
  clear(box);
  if (!fam) { box.append(ErrorState({ status: 404, detail: `family ${fid} is not in the catalogue` })); return; }
  const c = cov.families.find(f => f.family === fid);
  const present = c ? (c.fields_present || []) : [];
  const missingF = c ? (c.fields_missing || []) : fam.data_fields_needed;
  const fieldTxt = f => `${String(f.material).replace(/_/g, " ")} (${f.direction === "out" ? "produced" : f.direction === "in" ? "received" : f.direction})`;
  main.prepend(h("h1", { title: `catalogue id ${fam.id}` }, fam.name),
    h("div", { class: "card plain" },
      h("p", {}, h("strong", {}, "What this stream is: "), `${fam.name}, produced at the ${fam.producing_unit}`,
        fam.inputs && fam.inputs.length ? ` from ${fam.inputs.join(", ")}` : "", ". ",
        `The catalogue lists ${fam.reuse_routes.length} typical reuse route${fam.reuse_routes.length === 1 ? "" : "s"} (typical practice, not plant facts).`),
      h("p", {}, h("strong", {}, "What the upload knows: "), present.length
        ? `${present.map(fieldTxt).join("; ")}, in ${(c.periods_covered || []).length} period(s); weakest basis ${c.weakest_basis || "not given"}.`
        : "nothing for this family."),
      h("p", {}, h("strong", {}, "What is missing: "), missingF.length ? missingF.map(fieldTxt).join("; ") + "." : "no required field is missing.")));

  // Data needed
  if (!c || c.data_needed || (c.fields_missing || []).length) {
    const miss = (c ? c.fields_missing : fam.data_fields_needed).map(m => `${m.material} (${m.direction}, ${m.unit_kind || m.unit || "unit not given"})`);
    box.append(Card("Missing fields", EmptyState("Data needed", miss.length ? miss : ["No field list given."])));
  }
  if (c && (c.periods_covered || []).length) box.append(Card("Coverage by period", coverageMatrix([c])));

  // Balance (stream level, both readings) for streams of this family
  const fmap = familyOfNodes(net);
  const per = r => !st.period || r.period === st.period;
  const streams = bal.stream_balance.filter(r => fmap[`mat:${r.material}`] === fid && per(r));
  const procs = bal.process_balance.filter(r => fmap[r.node] === fid && per(r));
  const factBtns = facts => Object.values(facts || {}).flat().map((f, n) => h("button", { type: "button", class: "btn small ghost",
    onclick: () => openLineage(st.uploadId, f.fact_id), title: `fact ${f.fact_id}` }, `Trace source ${n + 1}`));
  box.append(Card("Stream balance",
    h("p", { class: "muted" }, "When two readings exist (A: recycled separate from sold; B: recycled inside sold) both are shown. ",
      "Where the engine gives no verdict, none is given here."),
    DataTable([
      { key: "period", label: "Period" }, { key: "material", label: "Material" }, { key: "source_doc", label: "Source" },
      { key: "produced", label: "Produced", num: true, render: r => fmtQty(r.produced, r.unit) },
      { key: "recycled", label: "Recycled", num: true, render: r => fmtQty(r.recycled, r.unit) },
      { key: "sold", label: "Sold", num: true, render: r => fmtQty(r.sold, r.unit) },
      { key: "ra", label: "Reading A", render: r => r.two_readings ? `gap ${fmtPct(r.gap_a_pct)} (${r.status_a})` : `gap ${fmtPct(r.gap_pct)} (single reading)` },
      { key: "rb", label: "Reading B", render: r => r.two_readings ? `gap ${fmtPct(r.gap_b_pct)} (${r.status_b})` : "—" },
      { key: "verdict", label: "Verdict", render: r => r.verdict ?? (r.verdict_note || "no verdict") },
      { key: "explain", label: "Explanations", render: r => [r.reading_source, r.interpretation ? `interpretation code: ${r.interpretation}` : null, r.verdict_note].filter(Boolean).join("; ") || "—" },
      { key: "facts", label: "Lineage", render: r => h("span", { class: "badges" }, factBtns(r.facts)) },
    ], streams, { caption: "Stream balance", empty: "No stream balance rows for this family and period." })));
  box.append(Card("Process balance",
    DataTable([
      { key: "period", label: "Period" }, { key: "process", label: "Process", render: r => h("span", { title: r.node }, nodeName(r.node, r.process)) },
      { key: "inputs", label: "Inputs", num: true, render: r => fmtQty(r.inputs, r.unit) },
      { key: "outputs", label: "Outputs", num: true, render: r => fmtQty(r.outputs, r.unit) },
      { key: "gap_pct", label: "Gap", num: true, render: r => fmtPct(r.gap_pct) },
      { key: "status", label: "Status" }, { key: "reason", label: "Reason", render: r => r.reason || "—" },
      { key: "facts", label: "Lineage", render: r => h("span", { class: "badges" }, factBtns(r.facts)) },
    ], procs, { caption: "Process balance", empty: "No process balance rows for this family and period." })));

  // Insights for this family
  const items = ins.insights.filter(i => !st.period || !i.period || i.period === st.period);
  box.append(Card("Insights for this family", items.length ? h("ul", {}, items.map(i => h("li", {},
    SeverityPill(i.severity), " ", i.title, " ", Badge(i.weakest_basis, (i.evidence || []).some(isUnconfirmed)), " ",
    h("button", { type: "button", class: "btn small", onclick: () => openWhy(st.uploadId, i.id) }, "Why?"))))
    : h("p", { class: "muted" }, "No insights for this family and period.")));

  // Reuse routes and declared couplings (catalogue; text exactly as the API gives it)
  box.append(Card("Reuse routes (catalogue, typical practice)", DataTable([
    { key: "name", label: "Route" }, { key: "destination", label: "Destination" },
    { key: "basis", label: "Basis", render: r => Badge(r.basis) }, { key: "source", label: "Source", render: r => r.source || "none given" }],
    fam.reuse_routes)));
  const cps = cat.couplings.filter(x => x.from_process === fid);
  box.append(Card("Declared couplings", h("p", { class: "muted" }, cat.note), DataTable([
    { key: "effect", label: "Declared effect" }, { key: "text", label: "Effect (as the API states it)" },
    { key: "basis", label: "Basis", render: r => Badge(r.basis) }, { key: "to_process", label: "To" }],
    cps, { empty: "No couplings declared for this family." })));
}

async function renderUnclassified(main, st) {
  main.append(h("h1", {}, "Unclassified"),
    h("p", { class: "lead" }, "Names in the upload that the catalogue does not place in any family. They are listed, never guessed."));
  const box = h("div", {}, Skeleton(4)); main.append(box);
  try {
    const [net, ins] = await Promise.all([getJSON(`/api/network/${enc(st.uploadId)}`), getJSON(`/api/insights/${enc(st.uploadId)}`)]);
    const name = n => typeof n === "string" ? n : (n.material || n.name || n.process_id || JSON.stringify(n));
    const rows = [...(net.unclassified || []).map(n => ({ kind: "unclassified", name: name(n) })),
      ...(net.unmatched.materials || []).map(n => ({ kind: "unmatched material", name: name(n) })),
      ...(net.unmatched.process_ids || []).map(n => ({ kind: "unmatched process id", name: name(n) }))];
    const unc = ins.insights.filter(i => !i.family || /unclassified/i.test(i.family));
    clear(box).append(Card("Names", h("p", { class: "muted" }, net.note),
      DataTable([{ key: "kind", label: "Kind" }, { key: "name", label: "Name as written" }], rows, { empty: "Every name matched a catalogue entry." })),
      Card("Insights without a family", unc.length ? h("ul", {}, unc.map(i => h("li", {}, SeverityPill(i.severity), " ", i.title, " ",
        h("button", { type: "button", class: "btn small", onclick: () => openWhy(st.uploadId, i.id) }, "Why?"))))
        : h("p", { class: "muted" }, "None.")));
  } catch (e) { clear(box).append(ErrorState(e)); }
}
