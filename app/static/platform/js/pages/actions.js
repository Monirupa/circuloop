// Today (Actions): a summary strip, then insights grouped by rule and family (count + expandable list). Every card keeps
// its severity, evidence badges, "Trace source" buttons, status controls and the "Why?" drawer.
import { getJSON, postJSON, enc } from "../api.js";
import { h, clear, Badge, SeverityPill, EmptyState, ErrorState, Skeleton, askName } from "../components.js";
import { fmtNum, isUnconfirmed } from "../format.js";
import { openWhy, openLineage, notesFor } from "../provenance.js";
import { loadNames, famName, friendlyText } from "../names.js";

const STATUSES = ["open", "acknowledged", "dismissed"];
const filt = { family: "", severity: "", audience: "", status: "" };

export async function renderActions(main, st) {
  main.append(h("h1", {}, "Today: actions"),
    h("p", { class: "lead" }, "What to look at, why, and how sure we are. Each card links to its evidence."));
  const strip = h("div", { class: "strip", "aria-label": "Summary" }, Skeleton(1));
  const bar = h("div", { class: "filters", role: "search", "aria-label": "Filter insights" });
  const list = h("div", { "aria-live": "polite" }, Skeleton(6));
  main.append(strip, bar, list);

  let all, note;
  try {
    await loadNames();
    const r = await getJSON(`/api/insights/${enc(st.uploadId)}`);
    all = r.insights; note = r.note;
  } catch (e) { clear(list).append(ErrorState(e)); return; }
  summary(strip, st, all);

  const opts = k => [...new Set(all.map(i => i[k]).filter(Boolean))].sort();
  const mk = (key, label, values, show = v => v) => {
    const s = h("select", { id: `f-${key}` }, h("option", { value: "" }, "All"), values.map(v => h("option", { value: v, selected: filt[key] === v }, show(v))));
    s.addEventListener("change", () => { filt[key] = s.value; draw(); });
    return h("label", { for: `f-${key}` }, label, s);
  };
  bar.append(mk("family", "Family", opts("family"), famName), mk("severity", "Severity", opts("severity")),
    mk("audience", "Audience", opts("audience")), mk("status", "Status", STATUSES));

  async function draw() {
    clear(list).append(Skeleton(4));
    let items = all;
    const q = ["family", "severity", "audience"].filter(k => filt[k]).map(k => `${k}=${enc(filt[k])}`).join("&");
    try { if (q) items = (await getJSON(`/api/insights/${enc(st.uploadId)}?${q}`)).insights; }
    catch (e) { clear(list).append(ErrorState(e)); return; }
    if (st.period) items = items.filter(i => i.period === st.period || !i.period);
    if (filt.status) items = items.filter(i => (i.status || "open") === filt.status);
    clear(list);
    list.append(h("p", { class: "muted" }, `${fmtNum(items.length, 0)} insight${items.length === 1 ? "" : "s"} shown`,
      st.period ? `, period ${st.period} and insights without a period` : "", ". ", note || ""));
    if (!items.length) { list.append(EmptyState("No insights match these filters", ["Clear a filter or choose another period."])); return; }
    // group by rule and family
    const groups = new Map();
    for (const i of items) {
      const k = i.rule_id;   // grouped by rule; the family of each item is on its card
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(i);
    }
    const sevRank = { action: 0, review: 1, info: 2 };
    const ordered = [...groups.values()].sort((a, b) => (sevRank[a[0].severity] ?? 3) - (sevRank[b[0].severity] ?? 3));
    for (const g of ordered) {
      if (g.length === 1) { list.append(card(st, g[0])); continue; }
      const head = String(g[0].title).split(":")[0];
      list.append(h("details", { class: "group card" },
        h("summary", {}, SeverityPill(g[0].severity), " ", h("strong", {}, `${head}: ${fmtNum(g.length, 0)} items`),
          h("span", { class: "muted" }, ` (rule ${g[0].rule_id}; families: ${[...new Set(g.map(i => i.family ? famName(i.family) : "not tied to a family"))].join(", ")})`)),
        g.map(i => card(st, i))));
    }
  }
  draw();
}

async function summary(strip, st, all) {
  const sev = {};
  all.forEach(i => { sev[i.severity] = (sev[i.severity] || 0) + 1; });
  const tile = (label, value, sub) => h("div", { class: "tile" }, h("div", { class: "tile-v tabnum" }, value), h("div", { class: "tile-l" }, label),
    sub ? h("div", { class: "tile-s muted" }, sub) : null);
  clear(strip).append(...Object.entries(sev).map(([k, v]) => tile(`${k} insights`, fmtNum(v, 0))));
  try {
    const [cov, det, notes] = await Promise.all([getJSON(`/api/network/${enc(st.uploadId)}/coverage`),
      getJSON(`/api/platform/uploads/${enc(st.uploadId)}`), notesFor(st.uploadId)]);
    const withData = cov.families.filter(f => (f.periods_covered || []).length).length;
    const vals = Object.values(notes);
    const awaiting = vals.filter(n => !/team confirmed/i.test(n)).length;
    strip.append(
      tile("families with data", `${fmtNum(withData, 0)} of ${fmtNum(cov.families.length, 0)}`, `${fmtNum(cov.families.length - withData, 0)} data needed`),
      tile("balance records needing review", fmtNum(det.report ? det.report.balance_flagged : null, 0)),
      tile("facts awaiting team confirmation", `${fmtNum(awaiting, 0)} of ${fmtNum(vals.length, 0)}`));
  } catch (e) { strip.append(ErrorState(e)); }
}

function sources(i) {
  return [...new Set((i.evidence || []).map(e => e.source_doc).filter(Boolean))];
}

function card(st, i) {
  const unconf = (i.evidence || []).some(isUnconfirmed);
  const srcs = sources(i);
  const statusTxt = h("span", { class: "muted" }, `Status: ${i.status || "open"}`);
  const controls = h("div", { class: "controls", role: "group", "aria-label": `Status of ${friendlyText(i.title)}` },
    STATUSES.map(s => h("button", { type: "button", class: "btn small", "aria-pressed": String((i.status || "open") === s),
      onclick: async () => {
        const who = await askName(`Mark as ${s}`, [`Insight: ${friendlyText(i.title)}`, "Your name is stored with this status."]);
        if (!who) return;
        try {
          const r = await postJSON(`/api/insights/${enc(st.uploadId)}/${enc(i.id)}/status`, { status: s, by: who.name });
          i.status = r.status;
          controls.querySelectorAll("button[aria-pressed]").forEach(b => b.setAttribute("aria-pressed", String(b.textContent === r.status)));
          statusTxt.textContent = `Status: ${r.status} (by ${r.by}, ${r.at})`;
        } catch (e) { controls.append(ErrorState(e)); }
      } }, s)),
    statusTxt,
    h("button", { type: "button", class: "btn small primary", onclick: () => openWhy(st.uploadId, i.id) }, "Why?"));
  const facts = (i.evidence || []).filter(e => e.fact_id && e.type === "fact");
  return h("article", { class: "card insight", "aria-label": friendlyText(i.title) },
    h("div", { class: "meta" }, SeverityPill(i.severity), h("span", { title: i.family || "" }, `Family: ${i.family ? famName(i.family) : "not tied to a family"}`),
      i.period ? h("span", {}, `Period: ${i.period}`) : null, h("span", {}, `Audience: ${i.audience || "not given"}`),
      h("span", { title: i.id }, `Rule ${i.rule_id}`)),
    h("h3", { title: i.title }, friendlyText(i.title)),
    h("p", { title: "Original text: " + i.statement }, friendlyText(i.statement)),
    i.severity_before_cap && i.severity_before_cap !== i.severity
      ? h("p", { class: "note" }, `Severity capped from ${i.severity_before_cap} to ${i.severity}: the evidence is not team-confirmed.`) : null,
    srcs.length > 1 ? h("p", { class: "muted" }, `Grouped: the same figures appear in ${srcs.length} sources: `, srcs.join("; "), ".") : null,
    h("div", { class: "meta" }, "Evidence: ", Badge(i.weakest_basis, unconf),
      facts.slice(0, 6).map((e, n) => h("button", { type: "button", class: "btn small ghost", title: `fact ${e.fact_id}${e.page ? `, PDF page ${e.page}` : ""}`,
        onclick: () => openLineage(st.uploadId, e.fact_id) }, `Trace source ${n + 1}`)),
      (i.evidence || []).filter(e => e.type !== "fact").map(e => h("span", {}, `${e.type}: ${e.source || ""}`))),
    controls);
}
