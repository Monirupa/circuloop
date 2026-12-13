// Today (Actions): insight cards with severity, evidence badges, status controls and a "Why?" drawer.
import { getJSON, postJSON, enc } from "../api.js";
import { h, clear, Badge, SeverityPill, EmptyState, ErrorState, Skeleton, askName } from "../components.js";
import { isUnconfirmed } from "../format.js";
import { openWhy, openLineage } from "../provenance.js";

const STATUSES = ["open", "acknowledged", "dismissed"];
const filt = { family: "", severity: "", audience: "", status: "" };

export async function renderActions(main, st) {
  main.append(h("h1", {}, "Today: actions"),
    h("p", { class: "lead" }, "What to look at, why, and how sure we are. Each card links to its evidence."));
  const bar = h("div", { class: "filters", role: "search", "aria-label": "Filter insights" });
  const list = h("div", { "aria-live": "polite" }, Skeleton(6));
  main.append(bar, list);

  let all, note;
  try {
    const r = await getJSON(`/api/insights/${enc(st.uploadId)}`);
    all = r.insights; note = r.note;
  } catch (e) { clear(list).append(ErrorState(e)); return; }

  const opts = k => [...new Set(all.map(i => i[k]).filter(Boolean))].sort();
  const mk = (key, label, values) => {
    const s = h("select", { id: `f-${key}` }, h("option", { value: "" }, "All"), values.map(v => h("option", { value: v, selected: filt[key] === v }, v)));
    s.addEventListener("change", () => { filt[key] = s.value; draw(); });
    return h("label", { for: `f-${key}` }, label, s);
  };
  bar.append(mk("family", "Family", opts("family")), mk("severity", "Severity", opts("severity")),
    mk("audience", "Audience", opts("audience")), mk("status", "Status", STATUSES));

  async function draw() {
    clear(list).append(Skeleton(4));
    let items = all;
    // server-side filters for family, severity and audience (GET /api/insights/{id}?family=&severity=&audience=)
    const q = ["family", "severity", "audience"].filter(k => filt[k]).map(k => `${k}=${enc(filt[k])}`).join("&");
    try {
      if (q) items = (await getJSON(`/api/insights/${enc(st.uploadId)}?${q}`)).insights;
    } catch (e) { clear(list).append(ErrorState(e)); return; }
    if (st.period) items = items.filter(i => i.period === st.period || !i.period);
    if (filt.status) items = items.filter(i => (i.status || "open") === filt.status);
    clear(list);
    const counts = {};
    items.forEach(i => { counts[i.severity] = (counts[i.severity] || 0) + 1; });
    list.append(h("p", { class: "muted" }, `${items.length} insight${items.length === 1 ? "" : "s"} shown`,
      Object.keys(counts).length ? ` (${Object.entries(counts).map(([k, v]) => `${k}: ${v}`).join(", ")})` : "",
      st.period ? `, period ${st.period} and insights without a period` : "", ". ", note || ""));
    if (!items.length) { list.append(EmptyState("No insights match these filters", ["Clear a filter or choose another period."])); return; }
    items.forEach(i => list.append(card(st, i)));
  }
  draw();
}

function sources(i) {
  return [...new Set((i.evidence || []).map(e => e.source_doc).filter(Boolean))];
}

function card(st, i) {
  const unconf = (i.evidence || []).some(isUnconfirmed);
  const srcs = sources(i);
  const statusTxt = h("span", { class: "muted" }, `Status: ${i.status || "open"}`);
  const controls = h("div", { class: "controls", role: "group", "aria-label": `Status of ${i.title}` },
    STATUSES.map(s => h("button", { type: "button", class: "btn small", "aria-pressed": String((i.status || "open") === s),
      onclick: async () => {
        const who = await askName(`Mark as ${s}`, [`Insight: ${i.title}`, "Your name is stored with this status."]);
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
  return h("article", { class: "card insight", "aria-label": i.title },
    h("div", { class: "meta" }, SeverityPill(i.severity), h("span", {}, `Family: ${i.family || "none"}`),
      i.period ? h("span", {}, `Period: ${i.period}`) : null, h("span", {}, `Audience: ${i.audience || "not given"}`),
      h("span", {}, `Rule ${i.rule_id}`)),
    h("h3", {}, i.title),
    h("p", {}, i.statement),
    i.severity_before_cap && i.severity_before_cap !== i.severity
      ? h("p", { class: "note" }, `Severity capped from ${i.severity_before_cap} to ${i.severity}: the evidence is not team-confirmed.`) : null,
    srcs.length > 1 ? h("p", { class: "muted" }, `Grouped: the same figures appear in ${srcs.length} sources: `, srcs.join("; "), ".") : null,
    h("div", { class: "meta" }, "Evidence: ", Badge(i.weakest_basis, unconf),
      (i.evidence || []).filter(e => e.fact_id && e.type === "fact").slice(0, 6).map(e =>
        h("button", { type: "button", class: "btn small ghost", onclick: () => openLineage(st.uploadId, e.fact_id),
          "aria-label": `Open provenance of fact ${e.fact_id}` }, `${e.fact_id}${e.page ? ` (p. ${e.page})` : ""}`)),
      (i.evidence || []).filter(e => e.type !== "fact").map(e => h("span", {}, `${e.type}: ${e.source || ""}`))),
    controls);
}
