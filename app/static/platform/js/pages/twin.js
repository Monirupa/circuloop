// Twin view: a viewer of GET /api/sim/state, the simulation-based digital model prototype (no live plant link).
// It computes nothing: flows, stocks, alerts and evidence come from the state; "what changed" comes from POST
// /api/sim/run (differences against the baseline with the same random draws). Drawing sizes (line width, heap height)
// are scaled to the largest value of the same unit or part in the state. Shapes are illustrative by part type and
// positions are the catalogue's drawing hints (js/twin3d.js). Rules: app/static/twin/README.md.
import { getJSON, postJSON, enc } from "../api.js";
import { h, clear, Badge, Banner, Card, DataTable, ErrorState, Skeleton, kv } from "../components.js";
import { fmtNum, fmtQty, fmtInterval } from "../format.js";
import { loadNames, streamName, nodeName, plainReason } from "../names.js";
import { partShape, ghostShape, makeProjector, faceSvg, siteLayout } from "../twin3d.js";
import { leverRow } from "./scenarios.js";

const NS = "http://www.w3.org/2000/svg";
const EV_COLOR = { OBSERVED: "#1d5c2e", DERIVED: "#2e3a7a", ASSUMED: "#a2531a" };
const WHATIF = "twin_whatif";                 // the Twin view's own saved scenario (overwritten on each Apply)
const view = { layout: "site", mode: "plan", rot: 0, cam: { yaw: 35, pitch: 32, dist: 150 }, step: 0, playing: null, selected: null,
               dist: "normal", scenario: null, run: null, labels: null };

function s(tag, attrs = {}, ...kids) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== null && v !== undefined) el.setAttribute(k, String(v));
  kids.flat().forEach(k => { if (k !== null && k !== undefined && k !== false) el.append(k instanceof Node ? k : document.createTextNode(String(k))); });
  return el;
}

function friendly(n) {
  const id = String(n.id);
  if (id.startsWith("src:")) return streamName(id.slice(4));
  if (id.startsWith("stock:")) return `Stock: ${streamName(id.slice(6))}`;
  if (id.startsWith("dst:")) return nodeName(id.slice(4), id.slice(4));
  return n.label;
}
function unitOf(state, material) { return state.units[`stream:${material}`] || state.units.flows || "unit not given"; }
function camera() {
  return view.mode === "plan" ? { yaw: 45 + 90 * view.rot, pitch: 35, persp: false, dist: 150 } : { ...view.cam, persp: true };
}

// differences of the applied scenario for one period, keyed by twin flow id / producer node id (values from the API)
function changesAt(S, period) {
  if (!view.run) return { flows: {}, nodes: {}, rows: [] };
  const res = view.run.results.find(r => r.distribution === view.dist && r.version_set === S.version_set) || view.run.results[0];
  const rows = res.differences.filter(d => d.period === period && Math.abs(d.difference.median) > 0);
  const flows = {}, nodes = {};
  for (const d of rows) {
    const m = String(d.quantity).match(/^flow to (.+)$/);
    if (m) flows[`src:${d.stream}->dst:${m[1]}`] = d;
    else if (d.quantity === "generated") nodes[`src:${d.stream}`] = d;
  }
  return { flows, nodes, rows };
}

export async function renderTwin(main, st, arg) {
  if (arg) view.scenario = decodeURIComponent(arg);
  main.append(h("h1", {}, "Twin view"),
    h("p", { class: "lead" }, "Simulation-based digital model prototype (no live plant link). It replays the simulation state; it does not watch the plant."));
  const controls = h("div", { class: "filters twin-controls" });
  const whatif = h("div");
  const body = h("div", {}, Skeleton(6));
  main.append(controls, whatif, body);
  await loadNames();
  try { view.cat = view.cat || await getJSON("/api/platform/catalogue"); } catch { view.cat = null; }
  let SC = null;
  if (st.uploadId) {
    try { SC = await getJSON(`/api/sim/scenarios?upload_id=${enc(st.uploadId)}`); }
    catch (e) { clear(body).append(ErrorState(e)); return; }
  }
  const names = SC ? SC.scenarios.map(x => x.name) : [];
  if (!names.includes(view.scenario)) { view.scenario = null; view.run = null; }
  if (view.scenario && (!view.run || view.run.scenario.name !== view.scenario)) {
    // opened with a scenario (the Scenario lab's link, or a reload): re-run it to get its differences against the baseline
    const def = SC.scenarios.find(x => x.name === view.scenario);
    try { view.run = await postJSON("/api/sim/run", { upload_id: st.uploadId, scenario: { name: def.name, levers: def.levers || [], coefficients: def.coefficients || {} } }); }
    catch (e) { view.run = null; body.prepend(ErrorState(e)); }
  }
  const sc = h("select", { id: "tw-scenario", disabled: !st.uploadId });
  const fillScenarios = list => clear(sc).append(...(st.uploadId
    ? list.map(n => h("option", { value: n === "baseline" ? "" : n, selected: (view.scenario || "") === (n === "baseline" ? "" : n) }, n === WHATIF ? "what-if (Twin view)" : n))
    : [h("option", {}, "fixture (no upload chosen)")]));
  fillScenarios(names);
  const di = h("select", { id: "tw-dist", disabled: !st.uploadId }, ["normal", "lognormal"].map(d => h("option", { value: d, selected: view.dist === d }, d)));
  sc.addEventListener("change", async () => {
    view.scenario = sc.value || null; view.step = 0;
    view.run = null;
    const def = SC && SC.scenarios.find(x => x.name === view.scenario);
    if (def) {   // re-run the saved scenario to get its differences against the baseline (same random draws)
      try { view.run = await postJSON("/api/sim/run", { upload_id: st.uploadId, scenario: { name: def.name, levers: def.levers || [], coefficients: def.coefficients || {} } }); }
      catch (e) { body.prepend(ErrorState(e)); }
    }
    load();
  });
  di.addEventListener("change", () => { view.dist = di.value; load(); });
  controls.append(h("label", { for: "tw-scenario" }, "Scenario", sc), h("label", { for: "tw-dist" }, "Share distribution", di),
    h("span", { class: "muted" }, st.uploadId ? "Change the factory below, or pick a scenario saved in the Scenario lab." : "Choose an upload in the top bar to view its simulation; until then the SYNTHETIC fixture is shown."));
  if (SC) whatif.append(whatIfPanel(st, SC, async R => {
    view.run = R; view.scenario = WHATIF;
    SC = await getJSON(`/api/sim/scenarios?upload_id=${enc(st.uploadId)}`);
    fillScenarios(SC.scenarios.map(x => x.name));
    view.step = 0;
    await load();
    const firstForecast = view.state ? view.state.timeline.findIndex(t => t.kind === "forecast") : -1;
    if (firstForecast >= 0) { view.step = firstForecast; draw(body, view.state); }
  }));

  async function load() {
    stop();
    clear(body).append(Skeleton(6));
    const url = st.uploadId
      ? `/api/sim/state?upload_id=${enc(st.uploadId)}&distribution=${enc(view.dist)}${view.scenario ? `&scenario=${enc(view.scenario)}` : ""}`
      : "/api/sim/state";                                   // no upload: the SYNTHETIC fixture
    let S;
    try { S = await getJSON(url); } catch (e) { clear(body).append(ErrorState(e)); return; }
    view.state = S;
    view.step = Math.min(view.step, S.timeline.length - 1);
    view.selected = null;
    if (view.labels === null) view.labels = S.nodes.length <= 15;
    draw(body, S);
  }
  await load();
}

function whatIfPanel(st, SC, onApplied) {
  const levers = [];
  const msg = h("div");
  const apply = h("button", { type: "submit", class: "btn primary" }, "Apply to the twin");
  const reset = h("button", { type: "button", class: "btn ghost" }, "Back to baseline");
  const f = h("form", { class: "whatif-form" },
    h("p", { class: "muted" }, "Pick one or more changes and apply them. The simulation reruns and the plant redraws; flows that changed are highlighted in the forecast steps, ",
      "with the change against the baseline as the simulation reports it. Every result is ASSUMED: a model run, not a plant measurement."),
    h("div", { class: "whatif-levers" }, SC.levers.map(lv => leverRow(lv, levers))), h("p", {}, apply, " ", reset), msg);
  f.addEventListener("submit", async e => {
    e.preventDefault(); clear(msg);
    const lv = [];
    for (const r of levers) {
      if (!r.on.checked) continue;
      const v = Number(r.val.value);
      if (r.val.value === "" || !Number.isFinite(v)) { msg.append(ErrorState({ status: 400, detail: `give a value for ${r.lever}` })); return; }
      const o = { lever: r.lever, value: v };
      for (const [k, el] of Object.entries(r.extra)) o[k] = el.value;
      lv.push(o);
    }
    if (!lv.length) { msg.append(ErrorState({ status: 400, detail: "tick at least one change and give its value" })); return; }
    apply.disabled = true; msg.append(Skeleton(1));
    try {
      const R = await postJSON("/api/sim/run", { upload_id: st.uploadId, scenario: { name: WHATIF, levers: lv, coefficients: {} } });
      clear(msg).append(h("p", { class: "note" }, `Applied: ${lv.map(x => `${x.lever.replace(/_/g, " ")} ${fmtNum(x.value)}`).join("; ")}. ${R.label}.`));
      f.closest("details").open = false;                     // fold the panel so the redrawn plant is in view
      await onApplied(R);
      document.querySelector(".twin-player")?.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (e2) { clear(msg).append(ErrorState(e2)); }
    apply.disabled = false;
  });
  reset.addEventListener("click", () => { const sel = document.getElementById("tw-scenario"); sel.value = ""; sel.dispatchEvent(new Event("change")); });
  return h("details", { class: "card whatif", open: !view.run }, h("summary", {}, h("strong", {}, "Change the factory (what-if)"),
    h("span", { class: "muted" }, " — open to change production, routes, recycling, gas use or scrap return")), f);
}

function stop() { if (view.playing) { clearInterval(view.playing); view.playing = null; } }

function draw(body, S) {
  const max = {};
  const fUnit = Object.fromEntries(S.flows.map(f => [f.id, unitOf(S, f.material)]));
  for (const t of S.timeline) for (const [fid, v] of Object.entries(t.flows)) max[fUnit[fid]] = Math.max(max[fUnit[fid]] || 0, v);
  const stockMax = {};
  for (const t of S.timeline) for (const [nid, v] of Object.entries(t.stocks || {})) stockMax[nid] = Math.max(stockMax[nid] || 0, v);
  const missing = new Set(S.missing_model_parts || S.nodes.map(n => n.model_part));

  const head = h("div", {},
    S.synthetic ? Banner("synthetic", S.data_label) : Banner("info", S.data_label),
    h("div", { class: "meta" },
      h("span", { class: `badge ${S.validated === true ? "basis-observed" : "unconfirmed"}` },
        S.validated === true ? "CHECKED AGAINST HELD-OUT PERIODS" : S.validated === undefined ? "FIXTURE (NOT A SIMULATION RUN)" : "UNVALIDATED"),
      S.scenario ? h("span", {}, `Scenario: ${S.scenario.name === WHATIF ? "what-if (Twin view)" : S.scenario.name}`, (S.scenario.levers || []).length ? " (ASSUMED)" : "") : null,
      S.version_set ? h("span", { class: "muted" }, `Version set: ${S.version_set}`) : null,
      h("span", { class: "muted" }, `${fmtNum(S.nodes.length, 0)} parts, ${fmtNum(S.flows.length, 0)} flows, ${fmtNum(S.timeline.length, 0)} steps`)));
  const stage = h("div", { class: "twin-stage" });
  const side = h("aside", { class: "twin-side", "aria-label": "Step details" });
  const slider = h("input", { type: "range", id: "tw-step", min: 0, max: S.timeline.length - 1, step: 1, value: view.step, "aria-describedby": "tw-step-label" });
  const stepLabel = h("span", { id: "tw-step-label", class: "tabnum" });
  const play = h("button", { type: "button", class: "btn primary" }, "Play");
  const layout = h("div", { class: "tabs", role: "group", "aria-label": "Layout" },
    [["site", "Steelworks layout"], ["catalogue", "Catalogue positions"]].map(([m, t]) => h("button", { type: "button", class: "btn small", "aria-pressed": String(view.layout === m),
      title: m === "site" ? "A typical integrated steelworks arrangement (illustrative), not the real plant plan" : "The catalogue's drawing hints",
      onclick: () => { view.layout = m; draw(body, S); } }, t)));
  const mode = h("div", { class: "tabs", role: "group", "aria-label": "View" },
    [["plan", "Plan view"], ["3d", "3D view"]].map(([m, t]) => h("button", { type: "button", class: "btn", "aria-pressed": String(view.mode === m),
      onclick: () => { view.mode = m; draw(body, S); } }, t)));
  const camBtns = view.mode === "plan"
    ? [h("button", { type: "button", class: "btn", onclick: () => { view.rot = (view.rot + 3) % 4; render(); } }, "Rotate left"),
       h("button", { type: "button", class: "btn", onclick: () => { view.rot = (view.rot + 1) % 4; render(); } }, "Rotate right")]
    : [h("button", { type: "button", class: "btn small", "aria-label": "Orbit left", onclick: () => { view.cam.yaw -= 20; render(); } }, "↺"),
       h("button", { type: "button", class: "btn small", "aria-label": "Orbit right", onclick: () => { view.cam.yaw += 20; render(); } }, "↻"),
       h("button", { type: "button", class: "btn small", "aria-label": "Tilt up", onclick: () => { view.cam.pitch = Math.min(80, view.cam.pitch + 8); render(); } }, "↑"),
       h("button", { type: "button", class: "btn small", "aria-label": "Tilt down", onclick: () => { view.cam.pitch = Math.max(8, view.cam.pitch - 8); render(); } }, "↓"),
       h("button", { type: "button", class: "btn small", "aria-label": "Zoom in", onclick: () => { view.cam.dist = Math.max(70, view.cam.dist - 20); render(); } }, "+"),
       h("button", { type: "button", class: "btn small", "aria-label": "Zoom out", onclick: () => { view.cam.dist = Math.min(400, view.cam.dist + 20); render(); } }, "−"),
       h("span", { class: "muted" }, "or drag the view to orbit, scroll to zoom")];
  const motion = h("input", { type: "checkbox", id: "tw-motion", checked: !matchMedia("(prefers-reduced-motion: reduce)").matches });
  const labels = h("input", { type: "checkbox", id: "tw-labels", checked: view.labels });
  const tables = h("div");
  const player = h("div", { class: "filters twin-player" }, mode, layout, play, h("label", { for: "tw-step" }, "Step", slider), stepLabel, ...camBtns,
    h("label", { for: "tw-motion", class: "muted" }, motion, " moving dots"), h("label", { for: "tw-labels", class: "muted" }, labels, " all labels"));
  clear(body).append(head, player, h("div", { class: "twin-wrap" }, stage, side), legend(), tables, extras(S, missing));

  function render() {
    const step = S.timeline[view.step];
    slider.value = view.step;
    stepLabel.textContent = `${step.period} (${step.kind || "fixture"}), step ${view.step + 1} of ${S.timeline.length}`;
    const ch = changesAt(S, step.period);
    clear(stage).append(scene(S, step, max, fUnit, stockMax, missing, ch, motion.checked, labels.checked, sel => { view.selected = sel; render(); }));
    clear(side).append(sidePanel(S, step, fUnit, missing, ch));
    clear(tables).append(stepTables(S, step, fUnit));
  }
  slider.addEventListener("input", () => { stop(); play.textContent = "Play"; view.step = Number(slider.value); render(); });
  play.addEventListener("click", () => {
    if (view.playing) { stop(); play.textContent = "Play"; return; }
    if (view.step >= S.timeline.length - 1) view.step = 0;
    play.textContent = "Pause";
    view.playing = setInterval(() => {
      if (view.step >= S.timeline.length - 1) { stop(); play.textContent = "Play"; return; }
      view.step += 1; render();
    }, 1400);
  });
  motion.addEventListener("change", render);
  labels.addEventListener("change", () => { view.labels = labels.checked; render(); });
  if (view.mode === "3d") {                                   // drag to orbit, wheel to zoom
    let drag = null;
    stage.addEventListener("pointerdown", e => { drag = { x: e.clientX, y: e.clientY, yaw: view.cam.yaw, pitch: view.cam.pitch }; stage.setPointerCapture(e.pointerId); });
    stage.addEventListener("pointermove", e => {
      if (!drag) return;
      view.cam.yaw = drag.yaw + (e.clientX - drag.x) * 0.4;
      view.cam.pitch = Math.max(8, Math.min(80, drag.pitch + (e.clientY - drag.y) * 0.3));
      render();
    });
    stage.addEventListener("pointerup", () => { drag = null; });
    stage.addEventListener("wheel", e => { e.preventDefault(); view.cam.dist = Math.max(70, Math.min(400, view.cam.dist + Math.sign(e.deltaY) * 15)); render(); }, { passive: false });
  }
  render();
}

function scene(S, step, max, fUnit, stockMax, missing, ch, motion, allLabels, onSelect) {
  const pr = makeProjector(camera());
  // every part the state has, plus the families that need data (grey); then the drawing positions of the chosen layout
  const allNodes = [...S.nodes, ...needsData(S)];
  const placed = view.layout === "site" ? siteLayout(allNodes) : allNodes;
  const parts = placed.map(n => {
    if (n.needsData) return { n, ghost: true, ...ghostShape(n) };
    const lvl = (step.stocks || {})[n.id] !== undefined && stockMax[n.id] > 0 ? Math.max(0, Math.min(1, step.stocks[n.id] / stockMax[n.id])) : null;
    return { n, ...partShape(n, lvl) };
  });
  const byId = Object.fromEntries(parts.map(p => [p.n.id, p]));
  // faces of every part, sorted far to near
  const faces = [];
  parts.forEach(p => p.faces.forEach(f => faces.push({ ...faceSvg(f, pr), part: p })));
  faces.sort((a, b) => b.depth - a.depth);
  const all = faces.flatMap(f => f.points.split(" ").map(xy => xy.split(",").map(Number)));
  const xs = all.map(p => p[0]), ys = all.map(p => p[1]);
  const x0 = Math.min(...xs) - 90, x1 = Math.max(...xs) + 90, y0 = Math.min(...ys) - 110, y1 = Math.max(...ys) + 30;
  const svg = s("svg", { viewBox: `${x0} ${y0} ${x1 - x0} ${y1 - y0}`, width: "100%", role: "img", class: `twin-svg mode-${view.mode}`,
    "aria-label": `${view.mode === "plan" ? "Plan" : "3D"} view of ${S.nodes.length} plant parts and ${S.flows.length} flows at ${step.period}. A table of the same values follows.` });
  svg.append(s("defs", {}, s("marker", { id: "tw-arrow", viewBox: "0 0 10 10", refX: 9, refY: 5, markerUnits: "userSpaceOnUse", markerWidth: 14, markerHeight: 14, orient: "auto-start-reverse" },
    s("path", { d: "M0,0L10,5L0,10z", fill: "#3c4753" }))));
  // ground: a site pad with roads
  const pad = [[-8, -8, 0], [108, -8, 0], [108, 108, 0], [-8, 108, 0]].map(pr.project);
  svg.append(s("polygon", { points: pad.map(p => `${p.x},${p.y}`).join(" "), fill: "#d9d6cf", stroke: "#c4c0b6" }));
  const gGround = s("g", { "aria-hidden": "true" });
  for (let k = 0; k <= 100; k += 25) {
    for (const [a, b] of [[[k, -8, 0], [k, 108, 0]], [[-8, k, 0], [108, k, 0]]]) {
      const p = pr.project(a), q = pr.project(b);
      gGround.append(s("line", { x1: p.x, y1: p.y, x2: q.x, y2: q.y, stroke: "#bdb8ad", "stroke-width": 6, "stroke-linecap": "round" }));
    }
  }
  svg.append(gGround);
  // alert rings on the ground
  const alertsBy = {};
  for (const a of step.alerts || []) (alertsBy[a.node] = alertsBy[a.node] || []).push(a);
  parts.forEach(p => {
    const lvl = (alertsBy[p.n.id] || []).reduce((m, a) => (a.level === "alarm" ? "alarm" : m === "alarm" ? m : a.level === "warning" ? "warning" : m), null);
    if (!lvl || lvl === "info") return;
    const ring = Array.from({ length: 24 }, (_, i) => pr.project([p.n.x + 6 * Math.cos((i / 24) * 2 * Math.PI), p.n.y + 6 * Math.sin((i / 24) * 2 * Math.PI), 0.1]));
    svg.append(s("polygon", { points: ring.map(q => `${q.x},${q.y}`).join(" "), fill: "none", stroke: lvl === "alarm" ? "#8a1c1c" : "#b7791f", "stroke-width": 3,
      "stroke-dasharray": lvl === "alarm" ? null : "8 4" }));
  });
  // buildings
  const groups = {};
  const gParts = s("g");
  faces.forEach(f => {
    const id = f.part.n.id;
    if (!groups[id]) {
      const sel = view.selected && view.selected.kind === "node" && view.selected.id === id;
      const ghost = f.part.ghost;
      const g = s("g", { class: `twin-node${sel ? " selected" : ""}${ghost ? " ghost" : ""}`, tabindex: 0, role: "button",
          "aria-label": ghost ? `${friendly(f.part.n)}: needs data, can't be simulated yet. Select for the reason.` : `${friendly(f.part.n)} (${f.part.n.type}). Select for details.` },
        s("title", {}, ghost ? `${friendly(f.part.n)}\nNeeds data: can't be simulated yet (${plainReason(f.part.n.reason)})\nNo flows or numbers are drawn for it.`
          : `${friendly(f.part.n)}\nid: ${id}\nmodel part: ${f.part.n.model_part}${missing.has(f.part.n.model_part) ? " (illustrative shape; not in plant.glb)" : ""}` +
          ((step.stocks || {})[id] !== undefined ? `\nstock: ${fmtNum(step.stocks[id])}` : "")));
      const pick = () => onSelect({ kind: "node", id });
      g.addEventListener("click", pick);
      g.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } });
      groups[id] = g;
    }
    // faces of one part stay in depth order inside its group; groups are appended in order of their nearest face
    groups[id].append(s("polygon", { points: f.points, fill: f.fill, stroke: f.part.ghost ? "#8a939c" : "#3c4753", "stroke-width": 0.6,
      "stroke-dasharray": f.part.ghost ? "3 2" : null, "stroke-linejoin": "round" }));
    gParts.append(groups[id]);                                // re-appending moves the group after nearer faces of others
  });
  svg.append(gParts);
  // flows: 3D arcs above the site
  const gFlow = s("g");
  S.flows.forEach(f => {
    const a = byId[f.from], b = byId[f.to];
    if (!a || !b) return;
    const v = step.flows[f.id] || 0, u = fUnit[f.id], ev = S.evidence[f.id];
    const pa = [a.n.x, a.n.y, a.top * 0.8], pb = [b.n.x, b.n.y, b.top * 0.8];
    const lift = Math.max(a.top, b.top) + 6 + Math.hypot(pb[0] - pa[0], pb[1] - pa[1]) * 0.12;
    const pts = Array.from({ length: 17 }, (_, i) => {
      const t = i / 16, mt = 1 - t;
      return pr.project([pa[0] * mt + pb[0] * t, pa[1] * mt + pb[1] * t, mt * mt * pa[2] + 2 * mt * t * lift + t * t * pb[2]]);
    });
    const d = "M" + pts.map(p => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join("L");
    const w = v > 0 && max[u] > 0 ? 1.5 + 9 * Math.sqrt(v / max[u]) : 1;
    const sel = view.selected && view.selected.kind === "flow" && view.selected.id === f.id;
    const c = ch.flows[f.id];
    const label = `${friendly(a.n)} to ${friendly(b.n)}: ${fmtQty(v, u)}, evidence ${ev || "not given"}` +
      (c ? `; change against the baseline ${fmtInterval(c.difference.median, c.difference.lo, c.difference.hi, c.unit)} (ASSUMED)` : "");
    if (c) gFlow.append(s("path", { d, fill: "none", stroke: "#f2a900", "stroke-width": w + 8, "stroke-opacity": 0.55, "pointer-events": "none" }));
    const p = s("path", { d, fill: "none", stroke: v > 0 ? (EV_COLOR[ev] || "#4f5d6b") : "#9aa5b1", "stroke-width": sel ? w + 3 : w, "stroke-opacity": 0.85,
      "stroke-dasharray": ev === "ASSUMED" ? "9 5" : null, "marker-end": "url(#tw-arrow)", class: "twin-flow", tabindex: 0, role: "button", "aria-label": label },
      s("title", {}, label));
    const pick = () => onSelect({ kind: "flow", id: f.id });
    p.addEventListener("click", pick);
    p.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } });
    gFlow.append(p);
    if (motion && v > 0) gFlow.append(s("circle", { r: 3, fill: "#ffffff", stroke: EV_COLOR[ev] || "#4f5d6b", "pointer-events": "none" },
      s("animateMotion", { dur: "2.4s", repeatCount: "indefinite", path: d })));
    if (c) {
      const m = pts[8];
      gFlow.append(s("text", { x: m.x, y: m.y - 8, "text-anchor": "middle", class: "twin-change" },
        `${c.difference.median > 0 ? "+" : ""}${fmtQty(c.difference.median, c.unit)}`));
    }
  });
  svg.append(gFlow);
  // labels
  const gLab = s("g");
  parts.forEach(p => {
    const sel = view.selected && view.selected.kind === "node" && view.selected.id === p.n.id;
    const c = ch.nodes[p.n.id];
    if (!allLabels && !sel && !c && p.n.type !== "process") return;
    const q = pr.project([p.n.x, p.n.y, p.top + 1.5]);
    const name = p.ghost ? `Needs data: ${friendly(p.n)}` : friendly(p.n);
    gLab.append(s("text", { x: q.x, y: q.y - 4, "text-anchor": "middle", class: `twin-label${p.ghost ? " ghost" : ""}` }, name.length > 30 ? name.slice(0, 29) + "…" : name, s("title", {}, name)));
    if (c) gLab.append(s("text", { x: q.x, y: q.y - 20, "text-anchor": "middle", class: "twin-change" },
      `generated ${c.difference.median > 0 ? "+" : ""}${fmtQty(c.difference.median, c.unit)}`));
  });
  svg.append(gLab);
  return svg;
}

function sidePanel(S, step, fUnit, missing, ch) {
  const out = h("div", {});
  // h() drops null children; DOM append() would print them as "null", so every append below goes through h()
  const add = (...kids) => out.append(h("div", {}, ...kids));
  add(h("h3", {}, step.period), h("p", { class: "muted" }, `Kind: ${step.kind || "fixture step"}`),
    step.kind === "forecast" ? h("p", { class: "note" }, "Forecast step: these values are model output (ASSUMED). The evidence badges describe the records each flow is built from, not this forecast.") : null);
  if (view.run) {
    add(h("h4", {}, `Changes against the baseline this step (${ch.rows.length})`),
      ch.rows.length ? h("ul", { class: "twin-alerts" }, ch.rows.slice(0, 12).map(d => h("li", {},
        `${streamName(d.stream)}, ${d.quantity.replace(/^flow to (.+)$/, (m, r) => `to ${nodeName(r, r)}`)}: `,
        h("strong", {}, fmtInterval(d.difference.median, d.difference.lo, d.difference.hi, d.unit)))))
        : h("p", { class: "muted" }, step.kind === "forecast" ? "No change in this step." : "Scenarios change the forecast steps only; play or slide to a forecast step."),
      h("p", { class: "muted" }, "From the simulation run: differences against the baseline with the same random draws, median (5th to 95th percentile). ASSUMED."));
  }
  const al = step.alerts || [];
  add(h("h4", {}, `Alerts this step (${al.length})`),
    al.length ? h("ul", { class: "twin-alerts" }, al.slice(0, 12).map(a => h("li", { class: `al-${a.level}` }, h("strong", {}, a.level.toUpperCase()), ` ${a.message}`)))
      : h("p", { class: "muted" }, "None."), al.length > 12 ? h("p", { class: "muted" }, `${al.length - 12} more in the table below.`) : null);
  const selected = view.selected;
  if (!selected) { add(h("p", { class: "muted" }, "Select a part or a flow in the drawing (or press Tab to reach them) for its values.")); return out; }
  if (selected.kind === "node" && String(selected.id).startsWith("needs:")) {
    const n = needsData(S).find(x => x.id === selected.id);
    add(h("h4", {}, n ? n.label : selected.id), h("p", {}, h("strong", {}, "Needs data. "), `It can't be simulated yet: ${plainReason(n && n.reason)}.`),
      h("p", { class: "muted" }, "The part is drawn grey at its catalogue position so the plant has no gaps. No flow, stock or number is shown for it, because nothing was simulated."));
    return out;
  }
  if (selected.kind === "node") {
    const n = S.nodes.find(x => x.id === selected.id);
    const ins = S.flows.filter(f => f.to === n.id), outs = S.flows.filter(f => f.from === n.id);
    const fl = f => h("li", {}, `${friendly(S.nodes.find(x => x.id === (f.from === n.id ? f.to : f.from)) || { id: "", label: "?" })}: ${fmtQty(step.flows[f.id], fUnit[f.id])} `, Badge(S.evidence[f.id]));
    add(h("h4", { title: n.id }, friendly(n)), kv([["Type", n.type], ["Model part", h("code", {}, n.model_part)],
      ["Shape", missing.has(n.model_part) ? "illustrative, by part type (no plant.glb yet)" : "from plant.glb"],
      (step.stocks || {})[n.id] !== undefined ? ["Stock this step", fmtNum(step.stocks[n.id])] : null]),
      outs.length ? [h("h4", {}, "Flows out"), h("ul", {}, outs.map(fl))] : null, ins.length ? [h("h4", {}, "Flows in"), h("ul", {}, ins.map(fl))] : null);
  } else {
    const f = S.flows.find(x => x.id === selected.id);
    const iv = step.intervals && step.intervals[f.id];
    const c = ch.flows[f.id];
    add(h("h4", { title: f.id }, `${friendly(S.nodes.find(x => x.id === f.from))} → ${friendly(S.nodes.find(x => x.id === f.to))}`),
      kv([["Material", streamName(f.material)], ["This step", fmtQty(step.flows[f.id], fUnit[f.id])],
        iv ? ["Forecast interval", fmtInterval(iv.median, iv.lo, iv.hi, fUnit[f.id])] : null,
        c ? ["Change against the baseline", fmtInterval(c.difference.median, c.difference.lo, c.difference.hi, c.unit)] : null,
        ["Evidence", Badge(S.evidence[f.id])]]));
  }
  return out;
}

function stepTables(S, step, fUnit) {
  const name = id => friendly(S.nodes.find(n => n.id === id) || { id, label: id });
  const rows = S.flows.map(f => ({ ...f, fromN: name(f.from), toN: name(f.to), v: step.flows[f.id], iv: step.intervals && step.intervals[f.id], ev: S.evidence[f.id] }));
  const stocks = Object.entries(step.stocks || {}).map(([id, v]) => ({ id, n: name(id), v }));
  return h("details", { class: "card" }, h("summary", {}, `Table of this step: ${rows.length} flows, ${stocks.length} stocks, ${(step.alerts || []).length} alerts`),
    DataTable([{ key: "fromN", label: "From" }, { key: "toN", label: "To" },
      { key: "v", label: "Quantity", num: true, render: r => fmtQty(r.v, fUnit[r.id]) },
      { key: "iv", label: "Forecast interval", render: r => r.iv ? fmtInterval(r.iv.median, r.iv.lo, r.iv.hi, fUnit[r.id]) : "—" },
      { key: "ev", label: "Evidence", render: r => Badge(r.ev) }], rows, { caption: `Flows at ${step.period}` }),
    DataTable([{ key: "n", label: "Stock" }, { key: "v", label: "Level", num: true, render: r => fmtNum(r.v) }], stocks, { caption: "Stocks (opening stock unknown; see the notes)", empty: "No stocks in this state." }),
    DataTable([{ key: "level", label: "Level" }, { key: "node", label: "Part", render: r => name(r.node) }, { key: "message", label: "Message" }], step.alerts || [],
      { caption: "Alerts", empty: "No alerts this step." }));
}

function legend() {
  return h("div", { class: "legend" }, "Flows: ",
    h("span", {}, Badge("OBSERVED"), " green"), h("span", {}, Badge("DERIVED"), " blue"), h("span", {}, Badge("ASSUMED"), " orange, dashed"),
    h("span", {}, "grey = zero this step; width shows the quantity within each unit; yellow glow and +/- label = changed by the what-if"),
    h("span", {}, "Heaps grow with the stock level (relative to the part's own highest level)"), h("span", {}, "Ground rings: amber dashed = warning, red = alarm"),
    h("span", { class: "muted" }, "Shapes are illustrative by part type. The steelworks layout is a typical integrated-plant arrangement along the process route, not the real plant plan; “Catalogue positions” shows the catalogue's drawing hints."));
}

// Families the simulation lists as needing data (family-level entries of not_modelled) that have no part in the state:
// drawn grey at their catalogue position, with no flow and no number. Positions come from GET /api/platform/catalogue.
function needsData(S) {
  if (!view.cat) return [];
  const have = new Set(S.nodes.map(n => String(n.id).replace(/^src:/, "").split(":")[0]));
  return (S.not_modelled || []).filter(e => e.family && !e.stream && !have.has(e.family)).map(e => {
    const f = view.cat.families.find(x => x.id === e.family);
    if (!f || !f.viz) return null;
    return { id: `needs:${e.family}`, label: f.name, type: "process", model_part: f.viz.model_part, x: f.viz.x, y: f.viz.y, z: f.viz.z,
             reason: e.reason, needsData: true };
  }).filter(Boolean);
}

function extras(S, missing) {
  return h("div", {},
    (S.notes || []).length ? Card("Notes from the simulation", h("ul", {}, S.notes.map(n => h("li", {}, n)))) : null,
    (S.not_modelled || []).length ? h("details", { class: "card" }, h("summary", {}, `Needs data (${S.not_modelled.length})${needsData(S).length ? ": families shown as grey parts" : ""}`),
      h("ul", {}, S.not_modelled.map(n => h("li", {}, `${streamName(n.stream || n.family || "")} can't be simulated yet: ${plainReason(n.reason)}`)))) : null,
    h("details", { class: "card" }, h("summary", {}, `Parts not in the 3D model yet (${missing.size}): drawn as illustrative shapes`),
      h("p", { class: "muted" }, "The team's Blender model (app/static/twin/models/plant.glb) does not exist yet. Each part below is drawn as a simple shape for its type at its catalogue position."),
      h("ul", { class: "cols" }, [...missing].sort().map(m => h("li", {}, m)))));
}
