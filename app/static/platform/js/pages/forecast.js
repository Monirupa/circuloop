// Forecast and alerts: upload series (length, method, "too short to trust"), history + forecast with the 90 % band
// (floored at 0 with the API's note), an energy panel for the UCI DAEWOO data (a different plant), and alerts only from
// insight rule R8 (persistence). Raw anomaly flags are never shown.
import { getJSON, enc } from "../api.js";
import { h, clear, Badge, Card, DataTable, EmptyState, ErrorState, Skeleton, SeverityPill, kv } from "../components.js";
import { fmtNum, fmtQty, fmtPct } from "../format.js";
import { lineChart } from "../chart.js";
import { openWhy } from "../provenance.js";
import { loadNames, streamName, nodeName, friendlyText } from "../names.js";

let chosen = null;

function seriesName(id) {
  const [stream, route0, share] = String(id).split("|");
  const v = (String(id).match(/@v(\d+)$/) || [])[1];
  const route = String(route0 || "").replace(/@v\d+$/, "");
  const r = route === "generated" ? "generated" : nodeName(route, route).toLowerCase();
  return `${streamName(stream)}: ${r}${share ? " (share)" : ""}${v ? ` (version set ${v})` : ""}`;
}

export async function renderForecast(main, st) {
  main.append(h("h1", {}, "Forecast and alerts"),
    h("p", { class: "lead" }, "Short-range outlooks for the upload's series, and the energy model on a separate public dataset. Every forecast extrapolates and is ASSUMED."));
  const top = h("div", {}, Skeleton(4)), energy = h("div", {}, Skeleton(4)), alerts = h("div", {}, Skeleton(2));
  main.append(alerts, top, energy);
  await loadNames();
  renderAlerts(alerts, st);
  renderSeries(top, st);
  renderEnergy(energy);
}

async function renderAlerts(box, st) {
  try {
    const [ins, wf] = await Promise.all([getJSON(`/api/insights/${enc(st.uploadId)}`), getJSON("/api/platform/energy-walkforward")]);
    const r8 = ins.insights.filter(i => i.rule_id === "R8");
    const rng = wf.flag_rate_pct_range_A;
    clear(box).append(Card("Alerts (persistence rule only)",
      h("p", {}, "An alert appears only when the insight engine's persistence rule (R8) fires. Single anomaly flags are not alerts and are not shown."),
      rng ? h("p", { class: "note" }, `Caveat: on the walk-forward test blocks the raw flag rule fired on ${fmtPct(rng[0], 1)} to ${fmtPct(rng[1], 1)} of readings per fold, far too often to be an alarm on its own. ${wf.flag_rule.charAt(0).toUpperCase()}${wf.flag_rule.slice(1)}`) : null,
      r8.length ? h("ul", {}, r8.map(i => h("li", {}, SeverityPill(i.severity), " ", friendlyText(i.title), " ",
        h("button", { class: "btn small", type: "button", onclick: () => openWhy(st.uploadId, i.id) }, "Why?"))))
        : h("p", { class: "muted" }, "No persistence alerts for this upload.")));
  } catch (e) { clear(box).append(ErrorState(e)); }
}

async function renderSeries(box, st) {
  let L;
  try { L = await getJSON(`/api/forecast/${enc(st.uploadId)}/series`); } catch (e) { clear(box).append(ErrorState(e)); return; }
  clear(box);
  if (!L.series.length) { box.append(Card("Series", EmptyState("Data needed", ["No series in this upload can be forecast."]))); return; }
  if (!chosen || !L.series.some(x => x.series === chosen)) chosen = (L.series.find(x => x.kind === "tonnes") || L.series[0]).series;
  const detail = h("div");
  const sel = h("select", { id: "fc-series" }, L.series.map(x => h("option", { value: x.series, selected: x.series === chosen }, seriesName(x.series))));
  sel.addEventListener("change", () => { chosen = sel.value; drawOne(detail, st, chosen); });
  box.append(Card("Upload series",
    h("label", { for: "fc-series" }, "Series ", sel), detail,
    h("details", {}, h("summary", {}, `All ${fmtNum(L.series.length, 0)} series`),
      DataTable([{ key: "series", label: "Series", render: r => h("span", { title: r.series }, seriesName(r.series)) },
        { key: "unit", label: "Unit" }, { key: "length", label: "Points", num: true }, { key: "method_class", label: "Method class" },
        { key: "version_set", label: "Version set" }], L.series))));
  drawOne(detail, st, chosen);
}

async function drawOne(box, st, id) {
  clear(box).append(Skeleton(3));
  try {
    const [F, Hh] = await Promise.all([getJSON(`/api/forecast/${enc(st.uploadId)}?series=${enc(id)}`),
      getJSON(`/api/platform/uploads/${enc(st.uploadId)}/series-history?series=${enc(id)}`)]);
    const next = "Next period";
    const xs = [...Hh.points.map(p => p.period), next];
    const iv = F.interval_90;
    clear(box).append(
      h("p", {}, Badge(F.evidence), " ", F.too_short_to_trust ? h("span", { class: "badge unconfirmed" }, "TOO SHORT TO TRUST") : null, " ",
        `${fmtNum(F.length, 0)} points; method chosen: ${F.method || "none"} (${F.selection_rule || "no selection rule given"}). ${F.note || ""}`),
      lineChart({ xs, unit: F.unit, floorZero: true, title: `History and forecast for ${seriesName(id)}`, series: [
        { label: "history", color: "#1f5f99", points: Hh.points.map(p => ({ x: p.period, median: p.value })) },
        // forecast drawn from the last printed point to the next period; the band is the 90 % interval, floored at 0
        { label: "forecast", color: "#a2531a", dashed: true, points: [
          ...(Hh.points.length ? [{ x: Hh.points[Hh.points.length - 1].period, median: Hh.points[Hh.points.length - 1].value,
                                     lo: Hh.points[Hh.points.length - 1].value, hi: Hh.points[Hh.points.length - 1].value }] : []),
          { x: next, median: Math.max(F.forecast, 0), lo: iv ? Math.max(iv[0], 0) : NaN, hi: iv ? Math.max(iv[1], 0) : NaN }] }] }),
      iv && iv[0] < 0 ? h("p", { class: "note" }, "The lower end of the 90 % interval was negative; shown as 0.") : "",
      kv([
        ["Forecast for the next period", fmtQty(F.forecast, F.unit)],
        ["90 % interval", iv ? `${fmtQty(iv[0], F.unit)} to ${fmtQty(iv[1], F.unit)}` : "not given (too few points for an interval)"],
        F.display_note ? ["Note", F.display_note] : null,
        ["Last printed value", fmtQty(F.last_value, F.unit)],
      ]),
      F.selection && typeof F.selection === "object" ? DataTable([{ key: "m", label: "Candidate method" }, { key: "mae", label: "Rolling-origin MAE", num: true, render: r => fmtQty(r.mae, F.unit) }],
        Object.entries(F.selection).map(([m, mae]) => ({ m, mae })), { caption: "How the method was chosen (lower is better)" }) : null);
  } catch (e) { clear(box).append(ErrorState(e)); }
}

async function renderEnergy(box) {
  let W;
  try { W = await getJSON("/api/platform/energy-walkforward"); } catch (e) { clear(box).append(ErrorState(e)); return; }
  const models = [...new Set(W.rows.map(r => r.model))];
  const folds = [...new Set(W.rows.filter(r => r.ordering === "A").map(r => r.fold))];
  const pivot = folds.map(f => Object.fromEntries([["fold", f], ...models.map(m => [m, (W.rows.find(r => r.ordering === "A" && r.fold === f && r.model === m) || {}).mae])]));
  const shapBox = h("div");
  clear(box).append(Card("Energy model (different plant from the slag data)",
    h("p", { class: "banner banner-info" }, W.data),
    h("h4", {}, "Walk-forward validation: mean absolute error per fold (ordering A), kWh per 15-minute reading"),
    DataTable([{ key: "fold", label: "Fold", num: true }, ...models.map(m => ({ key: m, label: m, num: true, render: r => fmtQty(r[m], "kWh", 2) }))], pivot,
      { caption: "Lower is better. Persistence, seasonal naive and linear regression are the baselines." }),
    h("details", {}, h("summary", {}, "Full table (MAE, RMSE, R squared, both orderings)"),
      DataTable([{ key: "ordering", label: "Ordering" }, { key: "fold", label: "Fold", num: true }, { key: "model", label: "Model" },
        { key: "mae", label: "MAE", num: true, render: r => fmtQty(r.mae, "kWh", 2) }, { key: "rmse", label: "RMSE", num: true, render: r => fmtQty(r.rmse, "kWh", 2) },
        { key: "r2", label: "R squared", num: true, render: r => fmtNum(r.r2, 3) }, { key: "n_test", label: "Test readings", num: true, render: r => fmtNum(r.n_test, 0) }], W.rows)),
    h("h4", {}, "What the model uses (SHAP)"),
    h("p", {}, "SHAP shows what the model uses for its predictions, not what causes energy use."),
    W.global_importance ? bars(W.global_importance.map(g => ({ label: g.feature, value: g.mean_abs_shap_kwh })), "kWh", "Mean absolute SHAP over the last fold's test block")
      : h("p", { class: "muted" }, `SHAP not available: ${W.shap_unavailable || "no reason given"}`),
    W.shap_test_block ? shapOne(W, shapBox) : null, shapBox));
}

function bars(items, unit, caption) {
  const max = Math.max(...items.map(i => Math.abs(i.value))) || 1;
  return h("figure", { class: "bars" }, h("figcaption", { class: "muted" }, caption),
    items.map(i => h("div", { class: "bar-row" }, h("span", { class: "bar-l" }, i.label),
      h("span", { class: "bar-track" }, h("span", { class: `bar ${i.value < 0 ? "neg" : ""}`, style: `width:${(100 * Math.abs(i.value)) / max}%` })),
      h("span", { class: "bar-v tabnum" }, fmtQty(i.value, unit, 2)))));
}

function shapOne(W, out) {
  const [a, b] = W.shap_test_block;
  const inp = h("input", { type: "number", id: "shap-i", min: a, max: b, step: 1, value: a });
  const go = h("button", { type: "button", class: "btn" }, "Explain this reading");
  go.addEventListener("click", async () => {
    clear(out).append(Skeleton(2));
    try {
      const E = await getJSON(`/api/forecast/explain?index=${enc(inp.value)}`);
      // the API's "flagged" field is deliberately not shown: raw flags are not alerts
      clear(out).append(kv([["Reading time", E.timestamp], ["Prediction", fmtQty(E.prediction_kwh, "kWh", 2)], ["Actual", fmtQty(E.actual_kwh, "kWh", 2)],
        ["Model base value", fmtQty(E.base_value_kwh, "kWh", 2)]]),
        bars(E.contributions.map(c => ({ label: `${c.feature} = ${fmtNum(c.value)}`, value: c.shap_kwh })), "kWh", "SHAP contribution of each input for this reading (positive pushes the prediction up)"),
        h("p", { class: "muted" }, E.note));
    } catch (e) { clear(out).append(ErrorState(e)); }
  });
  return h("div", { class: "filters" }, h("label", { for: "shap-i" }, `Reading number (${fmtNum(a, 0)} to ${fmtNum(b, 0)}, last fold's test block)`, inp), go);
}
