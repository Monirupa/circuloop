// Scenario lab: levers with their documented range (disabled with the API's reason), optional user coefficients that
// need a person's name ("user-entered, ASSUMED"), run, then baseline vs scenario as median (5th to 95th percentile),
// the conservation check, couplings exactly as the engine reports them, a line chart, and the 3D model parts.
import { getJSON, postJSON, enc } from "../api.js";
import { h, clear, Badge, Card, DataTable, EmptyState, ErrorState, Skeleton, kv } from "../components.js";
import { fmtNum, fmtInterval, fmtQty } from "../format.js";
import { lineChart } from "../chart.js";
import { loadNames, streamName, famName } from "../names.js";

export async function renderScenarios(main, st) {
  main.append(h("h1", {}, "Scenario lab"),
    h("p", { class: "lead" }, "Try a change on the simulation-based digital model prototype. Every output is ASSUMED: it is a model run, not a plant measurement."));
  const box = h("div", {}, Skeleton(6)); main.append(box);
  let S;
  try {
    await loadNames();
    S = await getJSON(`/api/sim/scenarios?upload_id=${enc(st.uploadId)}`);
  } catch (e) { clear(box).append(ErrorState(e)); return; }
  clear(box);
  const out = h("div", { "aria-live": "polite" });
  const parts = h("div", {}, Skeleton(2));
  box.append(form(st, S, out), out, parts);
  // loaded separately: if the parts manifest fails, the levers still work and only this card shows the error
  getJSON(`/api/sim/model-parts?upload_id=${enc(st.uploadId)}`).then(P => clear(parts).append(partsCard(P)))
    .catch(e => clear(parts).append(Card("3D model parts this upload needs", ErrorState(e))));
}

const LEVER_LABEL = { production_change_pct: "Production change (%)", route_shift_pp: "Shift share between routes (percentage points)",
  water_recycle_rate_pct: "Water recycle rate (%)", gas_use_share_pct: "Gas use share (%)", scrap_return_share_pct: "Scrap return share (%)" };

function leverRow(lv, state) {
  const id = `lv-${lv.lever}`;
  const on = h("input", { type: "checkbox", id: `${id}-on`, disabled: !lv.enabled });
  const val = h("input", { type: "number", id, min: lv.range[0], max: lv.range[1], step: "any", value: "", disabled: !lv.enabled,
    "aria-describedby": `${id}-doc` });
  const extra = [];
  const rec = { lever: lv.lever, on, val, extra: {} };
  if (lv.streams) {
    const ss = h("select", { id: `${id}-stream`, disabled: !lv.enabled }, Object.keys(lv.streams).map(k => h("option", { value: k }, streamName(k))));
    const from = h("select", { id: `${id}-from`, disabled: !lv.enabled }), to = h("select", { id: `${id}-to`, disabled: !lv.enabled });
    const fill = () => { const rs = lv.streams[ss.value] || []; [from, to].forEach((x, n) => { clear(x).append(...rs.map(r => h("option", { value: r }, famName(r)))); if (n && rs[1]) x.value = rs[1]; }); };
    ss.addEventListener("change", fill); fill();
    rec.extra = { stream: ss, from_route: from, to_route: to };
    extra.push(h("label", { for: `${id}-stream` }, "Stream", ss), h("label", { for: `${id}-from` }, "From route", from), h("label", { for: `${id}-to` }, "To route", to));
  }
  state.push(rec);
  return h("fieldset", { class: `lever${lv.enabled ? "" : " off"}` },
    h("legend", { title: lv.lever }, h("label", { for: `${id}-on` }, on, " ", LEVER_LABEL[lv.lever] || lv.lever.replace(/_/g, " "))),
    h("p", { id: `${id}-doc`, class: "muted" }, `${lv.doc}. Documented range ${fmtNum(lv.range[0])} to ${fmtNum(lv.range[1])}`,
      lv.family ? ` (family: ${famName(lv.family)})` : "", "."),
    lv.enabled ? null : h("p", { class: "note" }, "Disabled for this upload: ", lv.reason || "no reason given by the API"),
    h("div", { class: "filters" }, h("label", { for: id }, "Value", val), extra));
}

function form(st, S, out) {
  const levers = [];
  const name = h("input", { id: "sc-name", pattern: "[A-Za-z0-9_-]{1,40}", required: true, value: "", placeholder: "e.g. more_granulation" });
  const coef = S.couplings.map(c => {
    const inp = h("input", { type: "number", min: 0, step: "any", id: `cf-${c.id}`, "aria-describedby": `cf-${c.id}-d` });
    return { c, inp, row: h("tr", {}, h("th", { scope: "row" }, h("label", { for: `cf-${c.id}` }, c.id)),
      h("td", { id: `cf-${c.id}-d` }, c.effect, " ", h("span", { class: "muted" }, `(${c.direction_of_effect} ${c.affects}; catalogue coefficient ${c.coefficient === null ? "none" : fmtNum(c.coefficient)})`)),
      h("td", {}, Badge(c.basis)), h("td", {}, inp)) };
  });
  const who = h("input", { id: "cf-by", autocomplete: "name" });
  const why = h("textarea", { id: "cf-note", rows: 2, maxlength: 500 });
  const msg = h("div");
  const run = h("button", { type: "submit", class: "btn primary" }, "Run scenario");
  const f = h("form", { class: "card" },
    h("h3", {}, "1. Name and levers"),
    h("label", { for: "sc-name" }, "Scenario name (letters, digits, _ and -)", name),
    S.levers.map(lv => leverRow(lv, levers)),
    h("details", { class: "card" }, h("summary", {}, "2. Optional coupling coefficients (user-entered, ASSUMED)"),
      h("p", {}, "A coefficient turns a direction-only coupling into a number. Anything entered here is user-entered and ASSUMED, and your name is recorded with it."),
      h("div", { class: "table-wrap" }, h("table", { class: "dt" }, h("caption", {}, "Declared couplings"),
        h("thead", {}, h("tr", {}, ["Coupling", "Declared effect", "Basis", "Your coefficient"].map(t => h("th", { scope: "col" }, t)))),
        h("tbody", {}, coef.map(x => x.row)))),
      h("label", { for: "cf-by" }, "Your name (required if you enter a coefficient)", who),
      h("label", { for: "cf-note" }, "Why these values (optional)", why)),
    h("p", {}, run), msg,
    h("p", { class: "muted" }, `Saved scenarios for this upload: ${S.scenarios.map(x => x.name).join(", ") || "none"}.`));
  f.addEventListener("submit", async e => {
    e.preventDefault();
    clear(msg);
    const lv = [];
    for (const r of levers) {
      if (!r.on.checked) continue;
      const v = Number(r.val.value);
      if (r.val.value === "" || !Number.isFinite(v)) { msg.append(ErrorState({ status: 400, detail: `give a value for ${r.lever}` })); return; }
      const o = { lever: r.lever, value: v };
      for (const [k, el] of Object.entries(r.extra)) o[k] = el.value;
      lv.push(o);
    }
    const coefficients = {};
    for (const x of coef) if (x.inp.value !== "") coefficients[x.c.id] = Number(x.inp.value);
    if (Object.keys(coefficients).length && !who.value.trim()) { msg.append(ErrorState({ status: 400, detail: "enter your name: coefficients are user-entered and must say who entered them" })); who.focus(); return; }
    clear(out).append(Skeleton(6));
    try {
      const R = await postJSON("/api/sim/run", { upload_id: st.uploadId, scenario: { name: name.value, levers: lv, coefficients } });
      let notes = null;
      if (Object.keys(coefficients).length)
        notes = await postJSON(`/api/platform/uploads/${enc(st.uploadId)}/scenario-notes`, { scenario: name.value, by: who.value.trim(), note: why.value, coefficients });
      clear(out).append(result(st, R, notes));
    } catch (e2) { clear(out).append(ErrorState(e2)); }
  });
  return f;
}

function result(st, R, notes) {
  const unvalidated = R.validation_status !== "validated";
  const wrap = h("div", {});
  wrap.append(Card(`Result: ${R.scenario.name}`,
    h("p", {}, Badge(R.basis), " ", unvalidated ? h("span", { class: "badge unconfirmed" }, "UNVALIDATED") : null, " ", R.label,
      `. Validation status from the API: ${R.validation_status}.`),
    h("p", { class: "muted" }, R.note),
    notes ? h("p", { class: "note" }, `Coefficients user-entered, ASSUMED, by ${notes.by} (${notes.at})`, notes.note ? `: ${notes.note}` : "") : null,
    (R.user_coefficients || []).length ? DataTable([{ key: "coupling", label: "Coupling" }, { key: "value", label: "Coefficient", num: true },
      { key: "basis", label: "Basis", render: r => Badge(r.basis) }, { key: "source", label: "Source" }], R.user_coefficients) : null,
    h("a", { class: "btn ghost twin-link", "aria-disabled": "true", title: "Placeholder viewer: the 3D model is not built yet",
      href: `/static/twin/index.html?upload_id=${enc(st.uploadId)}&scenario=${enc(R.scenario.name)}` }, "Open in 3D twin view (placeholder)")));
  for (const res of R.results) {
    const streams = [...new Set(res.differences.map(d => d.stream))];
    const sel = h("select", { "aria-label": "Stream" }, streams.map(x => h("option", { value: x }, streamName(x))));
    const body = h("div");
    const draw = () => {
      const rows = res.differences.filter(d => d.stream === sel.value);
      const qs = [...new Set(rows.map(d => d.quantity))];
      const xs = R.forecast_periods.filter(p => rows.some(d => d.period === p));
      const colors = ["#1f5f99", "#a2531a", "#1d5c2e", "#5a1d6e", "#4f5d6b"];
      const unit = rows[0] && rows[0].unit;
      clear(body).append(
        lineChart({ xs, unit, title: `Baseline and scenario medians for ${streamName(sel.value)}`, floorZero: true,
          series: qs.slice(0, 3).flatMap((q, n) => [
            { label: `${q} (baseline)`, color: colors[n], dashed: true, points: rows.filter(d => d.quantity === q).map(d => ({ x: d.period, median: d.baseline.median })) },
            { label: `${q} (scenario)`, color: colors[n], points: rows.filter(d => d.quantity === q).map(d => ({ x: d.period, ...d.scenario })) }]) }),
        h("p", { class: "muted" }, `Lines: dashed = baseline median, solid = scenario median, band = scenario 5th to 95th percentile. First ${Math.min(3, qs.length)} of ${qs.length} quantities drawn; all are in the table. The API reports generated tonnes and flows per route; it gives no stock level (the opening stock is unknown).`),
        DataTable([
          { key: "period", label: "Period" }, { key: "quantity", label: "Quantity", render: r => r.quantity.replace(/to ([a-z0-9_]+)$/, (m, id) => `to ${famName(id)}`) },
          { key: "b", label: "Baseline", render: r => fmtInterval(r.baseline.median, r.baseline.lo, r.baseline.hi, r.unit) },
          { key: "s", label: "Scenario", render: r => fmtInterval(r.scenario.median, r.scenario.lo, r.scenario.hi, r.unit) },
          { key: "d", label: "Difference", render: r => fmtInterval(r.difference.median, r.difference.lo, r.difference.hi, r.unit) },
        ], rows, { caption: "Baseline versus scenario (ASSUMED)" }));
    };
    sel.addEventListener("change", draw); draw();
    wrap.append(Card(`Version set: ${res.version_set}; share distribution: ${res.distribution}`,
      kv([["Mass conservation check", `largest relative error ${fmtNum(res.conservation_max_rel_error, 6)} (rounded to 6 decimals; generated = routed + unrouted in every draw)`],
          ["Starting point (last printed generated value, carried forward)", carried(res)]]),
      h("label", {}, "Stream ", sel), body,
      h("h4", {}, "Couplings (as the engine reports them)"),
      DataTable([
        { key: "coupling", label: "Coupling" }, { key: "text", label: "Engine text" }, { key: "status", label: "Status" },
        { key: "basis", label: "Basis", render: r => Badge(r.basis) },
        { key: "effect", label: "Quantified effect per period", render: r => Array.isArray(r.effect) && r.effect.length
            ? h("ul", {}, r.effect.map(e => h("li", {}, `${e.period}: ${fmtInterval(e.median, e.lo, e.hi, null)}`))) : "not quantified" },
      ], res.couplings, { empty: "No coupling fired." }),
      h("p", { class: "muted" }, "Coupling effects are reported only; they are not fed back into the mass balance. Units of a quantified effect follow the coefficient, which the API does not state.")));
  }
  return wrap;
}

function carried(res) {
  const cf = res.carried_forward_from;
  if (!cf || typeof cf !== "object") return cf ? String(cf) : null;
  const unitOf = k => (res.differences.find(d => d.stream === k && d.quantity === "generated") || {}).unit;
  return h("details", {}, h("summary", {}, `${fmtNum(Object.keys(cf).length, 0)} streams`),
    h("ul", {}, Object.entries(cf).map(([k, v]) => h("li", { title: k },
      `${streamName(k)}: ${Array.isArray(v) ? `${fmtQty(v[1], unitOf(k))} in ${v[0]}` : String(v)}`))));
}

function partsCard(P) {
  return Card("3D model parts this upload needs",
    h("p", { class: "muted" }, P.fallback || ""),
    kv([["Required", `${fmtNum((P.required_model_parts || []).length, 0)} parts`], ["Missing from the 3D model", `${fmtNum((P.missing_model_parts || []).length, 0)} parts`]]),
    h("details", {}, h("summary", {}, "List the missing parts"), h("ul", { class: "cols" }, (P.missing_model_parts || []).map(x => h("li", {}, x)))));
}
