// What this system can and cannot tell you: the validation split rule, MAPE against baselines (a model worse than a
// baseline is shown as worse), coverage, the injected-error detection table (including what cannot be detected), the
// walk-forward energy results and the limitations list from the notes. Every number comes from an API.
import { getJSON, enc } from "../api.js";
import { h, clear, Card, DataTable, EmptyState, ErrorState, Skeleton, kv } from "../components.js";
import { fmtNum, fmtQty, fmtPct } from "../format.js";
import { coverageMatrix } from "./upload.js";
import { loadNames, streamName, nodeName, friendlyText, plainReason } from "../names.js";

// Baseline definitions as written in app/sim/validate.py (method descriptions, not data)
const BASELINES = { b1: "Baseline 1: last calibration tonnes carried forward",
  b2: "Baseline 2: last calibration shares x printed generation", b3: "Baseline 3: previous period's shares x printed generation" };

export async function renderValidation(main, st) {
  main.append(h("h1", {}, "What this system can and cannot tell you"),
    h("p", { class: "lead" }, "How each part was checked, where it fails, and what it cannot know. Failures are listed as plainly as successes."));
  await loadNames();
  const sim = h("div", {}, Skeleton(4)), cov = h("div"), inj = h("div", {}, Skeleton(3)), en = h("div", {}, Skeleton(3)), lim = h("div", {}, Skeleton(3));
  main.append(sim, cov, inj, en, lim);
  if (st.uploadId) { simPart(sim, st); covPart(cov, st); }
  else clear(sim).append(Card("Simulation validation", EmptyState("Data needed", ["Choose an upload in the top bar to see its held-out validation and coverage."])));
  let V, W;
  try { [V, W] = await Promise.all([getJSON("/api/platform/validation-summary"), getJSON("/api/platform/energy-walkforward")]); }
  catch (e) { clear(inj).append(ErrorState(e)); return; }
  injPart(inj, V.consistency); energyPart(en, W);
  clear(lim).append(Card("Known limitations (from the research notes)", h("ul", {}, V.limitations.map(t => h("li", {}, t.replace(/\*\*/g, "").replace(/~~[^~]*~~\s*/g, "").replace(/`/g, "")))),
    h("p", { class: "muted" }, `Source: ${V.sources.join("; ")}.`)));
}

async function simPart(box, st) {
  let S;
  try { S = await getJSON(`/api/sim/validation?upload_id=${enc(st.uploadId)}`); } catch (e) { clear(box).append(ErrorState(e)); return; }
  const rows = S.summary.map(s => {
    const best = ["b1", "b2", "b3"].filter(b => typeof s[`${b}_mape`] === "number");
    const beaten = typeof s.normal_mape === "number" ? best.filter(b => s[`${b}_mape`] < s.normal_mape) : [];
    return { ...s, beaten };
  });
  const worse = rows.filter(r => r.beaten.length);
  clear(box).append(Card("Simulation: checked against held-out periods",
    kv([["Status", S.status], ["Split rule", S.split.rule], ["Calibration periods", (S.split.calibration || []).join(", ") || "none"],
        ["Validation periods", (S.split.validation || []).join(", ") || "none"], ["Note", S.note]]),
    (S.reading || []).length ? h("div", { class: "note" }, S.reading.slice(0, 3).map(t => h("p", { title: t }, friendlyText(t.replace(/\*\*/g, "")).replace(/ \/ Use:(\w+)/g, " / $1")))) : null,
    h("p", {}, h("strong", {}, `${fmtNum(worse.length, 0)} of ${fmtNum(rows.length, 0)} model rows are worse than at least one baseline. `),
      "MAPE is the mean absolute percentage error on the validation periods; lower is better."),
    h("ul", { class: "muted" }, Object.values(BASELINES).map(t => h("li", {}, t))),
    DataTable([
      { key: "stream", label: "Stream", render: r => h("span", { title: r.stream }, streamName(r.stream)) },
      { key: "measure", label: "Measure", render: r => h("span", { title: r.measure }, nodeName(r.measure, r.measure)) },
      { key: "variant", label: "Variant" }, { key: "periods", label: "Periods", num: true },
      { key: "normal_mape", label: "Model MAPE (normal)", num: true, render: r => fmtPct(r.normal_mape, 1) },
      { key: "lognormal_mape", label: "Model MAPE (lognormal)", num: true, render: r => fmtPct(r.lognormal_mape, 1) },
      { key: "b1_mape", label: "Baseline 1", num: true, render: r => fmtPct(r.b1_mape, 1) },
      { key: "b2_mape", label: "Baseline 2", num: true, render: r => fmtPct(r.b2_mape, 1) },
      { key: "b3_mape", label: "Baseline 3", num: true, render: r => fmtPct(r.b3_mape, 1) },
      { key: "normal_coverage", label: "Interval coverage" },
      { key: "beaten", label: "Verdict", sort: r => r.beaten.length, render: r => r.beaten.length
          ? h("span", { class: "crit crit-not-met" }, `WORSE THAN ${r.beaten.map(b => b.toUpperCase()).join(", ")}`)
          : typeof r.normal_mape === "number" ? h("span", { class: "crit crit-met" }, "NOT WORSE") : "no MAPE" },
    ], rows, { caption: "Model versus baselines on held-out periods" }),
    (S.not_modelled || []).length ? h("details", {}, h("summary", {}, `Needs data (${S.not_modelled.length})`),
      h("ul", {}, S.not_modelled.map(n => h("li", {}, `${streamName(n.stream || n.family || "")} can't be simulated yet: ${plainReason(n.reason)}`)))) : null));
}

async function covPart(box, st) {
  try {
    const C = await getJSON(`/api/network/${enc(st.uploadId)}/coverage`);
    clear(box).append(Card("Coverage of this upload", coverageMatrix(C.families)));
  } catch (e) { clear(box).append(ErrorState(e)); }
}

function injPart(box, C) {
  const T = C.summary.by_error_type;
  const rows = Object.entries(T).map(([k, v]) => ({ type: k.replace(/_/g, " "), ...v }));
  clear(box).append(Card("Record-consistency check: injected errors (on the public Form V records)",
    h("p", {}, `Known errors were injected into the records and the check was run again (tolerance ${fmtNum(C.tolerance_pct)} %). `,
      `On the unmodified records, ${fmtNum(C.rows_flagged_on_clean_data, 0)} of ${fmtNum(C.rows_total, 0)} rows are already flagged.`),
    DataTable([
      { key: "type", label: "Injected error" }, { key: "trials", label: "Trials", num: true }, { key: "applicable", label: "Applicable", num: true },
      { key: "detected", label: "Detected", num: true }, { key: "detection_rate", label: "Detection rate", num: true, render: r => fmtPct(100 * r.detection_rate, 1) },
      { key: "false_alarm_rate", label: "False-alarm rate", num: true, render: r => fmtPct(100 * r.false_alarm_rate, 1) },
      { key: "can", label: "Can this check see it?", sort: r => r.detected, render: r => r.detected === 0
          ? h("span", { class: "crit crit-not-met" }, "CANNOT DETECT") : r.detected < r.applicable ? h("span", { class: "crit crit-unknown" }, "PARTLY") : h("span", { class: "crit crit-met" }, "DETECTED") },
    ], rows, { caption: "Detection by error type" }),
    h("h4", {}, "Definitions"), kv(Object.entries(C.definitions || {}).map(([k, v]) => [k.replace(/_/g, " "), v])),
    h("h4", {}, "Limits of this test"), h("ul", {}, (C.limitations || []).map(t => h("li", {}, t)))));
}

function energyPart(box, W) {
  const models = [...new Set(W.rows.map(r => r.model))];
  const folds = [...new Set(W.rows.filter(r => r.ordering === "A").map(r => r.fold))];
  const pivot = folds.map(f => Object.fromEntries([["fold", f], ...models.map(m => [m, (W.rows.find(r => r.ordering === "A" && r.fold === f && r.model === m) || {}).mae])]));
  const model = models[0];
  const lost = pivot.filter(p => models.slice(1).some(b => typeof p[b] === "number" && p[b] < p[model])).map(p => p.fold);
  clear(box).append(Card("Energy forecast: walk-forward validation (different plant from the slag data)",
    h("p", { class: "muted" }, W.data),
    h("p", {}, lost.length ? h("strong", {}, `${model} is worse than a baseline in fold(s) ${lost.join(", ")}.`) : `${model} is not worse than any baseline in any fold (ordering A).`),
    DataTable([{ key: "fold", label: "Fold", num: true }, ...models.map(m => ({ key: m, label: m, num: true, render: r => fmtQty(r[m], "kWh", 2) }))], pivot,
      { caption: "Mean absolute error per fold, ordering A (lower is better)" }),
    W.flag_rate_pct_range_A ? h("p", { class: "note" }, `Raw anomaly flags fired on ${fmtPct(W.flag_rate_pct_range_A[0], 1)} to ${fmtPct(W.flag_rate_pct_range_A[1], 1)} of readings per fold, so they are not used as alerts. ${W.flag_rule.charAt(0).toUpperCase()}${W.flag_rule.slice(1)}`) : null));
}
