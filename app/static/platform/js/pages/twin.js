// Twin view: a viewer of GET /api/sim/state, the simulation-based digital model prototype (no live plant link).
// It computes nothing: flows, stocks, alerts and evidence all come from the state. Drawing sizes (line width, fill
// height) are scaled to the largest value of the same unit in the state. Every part is a labelled generic box at its
// x, y, z (the contract's fallback while plant.glb does not exist). Rules: app/static/twin/README.md.
import { getJSON, enc } from "../api.js";
import { h, clear, Badge, Banner, Card, DataTable, ErrorState, Skeleton, kv } from "../components.js";
import { fmtNum, fmtQty, fmtInterval } from "../format.js";
import { loadNames, streamName, nodeName } from "../names.js";

const NS = "http://www.w3.org/2000/svg";
const EV_COLOR = { OBSERVED: "#1d5c2e", DERIVED: "#2e3a7a", ASSUMED: "#a2531a" };
const HEIGHT = { process: 8, route: 4.5, storage: 4.5 };   // drawing only: by node type, never by data
const BOX = 5, K = 6.2;
const view = { rot: 0, step: 0, playing: null, selected: null, dist: "normal", scenario: null };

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

// rotate (x, y) about the grid centre in 90-degree steps, then project isometrically
function rot(x, y) {
  let dx = x - 50, dy = y - 50;
  for (let i = 0; i < view.rot; i++) [dx, dy] = [dy, -dx];
  return [dx, dy];
}
const P = (rx, ry, z) => [(rx - ry) * 0.866 * K, (rx + ry) * 0.5 * K - z * K * 0.9];

function unitOf(state, material) { return state.units[`stream:${material}`] || state.units.flows || "unit not given"; }

export async function renderTwin(main, st, arg) {
  view.scenario = arg ? decodeURIComponent(arg) : view.scenario;
  main.append(h("h1", {}, "Twin view"),
    h("p", { class: "lead" }, "Simulation-based digital model prototype (no live plant link). It replays the simulation state; it does not watch the plant."));
  const controls = h("div", { class: "filters twin-controls" });
  const body = h("div", {}, Skeleton(6));
  main.append(controls, body);
  await loadNames();
  let scenarios = [];
  if (st.uploadId) {
    try { scenarios = (await getJSON(`/api/sim/scenarios?upload_id=${enc(st.uploadId)}`)).scenarios.map(x => x.name); }
    catch (e) { clear(body).append(ErrorState(e)); return; }
  }
  if (!scenarios.includes(view.scenario)) view.scenario = null;
  const sc = h("select", { id: "tw-scenario", disabled: !st.uploadId },
    st.uploadId ? scenarios.map(n => h("option", { value: n === "baseline" ? "" : n, selected: (view.scenario || "") === (n === "baseline" ? "" : n) }, n))
      : h("option", {}, "fixture (no upload chosen)"));
  const di = h("select", { id: "tw-dist", disabled: !st.uploadId }, ["normal", "lognormal"].map(d => h("option", { value: d, selected: view.dist === d }, d)));
  sc.addEventListener("change", () => { view.scenario = sc.value || null; view.step = 0; load(); });
  di.addEventListener("change", () => { view.dist = di.value; load(); });
  controls.append(h("label", { for: "tw-scenario" }, "Scenario", sc), h("label", { for: "tw-dist" }, "Share distribution", di),
    h("span", { class: "muted" }, st.uploadId ? "Saved scenarios come from the Scenario lab." : "Choose an upload in the top bar to view its simulation; until then the SYNTHETIC fixture is shown."));

  async function load() {
    stop();
    clear(body).append(Skeleton(6));
    const url = st.uploadId
      ? `/api/sim/state?upload_id=${enc(st.uploadId)}&distribution=${enc(view.dist)}${view.scenario ? `&scenario=${enc(view.scenario)}` : ""}`
      : "/api/sim/state";                                   // no upload: the SYNTHETIC fixture
    let S;
    try { S = await getJSON(url); } catch (e) { clear(body).append(ErrorState(e)); return; }
    view.step = Math.min(view.step, S.timeline.length - 1);
    view.selected = null;
    draw(body, S);
  }
  await load();
}

function stop() { if (view.playing) { clearInterval(view.playing); view.playing = null; } }

function draw(body, S) {
  const max = {};                                       // drawing scale per unit (largest value in the state)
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
      S.scenario ? h("span", {}, `Scenario: ${S.scenario.name}`, (S.scenario.levers || []).length ? " (ASSUMED)" : "") : null,
      S.version_set ? h("span", { class: "muted" }, `Version set: ${S.version_set}`) : null,
      h("span", { class: "muted" }, `${fmtNum(S.nodes.length, 0)} parts, ${fmtNum(S.flows.length, 0)} flows, ${fmtNum(S.timeline.length, 0)} steps`)));
  const stage = h("div", { class: "twin-stage" });
  const side = h("aside", { class: "twin-side", "aria-label": "Step details" });
  const slider = h("input", { type: "range", id: "tw-step", min: 0, max: S.timeline.length - 1, step: 1, value: view.step, "aria-describedby": "tw-step-label" });
  const stepLabel = h("span", { id: "tw-step-label", class: "tabnum" });
  const play = h("button", { type: "button", class: "btn primary" }, "Play");
  const rotL = h("button", { type: "button", class: "btn", "aria-label": "Rotate view left" }, "Rotate left");
  const rotR = h("button", { type: "button", class: "btn", "aria-label": "Rotate view right" }, "Rotate right");
  const tables = h("div");
  const player = h("div", { class: "filters twin-player" }, play, h("label", { for: "tw-step" }, "Step", slider), stepLabel, rotL, rotR,
    h("label", { class: "muted" }, h("input", { type: "checkbox", id: "tw-motion", checked: !matchMedia("(prefers-reduced-motion: reduce)").matches }), " moving dots"));
  clear(body).append(head, player, h("div", { class: "twin-wrap" }, stage, side), legend(), tables, extras(S, missing));

  const render = () => {
    const step = S.timeline[view.step];
    slider.value = view.step;
    stepLabel.textContent = `${step.period} (${step.kind || "fixture"}), step ${view.step + 1} of ${S.timeline.length}`;
    clear(stage).append(scene(S, step, max, fUnit, stockMax, missing, sel => { view.selected = sel; render(); }));
    clear(side).append(sidePanel(S, step, fUnit, missing));
    clear(tables).append(stepTables(S, step, fUnit));
  };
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
  rotL.addEventListener("click", () => { view.rot = (view.rot + 3) % 4; render(); });
  rotR.addEventListener("click", () => { view.rot = (view.rot + 1) % 4; render(); });
  player.querySelector("#tw-motion").addEventListener("change", render);
  render();
}

function scene(S, step, max, fUnit, stockMax, missing, onSelect) {
  const motion = document.getElementById("tw-motion") ? document.getElementById("tw-motion").checked : false;
  const nodes = S.nodes.map(n => {
    const [rx, ry] = rot(n.x, n.y);
    return { n, rx, ry, z: n.z, hgt: HEIGHT[n.type] || 4.5 };
  });
  const byId = Object.fromEntries(nodes.map(o => [o.n.id, o]));
  const pts = nodes.flatMap(o => [P(o.rx - BOX, o.ry - BOX, o.z), P(o.rx + BOX, o.ry + BOX, o.z), P(o.rx, o.ry, o.z + o.hgt + 6)]);
  const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
  const x0 = Math.min(...xs) - 120, x1 = Math.max(...xs) + 120, y0 = Math.min(...ys) - 80, y1 = Math.max(...ys) + 40;
  const svg = s("svg", { viewBox: `${x0} ${y0} ${x1 - x0} ${y1 - y0}`, width: "100%", role: "img", class: "twin-svg",
    "aria-label": `Isometric view of ${S.nodes.length} plant parts and ${S.flows.length} flows at ${step.period}. A table of the same values follows.` });
  svg.append(s("defs", {}, s("marker", { id: "tw-arrow", viewBox: "0 0 10 10", refX: 9, refY: 5, markerUnits: "userSpaceOnUse", markerWidth: 14, markerHeight: 14, orient: "auto-start-reverse" },
    s("path", { d: "M0,0L10,5L0,10z", fill: "#4f5d6b" }))));
  // ground grid
  const g0 = s("g", { "aria-hidden": "true" });
  for (let k = -50; k <= 50; k += 25) {
    const a = P(k, -50, 0), b = P(k, 50, 0), c = P(-50, k, 0), d = P(50, k, 0);
    g0.append(s("line", { x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: "#d5dde5" }), s("line", { x1: c[0], y1: c[1], x2: d[0], y2: d[1], stroke: "#d5dde5" }));
  }
  svg.append(g0);
  // boxes, far to near
  const gBox = s("g"), gFlow = s("g"), gLab = s("g");
  const alertsBy = {};
  for (const a of step.alerts || []) (alertsBy[a.node] = alertsBy[a.node] || []).push(a);
  nodes.slice().sort((a, b) => (a.rx + a.ry) - (b.rx + b.ry)).forEach(o => {
    const { rx, ry, z, hgt } = o;
    const c = (dx, dy, dz) => P(rx + dx, ry + dy, z + dz).join(",");
    const top = [c(-BOX, -BOX, hgt), c(BOX, -BOX, hgt), c(BOX, BOX, hgt), c(-BOX, BOX, hgt)].join(" ");
    const right = [c(BOX, -BOX, 0), c(BOX, BOX, 0), c(BOX, BOX, hgt), c(BOX, -BOX, hgt)].join(" ");
    const left = [c(-BOX, BOX, 0), c(BOX, BOX, 0), c(BOX, BOX, hgt), c(-BOX, BOX, hgt)].join(" ");
    const base = { process: ["#1f5f99", "#174a77", "#2a73b5"], route: ["#4f5d6b", "#3c4753", "#66768a"], storage: ["#7a6a3a", "#5f522c", "#94834c"] }[o.n.type] || ["#4f5d6b", "#3c4753", "#66768a"];
    const sel = view.selected && view.selected.kind === "node" && view.selected.id === o.n.id;
    const lvl = (alertsBy[o.n.id] || []).reduce((m, a) => (a.level === "alarm" ? "alarm" : m === "alarm" ? m : a.level === "warning" ? "warning" : m), null);
    const g = s("g", { class: "twin-node", tabindex: 0, role: "button",
      "aria-label": `${friendly(o.n)} (${o.n.type})${lvl ? `, ${lvl}` : ""}. Select for details.` });
    if (lvl && lvl !== "info") {
      const [ex, ey] = P(rx, ry, z);
      g.append(s("ellipse", { cx: ex, cy: ey, rx: BOX * K * 1.7, ry: BOX * K * 0.85, fill: "none", stroke: lvl === "alarm" ? "#8a1c1c" : "#b7791f", "stroke-width": 3, "stroke-dasharray": lvl === "alarm" ? null : "6 3" }));
    }
    g.append(s("polygon", { points: left, fill: base[1] }), s("polygon", { points: right, fill: base[0] }), s("polygon", { points: top, fill: base[2] }));
    const stock = (step.stocks || {})[o.n.id];
    if (stock !== undefined && stockMax[o.n.id] > 0) {             // fill level on the front face (drawing scale only)
      const f = Math.max(0, Math.min(1, stock / stockMax[o.n.id])) * hgt;
      g.append(s("polygon", { points: [c(-BOX, BOX, 0), c(BOX, BOX, 0), c(BOX, BOX, f), c(-BOX, BOX, f)].join(" "), fill: "#e0b84c", "fill-opacity": 0.9 }));
    }
    if (sel) g.append(s("polygon", { points: top, fill: "none", stroke: "#f2a900", "stroke-width": 3 }));
    g.append(s("title", {}, `${friendly(o.n)}\nid: ${o.n.id}\nmodel part: ${o.n.model_part}${missing.has(o.n.model_part) ? " (not in plant.glb: generic box)" : ""}` +
      (stock !== undefined ? `\nstock: ${fmtNum(stock)}` : "")));
    const pick = () => onSelect({ kind: "node", id: o.n.id });
    g.addEventListener("click", pick);
    g.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } });
    gBox.append(g);
    const [lx, ly] = P(rx, ry, z + hgt);
    const name = friendly(o.n);
    gLab.append(s("text", { x: lx, y: ly - 8, "text-anchor": "middle", class: "twin-label" }, name.length > 26 ? name.slice(0, 25) + "…" : name,
      s("title", {}, name)));
  });
  // flows above the boxes
  S.flows.forEach(f => {
    const a = byId[f.from], b = byId[f.to];
    if (!a || !b) return;
    const v = step.flows[f.id] || 0, u = fUnit[f.id], ev = S.evidence[f.id];
    const [ax, ay] = P(a.rx, a.ry, a.z + a.hgt), [bx, by] = P(b.rx, b.ry, b.z + b.hgt);
    const mx = (ax + bx) / 2, my = Math.min(ay, by) - 40 - Math.hypot(bx - ax, by - ay) * 0.12;
    const d = `M${ax},${ay}Q${mx},${my} ${bx},${by}`;
    const w = v > 0 && max[u] > 0 ? 1.5 + 9 * Math.sqrt(v / max[u]) : 1;
    const sel = view.selected && view.selected.kind === "flow" && view.selected.id === f.id;
    const label = `${friendly(a.n)} to ${friendly(b.n)}: ${fmtQty(v, u)}, evidence ${ev || "not given"}`;
    const p = s("path", { d, fill: "none", stroke: v > 0 ? (EV_COLOR[ev] || "#4f5d6b") : "#b6c2cf", "stroke-width": sel ? w + 3 : w, "stroke-opacity": 0.75,
      "stroke-dasharray": ev === "ASSUMED" ? "9 5" : null, "marker-end": "url(#tw-arrow)", class: "twin-flow", tabindex: 0, role: "button", "aria-label": label },
      s("title", {}, label));
    const pick = () => onSelect({ kind: "flow", id: f.id });
    p.addEventListener("click", pick);
    p.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } });
    gFlow.append(p);
    if (motion && v > 0) gFlow.append(s("circle", { r: 3, fill: "#ffffff", stroke: EV_COLOR[ev] || "#4f5d6b", "pointer-events": "none" },
      s("animateMotion", { dur: "2.4s", repeatCount: "indefinite", path: d })));
  });
  svg.append(gBox, gFlow, gLab);
  return svg;
}

function sidePanel(S, step, fUnit, missing) {
  const out = h("div", {});
  // h() drops null children; DOM append() would print them as "null", so every append below goes through h()
  const add = (...kids) => out.append(h("div", {}, ...kids));
  add(h("h3", {}, step.period), h("p", { class: "muted" }, `Kind: ${step.kind || "fixture step"}`),
    step.kind === "forecast" ? h("p", { class: "note" }, "Forecast step: these values are model output (ASSUMED). The evidence badges describe the records each flow is built from, not this forecast.") : null);
  const al = step.alerts || [];
  add(h("h4", {}, `Alerts this step (${al.length})`),
    al.length ? h("ul", { class: "twin-alerts" }, al.slice(0, 12).map(a => h("li", { class: `al-${a.level}` }, h("strong", {}, a.level.toUpperCase()), ` ${a.message}`)))
      : h("p", { class: "muted" }, "None."), al.length > 12 ? h("p", { class: "muted" }, `${al.length - 12} more in the table below.`) : null);
  const selected = view.selected;
  if (!selected) { add(h("p", { class: "muted" }, "Select a part or a flow in the drawing (or press Tab to reach them) for its values.")); return out; }
  if (selected.kind === "node") {
    const n = S.nodes.find(x => x.id === selected.id);
    const ins = S.flows.filter(f => f.to === n.id), outs = S.flows.filter(f => f.from === n.id);
    const fl = f => h("li", {}, `${friendly(S.nodes.find(x => x.id === (f.from === n.id ? f.to : f.from)) || { id: "", label: "?" })}: ${fmtQty(step.flows[f.id], fUnit[f.id])} `, Badge(S.evidence[f.id]));
    add(h("h4", { title: n.id }, friendly(n)), kv([["Type", n.type], ["Model part", h("code", {}, n.model_part)],
      ["In the 3D model", missing.has(n.model_part) ? "no: drawn as a generic box" : "yes"],
      (step.stocks || {})[n.id] !== undefined ? ["Stock this step", fmtNum(step.stocks[n.id])] : null]),
      outs.length ? [h("h4", {}, "Flows out"), h("ul", {}, outs.map(fl))] : null, ins.length ? [h("h4", {}, "Flows in"), h("ul", {}, ins.map(fl))] : null);
  } else {
    const f = S.flows.find(x => x.id === selected.id);
    const iv = step.intervals && step.intervals[f.id];
    add(h("h4", { title: f.id }, `${friendly(S.nodes.find(x => x.id === f.from))} → ${friendly(S.nodes.find(x => x.id === f.to))}`),
      kv([["Material", streamName(f.material)], ["This step", fmtQty(step.flows[f.id], fUnit[f.id])],
        iv ? ["Forecast interval", fmtInterval(iv.median, iv.lo, iv.hi, fUnit[f.id])] : null, ["Evidence", Badge(S.evidence[f.id])]]));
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
    h("span", {}, "grey = zero this step; width shows the quantity within each unit"),
    h("span", {}, "Boxes: blue = process, grey = route, brown = storage (yellow fill = stock level relative to its own highest level)"),
    h("span", {}, "Rings: amber dashed = warning, red = alarm"));
}

function extras(S, missing) {
  return h("div", {},
    (S.notes || []).length ? Card("Notes from the simulation", h("ul", {}, S.notes.map(n => h("li", {}, n)))) : null,
    (S.not_modelled || []).length ? h("details", { class: "card" }, h("summary", {}, `Not modelled (${S.not_modelled.length})`),
      h("ul", {}, S.not_modelled.map(n => h("li", {}, `${streamName(n.stream || n.family || "")}: ${n.reason || "no reason given"}`)))) : null,
    h("details", { class: "card" }, h("summary", {}, `Parts not in the 3D model yet (${missing.size}): drawn as generic boxes`),
      h("p", { class: "muted" }, "The team's Blender model (app/static/twin/models/plant.glb) does not exist yet. Each part below is drawn as a labelled box at its catalogue position."),
      h("ul", { class: "cols" }, [...missing].sort().map(m => h("li", {}, m)))));
}
