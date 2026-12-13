"use strict";
/* CircuLoop dashboard. Sections:  helpers | charts | pieces | views | interactions | chat | start */

/* ------------------------------------------------------------------ helpers */
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const num = (n, d = 1) => Number(n).toLocaleString("en-US", {minimumFractionDigits: d, maximumFractionDigits: d});
const int = n => Number(n).toLocaleString("en-US");
const C = {ink:"#141211", peach:"#F7B08A", peach2:"#EE956A", peach3:"#FBD3BC", peach4:"#FDE9DC", alert:"#D4411E", line:"#EBCDBB", muted:"#7a6a61", card:"#FFF8F3"};
const NAMES = {lag1:"Usage 15 min ago", lag4:"Usage 1 hour ago", lag96:"Usage same time yesterday", roll4:"Average of last hour",
               hour:"Time of day", dow:"Day of week", weekend:"Weekend"};

const ICON = {
  overview:'<path d="M4 4h7v7H4zM13 4h7v4h-7zM13 11h7v9h-7zM4 14h7v6H4z"/>',
  flow:'<circle cx="5" cy="6" r="2.2"/><circle cx="19" cy="6" r="2.2"/><circle cx="12" cy="18" r="2.2"/><path d="M7.2 6h9.6M6.4 7.8l4.4 8.4M17.6 7.8l-4.4 8.4"/>',
  bf:'<path d="M7 20V9l2-5h6l2 5v11zM7 13h10"/>',
  bof:'<path d="M6 9h12l-1.5 11h-9zM9 9V4h6v5"/>',
  energy:'<path d="M13 3L5 13h6l-1 8 8-10h-6z"/>',
  lab:'<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
  decisions:'<path d="M5 12.5l4 4 10-10"/>',
  records:'<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3"/>',
  consistency:'<path d="M12 4v16M5 8h14M5 8l-2.5 6h5zM19 8l-2.5 6h5zM8 20h8"/>',
  simval:'<path d="M4 20V4M4 20h16M7 15l4-5 3 3 5-7"/>',
};
const NAV = [["overview","Overview"],["flow","Circular flow"],["bf","Blast furnace"],["bof","LD converter"],
             ["energy","Plant energy"],["lab","Scenario lab"],["decisions","Decisions"],["consistency","Record consistency"],["simval","Simulation validation"],["records","Records & sources"]];
const TITLES = {
  overview:["Plant overview","How the plant is running and where its by-products are going."],
  flow:["Circular flow","Follow material through the plant and see where it loops back. Select any stage."],
  bf:["Blast furnace","Iron making and BF slag."],
  bof:["LD converter","Steel making and LD slag."],
  energy:["Plant energy","Electricity use, the forecast and the reason behind it."],
  lab:["Scenario lab","Change an assumption and see how the circularity figures respond."],
  decisions:["Decisions","Recommended actions and what has been decided."],
  consistency:["Record consistency","Do the slag records add up, year by year and statement by statement?"],
  simval:["Simulation validation","How well the simulation-based digital model prototype predicts years it was not fitted on."],
  records:["Records & sources","Where every number comes from."],
};

const S = {view:"overview", idx:1000, max:0, playing:true, timer:null, busy:false, ov:null, exp:null, ser:null, hourly:null,
           flow:null, graph:null, cache:{}, decisions:{}, log:[], flowSel:"ldslag", lab:{sid:"bof", gen:0, buy:0, rec:0}, chat:[], lastView:null,
           cons:null, consSel:null, lin:{}, simval:null};
const ACTS = {};   // action id -> action

async function api(path, body) {
  const r = await fetch(path, body ? {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)} : undefined);
  if (!r.ok) throw new Error(path + " returned " + r.status);
  return r.json();
}
function fail(e) { $("view").innerHTML = `<div class="err"><b>Could not load data.</b><br>${esc(e.message)}<br>Is the server running and the model trained?</div>`; }
const tag = t => `<span class="tag ${esc(t)}">${esc(t)}</span>`;

/* ------------------------------------------------------------------- charts */
function donut(parts, opt) {
  const size = opt.size || 168, sw = opt.stroke || 24, r = (size - sw) / 2, cx = size / 2, circ = 2 * Math.PI * r;
  const total = parts.reduce((a, p) => a + p.v, 0) || 1;
  let acc = 0, segs = "";
  parts.filter(p => p.v > 0).forEach(p => {
    const len = Math.max(p.v / total * circ - 2, 0.5);
    segs += `<circle cx="${cx}" cy="${cx}" r="${r}" fill="none" stroke="${p.c}" stroke-width="${sw}" stroke-dasharray="${len} ${circ - len}" stroke-dashoffset="${-acc}" transform="rotate(-90 ${cx} ${cx})"><title>${esc(p.k)}: ${int(p.v)} t</title></circle>`;
    acc += p.v / total * circ;
  });
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" role="img" aria-label="${esc(opt.label || "Donut chart")}">
    <circle cx="${cx}" cy="${cx}" r="${r}" fill="none" stroke="${C.peach4}" stroke-width="${sw}"/>${segs}
    <text x="${cx}" y="${cx + 4}" text-anchor="middle" class="dtxt" ${opt.warn ? `style="fill:${C.alert}"` : ""}>${esc(opt.big)}</text>
    <text x="${cx}" y="${cx + 22}" text-anchor="middle" class="dsub">${esc(opt.small || "")}</text></svg>`;
}
function legend(parts, total) {
  return `<div class="legend">` + parts.filter(p => p.v > 0).map(p =>
    `<div><i style="background:${p.c}"></i>${esc(p.k)}<b>${int(p.v)} t</b><span class="p">${num(100 * p.v / total, 1)}%</span></div>`).join("") + `</div>`;
}
function streamParts(s) {
  const parts = [{k:"Sold / dispatched", v:s.sold_t, c:C.ink}, {k:"Recycled in plant", v:s.recycled_t, c:C.peach2}];
  if (s.gap_a > 0) parts.push({k:"No recorded use", v:s.gap_a, c:C.alert});
  return parts;
}
function streamDonut(s, size) {
  const parts = streamParts(s), over = s.diversion_pct > 100;
  return `<div class="donutwrap">${donut(parts, {size, big:num(s.diversion_pct, 1) + "%", small:"diverted", warn:over, label:s.name + " routing"})}
    <div style="flex:1;min-width:170px">${legend(parts, Math.max(s.generated_t, s.recycled_t + s.sold_t))}
    ${over ? `<p class="small" style="color:${C.alert};margin-top:8px">Recorded uses exceed generated tonnes by ${int(s.excess_t)} t.</p>` : ""}</div></div>`;
}
function ring(pct, over) {
  const r = 15, c = 2 * Math.PI * r, f = Math.min(pct, 100) / 100 * c;
  return `<svg width="40" height="40" viewBox="0 0 40 40" aria-hidden="true"><circle cx="20" cy="20" r="${r}" fill="none" stroke="#322c29" stroke-width="5"/>
    <circle cx="20" cy="20" r="${r}" fill="none" stroke="${over ? C.alert : C.peach}" stroke-width="5" stroke-linecap="round" stroke-dasharray="${f} ${c - f}" transform="rotate(-90 20 20)"/></svg>`;
}
function gauge(e, peak) {
  const cx = 110, cy = 104, r = 84, P = Math.PI;
  const pt = v => { const f = Math.min(Math.max(v / peak, 0), 1); return [cx - r * Math.cos(P * f), cy - r * Math.sin(P * f)]; };
  const arc = v => { const [x, y] = pt(v); return `M${cx - r},${cy} A${r},${r} 0 0 1 ${x.toFixed(1)},${y.toFixed(1)}`; };
  const [bx, by] = pt(e.baseline_kwh), [ax, ay] = pt(e.actual_kwh), f = Math.min(e.baseline_kwh / peak, 1);
  const tick = `<line x1="${cx - (r - 12) * Math.cos(P * f)}" y1="${cy - (r - 12) * Math.sin(P * f)}" x2="${cx - (r + 12) * Math.cos(P * f)}" y2="${cy - (r + 12) * Math.sin(P * f)}" stroke="${C.alert}" stroke-width="3"/>`;
  return `<svg width="220" height="132" viewBox="0 0 220 132" role="img" aria-label="Forecast against peak load">
    <path d="M${cx - r},${cy} A${r},${r} 0 0 1 ${cx + r},${cy}" fill="none" stroke="${C.peach4}" stroke-width="20" stroke-linecap="round"/>
    <path d="${arc(e.predicted_kwh)}" fill="none" stroke="${C.ink}" stroke-width="20" stroke-linecap="round"/>${tick}
    <circle cx="${ax}" cy="${ay}" r="7" fill="${C.peach2}" stroke="#fff" stroke-width="2"><title>Actual ${num(e.actual_kwh)} kWh</title></circle>
    <text x="${cx}" y="${cy - 6}" text-anchor="middle" class="dtxt">${num(e.predicted_kwh)}</text>
    <text x="${cx}" y="${cy + 14}" text-anchor="middle" class="dsub">kWh forecast</text>
    <text x="${cx - r}" y="${cy + 28}" text-anchor="middle" class="ax">0</text><text x="${cx + r}" y="${cy + 28}" text-anchor="middle" class="ax">${Math.round(peak)}</text></svg>
    <div class="cl"><span><i style="background:${C.ink}"></i>Forecast</span><span><i class="dot" style="background:${C.peach2}"></i>Actual</span><span><i style="background:${C.alert}"></i>Typical</span></div>`;
}

/* Material flow for one stream: left = generated, right = where it is recorded to go. */
function routeFlow(f) {
  const W = 620, H = 250, pad = 16, bw = 14, lx = 150, rx = 330, gap = 10;
  const parts = [{k:"Sold / dispatched", v:f.sold, c:C.ink, r:"#7a6a61"}, {k:"Recycled in plant", v:f.rec, c:C.peach2, r:C.peach2}];
  if (f.unrec > 0) parts.push({k:"No recorded use", v:f.unrec, c:C.alert, r:C.alert});
  const live = parts.filter(p => p.v > 0), totalR = live.reduce((a, p) => a + p.v, 0), max = Math.max(f.gen, totalR);
  const sc = (H - 2 * pad - (live.length - 1) * gap) / max, k = f.gen / totalR < 1 ? f.gen / totalR : 1;
  let ly = pad, ry = pad, out = "";
  live.forEach(p => {
    const lh = p.v * sc * k, rh = p.v * sc, mx = (lx + bw + rx) / 2;
    out += `<path d="M${lx + bw},${ly} C${mx},${ly} ${mx},${ry} ${rx},${ry} L${rx},${ry + rh} C${mx},${ry + rh} ${mx},${ly + lh} ${lx + bw},${ly + lh} Z" fill="${p.r}" fill-opacity=".3"><title>${esc(p.k)}: ${int(p.v)} t</title></path>
      <rect x="${rx}" y="${ry}" width="${bw}" height="${Math.max(rh, 2)}" rx="3" fill="${p.c}"/>
      <text x="${rx + bw + 10}" y="${ry + Math.max(rh, 18) / 2 - 2}" font-size="13" font-weight="600" fill="${C.ink}">${esc(p.k)}</text>
      <text x="${rx + bw + 10}" y="${ry + Math.max(rh, 18) / 2 + 13}" font-size="12" fill="${C.muted}">${int(p.v)} t &middot; ${num(100 * p.v / f.gen, 1)}%</text>`;
    ly += lh; ry += rh + gap;
  });
  out += `<rect x="${lx}" y="${pad}" width="${bw}" height="${Math.max(f.gen * sc, 2)}" rx="3" fill="${C.ink}"/>
    <text x="${lx - 10}" y="${pad + f.gen * sc / 2 - 2}" text-anchor="end" font-size="13" font-weight="600" fill="${C.ink}">${esc(f.name || "Generated")}</text>
    <text x="${lx - 10}" y="${pad + f.gen * sc / 2 + 13}" text-anchor="end" font-size="12" fill="${C.muted}">${int(f.gen)} t</text>`;
  const note = totalR > f.gen * 1.0005 ? `<text x="${lx - 10}" y="${H + 8}" font-size="12" fill="${C.alert}">Recorded uses exceed generated by ${int(totalR - f.gen)} t: the bands widen to the right.</text>` : "";
  return `<div class="scroll"><svg viewBox="0 0 ${W} ${H + 14}" width="100%" style="max-width:760px;min-width:440px" role="img" aria-label="Where the slag is recorded to go">${out}${note}</svg></div>`;
}

function chart() { return '<div class="chartbox" data-chart="series"></div>'; }
function hourChart() { return '<div class="hourbox" data-chart="hourly"></div>'; }
function drawCharts() {
  document.querySelectorAll("[data-chart]").forEach(b => {
    const w = Math.max(300, b.clientWidth);
    if (b.dataset.chart === "series") { b.innerHTML = svgSeries(S.ser, S.ov.model_mae, w); hover(b); }
    else if (b.dataset.chart === "hourly") b.innerHTML = svgHourly(S.hourly, S.exp, w);
  });
}
function svgSeries(ser, mae, W) {
  if (!ser) return "";
  const H = 250, L = 38, R = 10, T = 14, B = 26;
  const all = ser.actual.concat(ser.predicted), max = Math.max(...all, 1) * 1.08, n = ser.actual.length;
  const x = i => L + (W - L - R) * (n === 1 ? 0 : i / (n - 1)), y = v => T + (H - T - B) * (1 - v / max);
  const line = a => a.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  let grid = "";
  for (let g = 0; g <= 4; g++) { const v = max * g / 4; grid += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="${C.line}"/><text class="ax" x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${v.toFixed(0)}</text>`; }
  let flags = "";
  ser.actual.forEach((a, i) => { if (Math.abs(a - ser.predicted[i]) > 2 * mae) flags += `<circle cx="${x(i)}" cy="${y(a)}" r="3.5" fill="${C.alert}"/>`; });
  const hh = t => t.slice(11, 16);
  return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" data-n="${n}" data-l="${L}" data-r="${R}" role="img" aria-label="Actual and forecast electricity, last 24 hours">
    ${grid}<polyline fill="none" stroke="${C.ink}" stroke-width="2.2" points="${line(ser.actual)}"/>
    <polyline fill="none" stroke="${C.peach2}" stroke-width="2.2" stroke-dasharray="6 4" points="${line(ser.predicted)}"/>${flags}
    <line x1="${x(n - 1)}" x2="${x(n - 1)}" y1="${T}" y2="${H - B}" stroke="${C.muted}" stroke-dasharray="2 4"/>
    <g class="hov" style="display:none"><line y1="${T}" y2="${H - B}" stroke="${C.ink}" stroke-width="1"/><circle r="4.5" fill="${C.ink}"/><circle r="4.5" fill="${C.peach2}"/></g>
    <text class="ax" x="${L}" y="${H - 7}">${hh(ser.times[0])}</text><text class="ax" x="${W - R}" y="${H - 7}" text-anchor="end">${hh(ser.times[n - 1])} (now)</text>
    <text class="ax" x="4" y="11">kWh</text></svg>
    <div class="cl"><span><i style="background:${C.ink}"></i>Actual</span><span><i style="background:${C.peach2}"></i>Forecast</span>
    <span><i class="dot" style="background:${C.alert}"></i>Differs by more than 2x typical error</span></div><div class="tip" style="display:none"></div>`;
}
function hover(box) {
  const svg = box.querySelector("svg"), tip = box.querySelector(".tip"), g = svg && svg.querySelector(".hov");
  if (!svg) return;
  const ser = S.ser, n = ser.actual.length, W = +svg.getAttribute("width"), L = +svg.dataset.l, R = +svg.dataset.r;
  const H = 250, T = 14, B = 26, max = Math.max(...ser.actual.concat(ser.predicted), 1) * 1.08, y = v => T + (H - T - B) * (1 - v / max);
  svg.addEventListener("mousemove", ev => {
    const rect = svg.getBoundingClientRect(), px = ev.clientX - rect.left;
    const i = Math.max(0, Math.min(n - 1, Math.round((px - L) / (W - L - R) * (n - 1))));
    const x = L + (W - L - R) * i / (n - 1);
    g.style.display = ""; g.querySelector("line").setAttribute("x1", x); g.querySelector("line").setAttribute("x2", x);
    const cs = g.querySelectorAll("circle"); cs[0].setAttribute("cx", x); cs[0].setAttribute("cy", y(ser.actual[i])); cs[1].setAttribute("cx", x); cs[1].setAttribute("cy", y(ser.predicted[i]));
    tip.style.display = ""; tip.style.left = x + "px"; tip.style.top = Math.min(y(ser.actual[i]), y(ser.predicted[i])) + "px";
    tip.innerHTML = `${esc(ser.times[i].slice(11, 16))}<br>Actual <b>${num(ser.actual[i])}</b> &middot; Forecast <b>${num(ser.predicted[i])}</b> kWh`;
  });
  svg.addEventListener("mouseleave", () => { g.style.display = "none"; tip.style.display = "none"; });
}
function svgHourly(h, e, W) {
  if (!h) return "";
  const H = 210, L = 34, R = 8, T = 10, B = 24, max = Math.max(...h.weekday, ...h.weekend, 1) * 1.1, bw = (W - L - R) / 24;
  const y = v => T + (H - T - B) * (1 - v / max), cur = e ? Math.floor(e.values.hour) : -1;
  let bars = "", dots = "";
  h.hours.forEach(i => {
    bars += `<rect x="${L + i * bw + 2}" y="${y(h.weekday[i])}" width="${bw - 4}" height="${H - B - y(h.weekday[i])}" rx="2" fill="${i === cur ? C.alert : C.ink}" opacity="${i === cur ? 1 : .85}"><title>${i}:00 weekday average ${h.weekday[i]} kWh</title></rect>`;
    dots += `<circle cx="${L + i * bw + bw / 2}" cy="${y(h.weekend[i])}" r="3" fill="${C.peach2}"><title>${i}:00 weekend average ${h.weekend[i]} kWh</title></circle>`;
  });
  let ax = ""; [0, 6, 12, 18, 23].forEach(i => ax += `<text class="ax" x="${L + i * bw + bw / 2}" y="${H - 6}" text-anchor="middle">${i}:00</text>`);
  for (let g = 0; g <= 3; g++) { const v = max * g / 3; ax += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="${C.line}"/><text class="ax" x="${L - 5}" y="${y(v) + 4}" text-anchor="end">${v.toFixed(0)}</text>`; }
  return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Average electricity by hour">${ax}${bars}${dots}</svg>
    <div class="cl"><span><i style="background:${C.ink}"></i>Weekday average</span><span><i class="dot" style="background:${C.peach2}"></i>Weekend average</span><span><i style="background:${C.alert}"></i>Current hour</span></div>`;
}

/* ------------------------------------------------------------------- pieces */
function openActions() {
  const list = (S.ov ? S.ov.actions : []).concat(S.exp ? S.exp.actions : []);
  list.forEach(a => ACTS[a.id] = a);
  return list;
}
function openCount() { return openActions().filter(a => a.priority !== "low" && !S.decisions[a.id]).length; }

function actionCard(a) {
  ACTS[a.id] = a;
  const d = S.decisions[a.id];
  return `<div class="act ${esc(a.priority)}"><div>${tag(a.priority)} <span class="small muted">${esc(a.section || "")}</span></div>
    <p class="t">${esc(a.text)}</p><p class="w">${esc(a.why)}</p>
    ${a.steps && a.steps.length ? `<details><summary>How to do it</summary><ol>${a.steps.map(s => `<li>${esc(s)}</li>`).join("")}</ol></details>` : ""}
    <div class="row">${d ? `<span class="done">Recorded: ${esc(d)}</span>` :
      `<button class="btn" data-act="${esc(a.id)}" data-dec="Acknowledged">Acknowledge</button><button class="btn alt" data-act="${esc(a.id)}" data-dec="Deferred">Defer</button>`}</div></div>`;
}
function actionsBlock(list, title) {
  return `<div class="card"><div class="ct">${title || "Recommended actions"}</div>${list.map(actionCard).join("") || '<p class="empty">No actions.</p>'}
    <p class="note">Rule-based and advisory. Nothing happens in the plant unless staff act.</p></div>`;
}
function statCards(stats) {
  return `<div class="stats">` + stats.map(s => `<div class="stat"><small>${esc(s.label)}</small><b>${esc(s.value)}</b><i>${esc(s.unit)}</i>
    <div class="meta">${tag(s.basis)}${s.note ? esc(s.note) : ""}</div></div>`).join("") + `</div>`;
}
function readingsTable(rs) {
  return `<div class="scroll"><table><tr><th>Reading of the records</th><th class="n">Gap (t)</th><th class="n">Gap %</th><th>Status</th></tr>` +
    rs.map(r => `<tr><td>${esc(r.reading)}</td><td class="n">${int(r.gap_t)}</td><td class="n">${num(r.gap_pct, 2)}%</td><td>${tag(r.status)}</td></tr>`).join("") +
    `</table></div><p class="note">Gap = tonnes generated minus tonnes with a recorded use. A negative gap means more is recorded as used than was generated. REVIEW asks a person to check the records; it does not say what is wrong.</p>`;
}
function explainBlock(e) {
  const rows = Object.entries(e.contributions).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
  const max = Math.max(...rows.map(r => Math.abs(r[1])), 0.01);
  return `<div class="expl">${esc(e.explanation)}</div>` + rows.map(([k, v]) => {
    const w = Math.abs(v) / max * 50, pos = v >= 0;
    return `<div class="bar"><span>${esc(NAMES[k] || k)}</span><span class="track"><span class="mid"></span><span class="fill" style="${pos ? "left:50%" : `left:${50 - w}%`};width:${w}%;background:${pos ? C.ink : C.peach2}"></span></span>
      <span class="v">${v >= 0 ? "+" : ""}${num(v)} kWh</span></div>`;
  }).join("") + `<p class="note">Dark bars push the forecast up, peach bars pull it down, compared with a typical reading of ${num(e.baseline_kwh)} kWh.</p>`;
}

/* -------------------------------------------------------------------- band */
function renderBand() {
  const ov = S.ov, e = S.exp; if (!ov || !e) return;
  const open = openCount(), nrev = ov.review_count;
  const say = `${e.status === "CHECK" ? "Energy use is outside the forecast range." : "Energy use is running as forecast."} ` +
    `${nrev ? nrev + " of 2 by-product streams need a records review." : "By-product records are consistent."} ` +
    `${open ? open + " action" + (open > 1 ? "s need" : " needs") + " a decision." : "No actions are waiting."}`;
  const tile = (label, big, unit, sub, warn, extra) => `<div class="tile ${warn ? "warn" : ""}">${extra || ""}<div><small>${label}</small><b>${big}<i>${unit}</i></b><span class="sub">${sub}</span></div></div>`;
  $("band").innerHTML = `<div class="say"><small>Right now</small><p>${esc(say)}</p></div>` +
    tile("Forecast", num(e.predicted_kwh), "kWh", "typical " + num(e.baseline_kwh)) +
    tile("Actual", num(e.actual_kwh), "kWh", (e.deviation_kwh >= 0 ? "+" : "") + num(e.deviation_kwh) + " vs forecast", e.status === "CHECK") +
    tile("BF slag", num(ov.bf.diversion_pct, 1), "%", ov.bf.status === "OK" ? "diverted, consistent" : "diverted, to review", ov.bf.status !== "OK", ring(ov.bf.diversion_pct, ov.bf.diversion_pct > 100)) +
    tile("LD slag", num(ov.bof.diversion_pct, 1), "%", ov.bof.status === "OK" ? "diverted, consistent" : "diverted, to review", ov.bof.status !== "OK", ring(ov.bof.diversion_pct, ov.bof.diversion_pct > 100)) +
    tile("Open actions", open, "", open ? "waiting for a decision" : "all handled", open > 0);
  renderNav();
}
function renderNav() {
  const open = openCount();
  $("nav").innerHTML = NAV.map(([id, label]) => {
    const lamp = id === "bf" && S.ov ? `<i class="lamp ${S.ov.bf.status}"></i>` : id === "bof" && S.ov ? `<i class="lamp ${S.ov.bof.status}"></i>` :
      id === "energy" && S.exp ? `<i class="lamp ${S.exp.status}"></i>` : id === "decisions" && open ? `<span class="badge">${open}</span>` : "";
    const ic = ICON[id] || ICON.overview;
    return `<button class="nv ${S.view === id ? "on" : ""}" data-view="${id}"><svg viewBox="0 0 24 24" aria-hidden="true">${ic}</svg><span class="l">${label}</span>${lamp}</button>`;
  }).join("") +
    // Twin view: a separate page (placeholder until the team builds it); inline style so style.css stays unchanged
    `<a class="nv" href="/static/twin/index.html" style="display:flex;align-items:center;text-decoration:none;color:inherit"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9zM12 12l8-4.5M12 12v9M12 12L4 7.5"/></svg><span class="l">Twin view</span></a>` +
    // Platform dashboard (Phase 7A): a separate page; inline style so style.css stays unchanged
    `<a class="nv" href="/platform" style="display:flex;align-items:center;text-decoration:none;color:inherit"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"/></svg><span class="l">Platform</span></a>`;
}

/* ------------------------------------------------------------------- views */
function viewOverview() {
  const ov = S.ov, e = S.exp;
  const ins = ov.insights.map(i => `<div class="card insight ${esc(i.tone)}"><h4>${esc(i.title)}</h4><p>${esc(i.text)}</p></div>`).join("");
  const dc = (s, id) => `<div class="card link" data-view="${id}"><div class="ct"><span>${esc(s.name)} routing</span>${tag(s.status)}</div>${streamDonut(s, 150)}
    <p class="note">${int(s.generated_t)} t generated. Select for detail.</p></div>`;
  const top = openActions().filter(a => a.priority !== "low" && !S.decisions[a.id]).slice(0, 3);
  return `<div class="stack">
    <div class="grid3">${ins}</div>
    <div class="grid3">${dc(ov.bf, "bf")}${dc(ov.bof, "bof")}
      <div class="card link" data-view="energy"><div class="ct"><span>Energy forecast</span>${tag(e.status)}</div><div style="text-align:center">${gauge(e, ov.peak_kwh)}</div>
        <p class="note">Gauge runs to the highest reading in the test data (${num(ov.peak_kwh, 0)} kWh).</p></div></div>
    <div class="split">
      <div class="stack"><div class="card"><div class="ct">Plant electricity, last 24 hours (hover for values)</div>${chart()}</div>
        <div class="card"><div class="ct">Typical daily load</div>${hourChart()}<p class="note">Average of the whole year. The red bar is the hour of the current reading.</p></div></div>
      <div class="card"><div class="ct"><span>Needs a decision</span><button class="btn alt" data-view="decisions">All actions</button></div>
        ${top.map(actionCard).join("") || '<p class="empty">Nothing is waiting for a decision.</p>'}</div>
    </div>
    <div class="card dark"><div class="ct">How circularity works in the plant</div>
      <h3 style="color:#FDE9DC">Slag is a product only when someone uses it.</h3>
      <p style="max-width:70ch;color:#e6d6cc">Each stage of the plant makes a by-product. Circularity is the share of it that goes back into the process, or to a buyer with a confirmed use, instead of a stockpile or an unknown fate.</p>
      <p style="margin-top:12px"><button class="btn sel" data-view="flow">Open the circular flow map</button></p></div>
  </div>`;
}

async function viewFlow() {
  const f = S.flow || (S.flow = await api("/api/flow")), sel = S.flowSel, d = f.detail[sel], node = f.nodes.find(n => n.id === sel);
  const col = {main:C.ink, by:C.peach2, loop:C.ink};
  const edges = f.edges.map(e => {
    const w = e.width || (e.kind === "main" ? 3.5 : 4), hi = e.from === sel || e.to === sel;
    const dash = e.kind === "loop" ? 'stroke-dasharray="9 6"' : "";
    return `<path class="edge ${hi ? "hi" : ""}" d="${e.d}" stroke="${col[e.kind]}" stroke-width="${w}" ${dash} marker-end="url(#ah-${e.kind})"/>
      <path class="edge dots ${hi ? "hi" : ""}" d="${e.d}" style="stroke-width:${Math.max(2, w * .45)}"/>
      ${e.label ? `<text class="elabel ${hi ? "hi" : ""}" x="${e.lx}" y="${e.ly}" text-anchor="${e.anchor || "middle"}">${esc(e.label)}</text>` : ""}`;
  }).join("");
  const nodes = f.nodes.map(n => `<g class="node ${n.type} ${n.id === sel ? "sel" : ""}" data-flow="${n.id}" tabindex="0" role="button" aria-label="${esc(n.label)}">
    <rect x="${n.x - 78}" y="${n.y - 28}" width="156" height="56" rx="11"/><text x="${n.x}" y="${n.y + 5}" text-anchor="middle">${esc(n.label)}</text></g>`).join("");
  const mk = (k, c) => `<marker id="ah-${k}" viewBox="0 0 10 10" refX="8" refY="5" markerUnits="userSpaceOnUse" markerWidth="15" markerHeight="15" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="${c}"/></marker>`;
  return `<div class="stack">
    <div class="card"><div class="ct"><span>Plant material flow</span><label class="small"><input type="checkbox" id="anim" ${S.noanim ? "" : "checked"}> Animate</label></div>
      <div class="flowwrap"><svg class="flowsvg ${sel ? "has-sel" : ""} ${S.noanim ? "noanim" : ""}" viewBox="0 36 1000 490" role="group" aria-label="Plant material flow diagram">
        <defs>${mk("main", C.ink)}${mk("by", C.peach2)}${mk("loop", C.ink)}</defs>${edges}${nodes}</svg></div>
      <div class="key"><span><i style="background:${C.ink}"></i>Process</span><span><i style="background:${C.peach}"></i>By-product</span>
        <span><i style="background:#fff;border:2px dashed ${C.ink}"></i>Recovery loop (material returns)</span><span><i style="background:#fff;border:2px solid ${C.ink}"></i>Buyer or product</span>
        <span>Band width on the slag routes is proportional to recorded tonnes.</span></div></div>
    <div class="card"><div class="ct"><span>Stage detail</span>${d.data.length ? "" : '<span class="small muted" style="text-transform:none;letter-spacing:0">Typical practice: the data has no figures for this stage</span>'}</div>
      <h3>${esc(node.label)}</h3>
      <div class="grid2" style="margin-top:6px"><div><p class="prose"><b>What happens.</b> ${esc(d.what)}</p><p class="prose" style="margin-top:8px"><b>How it is circular.</b> ${esc(d.circular)}</p>
        ${d.data.length ? `<dl class="dl">${d.data.map(x => `<dt>${esc(x.label)}</dt><dd>${esc(x.value)} ${tag(x.basis)}</dd>`).join("")}</dl>` : ""}</div>
      <div><div class="ct" style="margin-top:2px">What to decide here</div><ul class="tips">${d.decide.map(x => `<li>${esc(x)}</li>`).join("")}</ul>
        ${sel === "bfslag" || sel === "ldslag" || sel === "recov" || sel === "cement" || sel === "roads" ? `<p style="margin-top:12px"><button class="btn" data-lab="${sel === "bfslag" || sel === "cement" ? "bf" : "bof"}">Try it in the Scenario lab</button></p>` : ""}</div></div>
      <p class="note">${esc(f.source)}</p></div></div>`;
}

async function viewSection(id) {
  const v = S.cache[id] || (S.cache[id] = await api("/api/view/" + id)), s = v.stream;
  const f = {gen:s.generated_t, sold:s.sold_t, rec:s.recycled_t, unrec:Math.max(0, s.gap_a), name:s.name};
  return `<div class="stack">
    <div class="card"><div class="title-row"><h3 style="margin:0">${esc(v.title)}</h3>${tag(v.status)}</div><div class="small muted">Source: ${esc(v.source)}</div></div>
    <div class="grid2"><div class="card"><div class="ct">What is happening here</div><p class="prose">${esc(v.process)}</p></div>
      <div class="card"><div class="ct">How it is circular</div><p class="prose">${esc(v.how_circular)}</p><p class="note">${esc(v.circular_note)}</p></div></div>
    <div class="grid2"><div class="card"><div class="ct">Where the slag is recorded to go</div>${routeFlow(f)}</div>
      <div class="card"><div class="ct">Share of generated tonnes</div>${streamDonut(s, 170)}</div></div>
    <div class="card"><div class="ct">Circularity figures</div>${statCards(v.stats)}</div>
    <div class="card"><div class="ct">Record check</div>${readingsTable(v.readings)}</div>
    ${actionsBlock(v.actions)}
    <div class="card"><div class="ct">Test a change</div><p class="prose">See what happens to these figures if buyers leave, output changes or more is recovered in-plant.</p>
      <p style="margin-top:10px"><button class="btn" data-lab="${id}">Open the Scenario lab</button></p></div></div>`;
}

async function viewEnergy() {
  const v = S.cache.energy || (S.cache.energy = await api("/api/view/energy")), e = S.exp;
  return `<div class="stack">
    <div class="grid2"><div class="card"><div class="ct">What is happening here</div><p class="prose">${esc(v.process)}</p><p class="note">${esc(v.how_circular)}</p><p class="note">Source: ${esc(v.source)}</p></div>
      <div class="card"><div class="ct"><span>Forecast now</span>${tag(e.status)}</div><div style="text-align:center">${gauge(e, S.ov.peak_kwh)}</div>
        <p class="note" style="text-align:center">Reading at ${esc(e.time)}</p></div></div>
    <div class="card"><div class="ct">Actual and forecast, last 24 hours (hover for values)</div>${chart()}</div>
    <div class="grid2"><div class="card"><div class="ct">Typical daily load</div>${hourChart()}<p class="note">Average of the whole year. The red bar is the hour of the current reading.</p></div>
      <div class="card"><div class="ct">Model performance</div>${statCards(v.stats)}</div></div>
    <div class="card"><div class="ct">Why this forecast</div>${explainBlock(e)}</div>
    ${actionsBlock(e.actions, "Recommended actions for this reading")}</div>`;
}

function viewLab() {
  const L = S.lab;
  return `<div class="stack"><div class="card"><div class="ct"><span>Change an assumption</span><span class="pills"><button class="btn ${L.sid === "bf" ? "sel" : "alt"}" data-lab="bf">BF slag</button><button class="btn ${L.sid === "bof" ? "sel" : "alt"}" data-lab="bof">LD slag</button></span></div>
    <div class="grid3">
      <div class="sl"><label for="s-gen">Change in slag generation</label><input id="s-gen" type="range" min="-30" max="30" value="${L.gen}"><output id="o-gen">${L.gen}%</output></div>
      <div class="sl"><label for="s-buy">Share of sales lost (buyers drop out)</label><input id="s-buy" type="range" min="0" max="100" value="${L.buy}"><output id="o-buy">${L.buy}%</output></div>
      <div class="sl"><label for="s-rec">Extra share recovered in-plant</label><input id="s-rec" type="range" min="0" max="30" value="${L.rec}"><output id="o-rec">${L.rec}%</output></div></div>
    <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap"><button class="btn alt" id="labReset">Reset</button>
    <span class="note" style="margin:0">${tag("ASSUMED")} Estimates from stated assumptions. They show how the figures respond; they do not forecast the plant.</span></div></div>
    <div id="labOut" class="stack"><div class="card">Loading...</div></div></div>`;
}
async function runLab() {
  const L = S.lab;
  const d = await api(`/api/scenario/${L.sid}?gen_change=${L.gen}&buyer_loss=${L.buy}&extra_recovery=${L.rec}`), B = d.baseline, X = d.scenario;
  const mk = (r, extra) => {
    const parts = [{k:"Sold / dispatched", v:r.sold_t, c:C.ink}]; if (extra) parts.push({k:"Recovered in-plant", v:r.extra_recovered_t, c:C.peach2});
    parts.push({k:"Unmanaged", v:r.unmanaged_t, c:C.alert});
    return `<div class="donutwrap">${donut(parts, {size:150, stroke:22, big:num(r.diversion_pct, 1) + "%", small:"diverted", label:"Diversion"})}${legend(parts, r.generated_t)}</div>`;
  };
  const row = (label, a, c, unit, goodUp) => { const diff = c - a, cls = diff === 0 ? "" : ((diff > 0) === goodUp ? "up" : "down");
    const fmt = v => unit === "%" ? num(v, 2) + "%" : int(Math.round(v));
    return `<tr><td>${label}</td><td class="n">${fmt(a)}</td><td class="n">${fmt(c)}</td><td class="n delta ${cls}">${diff > 0 ? "+" : ""}${fmt(diff)}</td></tr>`; };
  $("labOut").innerHTML = `<div class="grid2"><div class="card"><div class="ct">Baseline: ${esc(d.stream)}</div>${mk(B, false)}</div><div class="card"><div class="ct">Scenario</div>${mk(X, true)}</div></div>
    <div class="card"><div class="ct">Material flow in the scenario</div><p class="small muted" style="margin:-4px 0 6px">Unmanaged = tonnes that still need a buyer or recovery route, or that would go to stockpile.</p>${routeFlow({gen:X.generated_t, sold:X.sold_t, rec:X.extra_recovered_t, unrec:X.unmanaged_t, name:d.stream})}</div>
    <div class="card"><div class="ct">Comparison</div><div class="scroll"><table><tr><th></th><th class="n">Baseline</th><th class="n">Scenario</th><th class="n">Change</th></tr>
      ${row("Generated (t)", B.generated_t, X.generated_t, "", true)}${row("Sold / dispatched (t)", B.sold_t, X.sold_t, "", true)}${row("Extra recovered in-plant (t)", B.extra_recovered_t, X.extra_recovered_t, "", true)}
      ${row("Unmanaged (t)", B.unmanaged_t, X.unmanaged_t, "", false)}${row("Diversion rate", B.diversion_pct, X.diversion_pct, "%", true)}</table></div>
      <p class="note">Assumptions: ${d.assumptions.map(esc).join("; ")}.</p></div>`;
}

function viewDecisions() {
  const all = openActions(), pending = all.filter(a => !S.decisions[a.id]);
  return `<div class="split"><div class="stack"><div class="card"><div class="ct">Waiting for a decision (${pending.length})</div>${pending.map(actionCard).join("") || '<p class="empty">Everything has been handled.</p>'}</div></div>
    <div class="card"><div class="ct"><span>Decision log</span>${S.log.length ? '<button class="btn alt" id="clearLog">Clear</button>' : ""}</div>
      ${S.log.length ? `<table><tr><th>Time</th><th>Decision</th></tr>${S.log.map(e => `<tr><td class="num">${esc(e.time)}</td><td><b>${esc(e.decision)}</b> ${tag(e.priority)}<br><span class="small">${esc(e.text)}</span><br><span class="small muted">${esc(e.section)}</span></td></tr>`).join("")}</table>` :
      '<p class="empty">No decisions yet. Acknowledge or defer an action and it is recorded here with the time.</p>'}
      <p class="note">The log is kept in this browser window only.</p></div></div>`;
}

function graphSvg(g) {
  const cols = ["Plant", "ProcessUnit", "Stream", "Use"], W = 900, H = 330, byCol = cols.map(c => g.nodes.filter(n => n.type === c)), pos = {};
  byCol.forEach((arr, ci) => arr.forEach((n, i) => { pos[n.id] = {x:90 + ci * 240, y:(H / (arr.length + 1)) * (i + 1)}; }));
  // one line per from/relation/to; the graph holds the same link for several years and statements
  const links = {};
  g.facts.forEach(f => { if (f.relation === "SUBTYPE_OF") return; const k = f.from_id + "|" + f.relation + "|" + f.to_id; (links[k] = links[k] || []).push(f); });
  const lines = Object.values(links).map(fs => { const f = fs.find(x => x.used_by_dashboard) || fs[0], a = pos[f.from_id], b = pos[f.to_id]; if (!a || !b) return "";
    const years = [...new Set(fs.map(x => x.fy).filter(Boolean))].sort();
    return `<line x1="${a.x + 80}" y1="${a.y}" x2="${b.x - 80}" y2="${b.y}" stroke="${f.relation === "HAS_UNIT" ? C.muted : f.relation === "PRODUCES" ? C.peach2 : C.ink}" stroke-width="${f.relation === "HAS_UNIT" ? 1.5 : 2.4}" marker-end="url(#ga)"><title>${esc(f.from)} ${esc(f.relation)} ${esc(f.to)}${f.used_by_dashboard ? ` (FY${esc(f.fy)}: ${int(f.quantity_t)} t)` : ""}${years.length ? ` - ${fs.length} fact(s), FY ${esc(years.join(", "))}` : ""}</title></line>`; }).join("");
  const labels = ["Plant", "Process units", "By-product streams", "Uses"].map((t, i) => `<text x="${90 + i * 240}" y="16" text-anchor="middle" class="ax">${t}</text>`).join("");
  const nodes = g.nodes.map(n => { const p = pos[n.id]; return `<g><rect x="${p.x - 80}" y="${p.y - 18}" width="160" height="36" rx="9" fill="${n.type === "Stream" ? C.peach : n.type === "Use" ? "#fff" : C.ink}" stroke="${C.ink}"/>
    <text x="${p.x}" y="${p.y + 5}" text-anchor="middle" font-size="12.5" font-weight="600" fill="${n.type === "Stream" || n.type === "Use" ? C.ink : C.peach4}">${esc(n.name)}</text></g>`; }).join("");
  return `<div class="flowwrap"><svg viewBox="0 0 ${W} ${H}" style="width:100%;min-width:700px" role="img" aria-label="Knowledge graph"><defs><marker id="ga" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0L10,5L0,10z" fill="${C.ink}"/></marker></defs>${labels}${lines}${nodes}</svg></div>`;
}
async function viewRecords() {
  const g = S.graph || (S.graph = await api("/api/graph"));
  // facts the dashboard uses first, then the other years, newest first
  const rank = f => (f.used_by_dashboard ? "2" : f.fy ? "1" : "0") + (f.fy || "") + (f.statement_fy || "");
  const facts = g.facts.filter(f => f.basis).sort((a, b) => rank(b).localeCompare(rank(a)));
  const nUsed = facts.filter(f => f.used_by_dashboard).length;
  return `<div class="stack">
    <div class="card"><div class="ct">Data sources</div><table>
      <tr><td><b>By-product tonnes</b></td><td>Tata Steel Jamshedpur, Form V (environmental statement): slag generated, recycled and sold. Annual figures as filed. The dashboard uses FY2021-22; the knowledge graph also holds FY2019-20 to FY2025-26 from the statements of FY2020-21 to FY2025-26.</td></tr>
      <tr><td><b>Energy readings</b></td><td>Open UCI "Steel Industry Energy Consumption" dataset, 2018, 15-minute readings. Replayed in sequence to show the forecast working.</td></tr>
      <tr><td><b>Generation factors</b></td><td>Indian Minerals Yearbook 2018 (BF slag 300-540 kg per tonne of pig iron; steel slag 150-200 kg per tonne of liquid steel).</td></tr></table>
      <p class="note">The slag figures and the energy readings come from different plants, so the energy data says nothing about the slag data. Values are replayed from datasets, not read live from a plant. This console only advises.</p></div>
    <div class="card"><div class="ct">Knowledge graph</div>${graphSvg(g)}<p class="note">Each line stands for one or more facts below (one per year and statement). The two "subtype of BF slag" links are listed below but not drawn. Hover a line for its details.</p></div>
    <div class="card"><div class="ct">Facts (${facts.length}; ${nUsed} used by the dashboard)</div><div class="scroll"><table>
      <tr><th>FY</th><th>From</th><th>Relation</th><th>To</th><th class="n">Tonnes</th><th>Basis</th><th>Source</th><th>Checked</th></tr>
      ${facts.map(f => `<tr><td>${f.fy ? esc(f.fy) : "-"}${f.statement_fy ? `<br><span class="small muted">${f.column === "previous" ? "previous-year column of" : "from"} FY${esc(f.statement_fy)} statement</span>` : ""}${f.used_by_dashboard ? `<br><span class="small"><b>used by dashboard</b></span>` : ""}</td>
        <td>${esc(f.from)}</td><td>${esc(f.relation)}</td><td>${esc(f.to)}</td><td class="n">${f.quantity_t == null ? "-" : int(f.quantity_t)}</td><td>${tag(f.basis)}</td>
        <td>${esc(f.source)}${f.page == null ? ' <span class="small muted">(page not recorded)</span>' : `, PDF p.${esc(f.page)}${f.printed_page ? ` (printed p.${esc(f.printed_page)})` : ""}`}
          ${f.source_file ? `<br><span class="small muted">${f.source_url ? `<a href="${esc(f.source_url)}" target="_blank" rel="noopener">${esc(f.source_file)}</a>` : esc(f.source_file)}${f.source_located ? " &middot; " + esc(f.source_located) : ""}</span>
          <br><span class="small muted">Printed as "${esc(f.printed_text)}"${f.match_note ? " &middot; " + esc(f.match_note) : ""} &middot; SHA-256 <span title="${esc(f.source_sha256)}">${esc((f.source_sha256 || "").slice(0, 12))}&hellip;</span></span>` : ""}</td>
        <td>${f.visual_check && f.visual_check !== "NO" ? `${tag(f.visual_check)}<br><span class="small muted">${esc(f.visual_check_on)} &middot; ${esc(f.visual_check_by)}</span>` : f.source_file ? '<span class="small muted">Not yet checked against the page</span>' : "-"}</td></tr>`).join("")}</table></div>
      <p class="note">PDF page = page of the downloaded file; printed page = number printed on the Form V page. VISUAL_MATCH means the value was compared with the rendered page and matched.</p>
      <p class="note">${tag("OBSERVED")} read from a document &nbsp; ${tag("DERIVED")} calculated from other facts &nbsp; ${tag("ASSUMED")} an assumption, not a measurement.</p></div></div>`;
}

async function viewConsistency() {
  const d = S.cons || (S.cons = await api("/api/consistency"));
  const key = r => `${r.stream}|${r.fy}|${r.statement_fy}|${r.column}`;
  const sel = d.results.find(r => key(r) === S.consSel) || d.results.find(r => r.flagged) || d.results[0];
  const pct = p => (p > 0 ? "+" : "") + num(p, 2) + "%";
  const READ = {both:"Balanced under both readings", A_only:"Balanced under Reading A only", B_only:"Balanced under Reading B only", neither:"Balanced under neither reading"};
  const forcedAt = d.results.length ? d.results[0].forced_threshold_pct : 2 * d.tolerance_pct;
  const v = d.validation, vs = v.summary, vb = vs.violations_by_validator;
  const rows = d.results.map(r => `<tr class="${key(r) === key(sel) ? "sel" : ""}">
      <td><b>${esc(r.stream)}</b></td><td>${esc(r.fy)}${r.fy === d.dashboard_fy && r.statement_fy === d.dashboard_fy ? '<br><span class="small"><b>dashboard year</b></span>' : ""}</td>
      <td>FY${esc(r.statement_fy)}<br><span class="small muted">${r.column === "previous" ? "previous-year column" : "own statement"}</span></td>
      <td class="n">${int(r.generated_t)}</td><td class="n">${int(r.recycled_t)}</td><td class="n">${int(r.sold_t)}</td>
      <td class="n">${pct(r.gap_a_pct)}<br>${tag(r.status_a)}</td><td class="n">${pct(r.gap_b_pct)}<br>${tag(r.status_b)}</td>
      <td class="small">${esc(READ[r.interpretation])}<br><span class="muted">recycled ${num(r.recycled_share_pct, 2)}%${r.one_reading_forced_out ? " &middot; one reading out by construction" : ""}</span></td>
      <td class="small">${esc(r.evidence)}${r.notes.length ? `<br><span class="muted">${r.notes.length} note(s)</span>` : ""}</td>
      <td><button class="btn ${key(r) === key(sel) ? "sel" : "alt"}" data-cons="${esc(key(r))}">Details</button></td></tr>`).join("");
  // lineage for the selected row, fetched on demand
  const lk = `${sel.stream}/${sel.fy}?statement_fy=${sel.statement_fy}&column=${sel.column}`;
  const lin = S.lin[lk] || (S.lin[lk] = (await api(`/api/lineage/${lk}`)).versions[0]);
  const fact = f => `<tr><td class="small">${esc(f.role)}</td><td>${esc(f.from)} <span class="muted">${esc(f.relation)}</span> ${esc(f.to)}</td>
      <td class="n">${f.quantity_t == null ? "-" : int(f.quantity_t)}</td><td>${tag(f.basis)}</td>
      <td class="small">${f.source_url ? `<a href="${esc(f.source_url)}" target="_blank" rel="noopener">${esc(f.source_file)}</a>` : esc(f.source_file)}<br>
        PDF p.${esc(f.page)} (printed p.${esc(f.printed_page)}) &middot; printed "${esc(f.printed_text)}"${f.match_note ? `<br><span class="muted">${esc(f.match_note)}</span>` : ""}</td>
      <td>${f.visual_check === "VISUAL_MATCH" ? tag("VISUAL_MATCH") : '<span class="small muted">not checked</span>'}</td></tr>`;
  const ex = x => {
    let body = "";
    if (x.id === "a") body = x.readings.map(r => `Reading ${esc(r.reading)} ${pct(r.gap_pct)}: ${esc(r.direction)}`).join("; ");
    if (x.id === "b") body = `Arithmetic only: Reading B gap ${pct(x.arithmetic.gap_b_pct)}, ${x.arithmetic.within_tolerance ? "within" : "outside"} tolerance. ${esc(x.arithmetic.note)}.`;
    if (x.id === "c") body = x.other_versions.length ? x.other_versions.map(o => `FY${esc(o.statement_fy)} statement (${esc(o.column)} column): ` +
        (o.identical_figures ? "identical figures" : `different figures: ${int(o.generated_t)} / ${int(o.recycled_t)} / ${int(o.sold_t)} t, gaps ${pct(o.gap_a_pct)} / ${pct(o.gap_b_pct)}`)).join("<br>") : "No other statement for this year in the graph.";
    return `<div class="card"><div class="ct"><span>(${esc(x.id)}) ${esc(x.name)}</span><span class="small muted">${esc(x.status)}</span></div>
      <p class="prose small">${esc(x.meaning)}</p><p class="small">${body}</p>
      <p class="note">Would be separated by: ${esc(x.separating_fact)}</p></div>`;
  };
  return `<div class="stack">
    <div class="card"><div class="ct"><span>Flow conservation by year and statement</span><span class="small muted">tolerance ${num(d.tolerance_pct, 1)}%</span></div>
      <p class="note" style="margin-top:0">Reading A: recycled is separate from sold (gap = generated - recycled - sold). Reading B: recycled is inside sold (gap = generated - sold). A negative gap means more is recorded as leaving than was generated. Each statement is checked on its own; a year printed differently in two statements appears twice.</p>
      <div class="scroll"><table><tr><th>Stream</th><th>FY</th><th>Statement</th><th class="n">Generated (t)</th><th class="n">Recycled (t)</th><th class="n">Sold (t)</th><th class="n">Reading A</th><th class="n">Reading B</th><th>Readings</th><th>Evidence</th><th></th></tr>${rows}</table></div>
      <p class="note">Gap B = gap A + recycled share, so both readings can be within tolerance only when recycled is at most ${num(forcedAt, 0)}% of generated. Above that, one reading is outside tolerance whatever the records say: look at which reading balances, not at the REVIEW tag alone. Which reading the filing follows is not stated in Form V.</p>
      ${d.same_as_own.length ? `<p class="note">Not repeated: ${d.same_as_own.map(s => `FY${esc(s.fy)} in the FY${esc(s.statement_fy)} statement (identical to its own statement)`).join("; ")}.</p>` : ""}
      <p class="note">${esc(d.note)}</p></div>
    <div class="card"><div class="ct"><span>${esc(sel.stream)} slag, FY${esc(sel.fy)}, FY${esc(sel.statement_fy)} statement (${esc(sel.column)}-year column)</span>${tag(sel.flagged ? "REVIEW" : "OK")}</div>
      <p class="small">Reading A gap ${int(sel.gap_a_t)} t (${pct(sel.gap_a_pct)}), Reading B gap ${int(sel.gap_b_t)} t (${pct(sel.gap_b_pct)}). ${tag("DERIVED")} ${esc(sel.basis)}.</p>
      <p class="small"><b>${esc(sel.interpretation_text.charAt(0).toUpperCase() + sel.interpretation_text.slice(1))}.</b>${sel.interpretation_text.includes("recycled share") ? "" : ` Recycled is ${num(sel.recycled_share_pct, 2)}% of generated.`}</p>
      ${sel.notes.length ? `<ul class="small">${sel.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul>` : ""}
      <div class="ct" style="margin-top:14px"><span>Lineage</span><span class="small muted">weakest basis: inputs ${esc(lin.weakest_basis_inputs)}, whole path ${esc(lin.weakest_basis_path)}</span></div>
      <div class="scroll"><table><tr><th>Role</th><th>Fact</th><th class="n">Tonnes</th><th>Basis</th><th>Source</th><th>Checked</th></tr>${lin.inputs.map(fact).join("")}${lin.path.map(fact).join("")}</table></div></div>
    ${sel.flagged ? `<div class="card"><div class="ct"><span>Competing explanations</span></div>
      <p class="small" style="margin:0">No verdict. Each explanation stays open until the fact that separates it from the others is found.</p></div>
      <div class="grid2">${sel.explanations.map(ex).join("")}</div>` : `<div class="card"><p class="small" style="margin:0">Both readings are within tolerance for this row, so there is nothing to explain.</p></div>`}
    <div class="card"><div class="ct"><span>Validators</span>${tag(v.violations.length ? "REVIEW" : "OK")}</div>
      <p class="small">${int(vs.facts)} facts, ${int(vs.stream_years_evaluated)} stream-years evaluated: ${int(vs.balanced_within_tolerance)} within tolerance, ${int(vs.flagged)} flagged. Violations: provenance ${vb.provenance}, non-negative ${vb.non_negative}, unit ${vb.unit}, unit plausibility ${vb.unit_plausibility} (threshold ${num(vs.unit_ratio_threshold, 0)}x, assumed), balance ${vb.balance}.</p>
      ${v.violations.length ? `<ul class="small">${v.violations.map(x => `<li><b>${esc(x.validator)}</b>: ${esc(x.message)}</li>`).join("")}</ul>` : ""}
      <p class="note">A flagged row is the check working, not a violation. A violation means a fact or a year the check cannot be trusted on.</p></div></div>`;
}

async function viewSimval() {
  const d = S.simval || (S.simval = await api("/api/simulation-validation"));
  const p = x => x == null ? "n/a" : num(x, 1) + "%";
  const t = x => x == null ? "-" : int(Math.round(x));
  const yn = x => x == null ? "-" : x ? "yes" : "no";
  const src = k => d.files[k] ? `<p class="note">From <code>${esc(d.files[k].file)}</code> (SHA-256 ${esc(d.files[k].sha256.slice(0, 12))}&hellip;). Nothing is re-run on this page.</p>` : `<p class="note">Result file not found.</p>`;
  const sum = d.summary, D = d.data;
  const routingRows = (D.routing || []).filter(r => r.measure !== "unaccounted").map(r => `<tr><td>${esc(r.stream)}</td><td>${esc(r.period)}<br><span class="small muted">${esc(r.version)}</span></td><td>${esc(r.measure)}</td>
      <td class="n">${t(r.printed_t)}</td><td class="n">${t(r.normal_median_t)}<br><span class="small muted">[${t(r.normal_lo_t)}, ${t(r.normal_hi_t)}]</span></td>
      <td class="n">${p(r.normal_pct_error)}</td><td>${yn(r.normal_inside)}</td><td class="n">${t(r.naive_t)}</td><td class="n">${p(r.naive_pct_error)}</td></tr>`).join("");
  const genRows = (D.production || []).filter(r => r.measure === "generated" && String(r.variant).includes("10.80")).map(r => `<tr><td>${esc(r.stream)}</td><td>${esc(r.period)}<br><span class="small muted">${esc(r.version)}</span></td>
      <td class="n">${t(r.production_t)}</td><td class="n">${t(r.printed_t)}</td><td class="n">${t(r.normal_median_t)}<br><span class="small muted">[${t(r.normal_lo_t)}, ${t(r.normal_hi_t)}]</span></td>
      <td class="n">${p(r.normal_pct_error)}</td><td>${yn(r.normal_inside)}</td><td class="n">${p(r.naive_pct_error)}</td><td class="n">${p(r.naive_intensity_pct_error)}</td></tr>`).join("");
  return `<div class="stack">
    <div class="card"><div class="ct"><span>About this page</span>${tag("DERIVED")}</div>
      <p class="prose small" style="margin:0"><b>${esc(d.label)}</b> It runs on published annual Form V figures (slag) and production figures from Tata Steel's EC compliance reports, for Tata Steel Jamshedpur Main Works. Parameters were fitted on FY${d.calibration_years.join(", FY")} only. FY${d.validation_years.join(", FY")} were held out and never used to fit or choose anything. FY2023-24 is printed with different figures in two statements, so both are shown and neither is chosen.</p>
      <p class="note">Not validated: ${d.not_validated.map(esc).join("; ")}.</p></div>
    <div class="card"><div class="ct"><span>1. Routing: recycled and sold, from printed generation</span></div>
      <p class="small" style="margin-top:0">MAPE over recycled and sold in the validation years (printed zeros left out). Baselines: FY2021-22 tonnes carried forward, and FY2021-22 shares applied to the year's generation.</p>
      <div class="scroll"><table><tr><th>FY2023-24 taken from</th><th>Stream</th><th class="n">Model (normal)</th><th class="n">Lognormal</th><th class="n">Naive tonnes</th><th class="n">Naive shares</th><th>Inside 90% interval</th></tr>
      ${sum.routing.map(s => `<tr><td>${esc(s.set.replace("FY2023-24 from the ", ""))}</td><td>${esc(s.stream)}</td><td class="n"><b>${p(s.normal_mape)}</b></td><td class="n">${p(s.lognormal_mape)}</td><td class="n">${p(s.naive_mape)}</td><td class="n">${p(s.naive_share_mape)}</td><td>${esc(s.coverage)}</td></tr>`).join("")}</table></div>
      <details style="margin-top:10px"><summary class="small">All validation rows</summary><div class="scroll"><table><tr><th>Stream</th><th>FY</th><th>Measure</th><th class="n">Printed (t)</th><th class="n">Model median [90%]</th><th class="n">% err</th><th>Inside</th><th class="n">Naive (t)</th><th class="n">% err</th></tr>${routingRows}</table></div></details>
      <p class="note">For LD the model is worse than the naive baselines: LD's recycled share fell from 21-44% in the calibration years to about 8-12% in the validation years, and the model assumes a stable share.</p>${src("routing")}</div>
    <div class="card"><div class="ct"><span>2. Slag generated, from production</span></div>
      <p class="small" style="margin-top:0">BF slag from hot metal, LD slag from crude steel; slag per tonne fitted on the calibration years. Only FY2022-23 and FY2023-24 have published production, so only they are validated. Rows show the FY2019-20 hot metal printing of 10.80 Mt; the 10.77 Mt printing gives MAPE within 0.1 point.</p>
      <div class="scroll"><table><tr><th>Stream</th><th>FY</th><th class="n">Production (t)</th><th class="n">Printed slag (t)</th><th class="n">Model median [90%]</th><th class="n">% err</th><th>Inside</th><th class="n">Naive tonnes % err</th><th class="n">Naive intensity % err</th></tr>${genRows}</table></div>
      <div class="scroll" style="margin-top:10px"><table><tr><th>FY2023-24 taken from</th><th>Stream</th><th class="n">Model: generated</th><th class="n">Naive: generated</th><th class="n">Naive intensity: generated</th><th class="n">Model: gen + rec + sold</th><th class="n">Naive: gen + rec + sold</th></tr>
      ${sum.production.filter(s => String(s.variant).includes("10.80")).map(s => `<tr><td>${esc(s.set.replace("FY2023-24 from the ", ""))}</td><td>${esc(s.stream)}</td><td class="n"><b>${p(s.normal_generated)}</b></td><td class="n">${p(s.naive_generated)}</td><td class="n">${p(s.naive_intensity_generated)}</td><td class="n">${p(s.normal_all3)}</td><td class="n">${p(s.naive_all3)}</td></tr>`).join("")}</table></div>
      <p class="note">Slag generation is predicted within 0.3-13.6% per year, but no better than carrying the last calibration year forward. Two years are too few to claim skill.</p>${src("production")}</div>
    <div class="card"><div class="ct"><span>3. Plausibility: slag per tonne vs Indian Minerals Yearbook 2018</span>${tag("DERIVED")}</div>
      <p class="small" style="margin-top:0">A plausibility check, not accuracy. Bands from IMYB 2018 (Part II), 'Slag - Iron and Steel', p. 16-2: BF 300-540 kg per t pig or crude iron (hot metal used, assumed equivalent); steel slag 150-200 kg per t liquid steel (crude steel used, assumed equivalent).</p>
      <div class="scroll"><table><tr><th>FY</th><th>Stream</th><th>Slag version</th><th>Per</th><th class="n">kg/t</th><th>Within band</th></tr>
      ${(D.plausibility || []).map(r => `<tr><td>${esc(r.fy)}</td><td>${esc(r.stream)}</td><td class="small">${esc(r.slag_version)}</td><td class="small">${esc(r.production_basis)} ${esc(r.production_t != null ? int(r.production_t) + " t" : "")}</td><td class="n">${num(r.kg_per_t, 1)}</td><td>${yn(r.within_band)}</td></tr>`).join("")}</table></div>${src("plausibility")}</div>
    <div class="card"><div class="ct"><span>4. Energy forecast: held-out final 20% only</span></div>
      <p class="small" style="margin-top:0">UCI Steel Industry Energy Consumption data (DAEWOO Steel, South Korea): a different plant from the slag data.</p>
      <div class="scroll"><table><tr><th>Model</th><th class="n">MAE (kWh)</th><th class="n">RMSE (kWh)</th></tr>${(D.energy || []).map(r => `<tr><td>${esc(r.model)}</td><td class="n">${num(r.mae_kwh, 3)}</td><td class="n">${num(r.rmse_kwh, 3)}</td></tr>`).join("")}</table></div>${src("energy")}</div>
    <div class="card" style="border:1px dashed var(--alert)"><div class="ct"><span>5. POST-HOC exercise, not a validation</span></div>
      <p class="small" style="margin-top:0"><b>The trend model below was chosen after seeing the validation results, so it is not an independent test and is kept apart from sections 1-2.</b> Each year from FY2022-23 is predicted from earlier years only.</p>
      <div class="scroll"><table><tr><th>History</th><th>Stream</th><th>Measure</th><th class="n">Linear trend</th><th class="n">Average share</th><th class="n">Last year's share</th></tr>
      ${sum.posthoc.filter(s => s.measure !== "sold").map(s => `<tr><td>${esc(s.history)}</td><td>${esc(s.stream)}</td><td>${esc(s.measure === "both" ? "recycled + sold" : s.measure)}</td><td class="n">${p(s.trend_mape)}</td><td class="n">${p(s.stationary_mape)}</td><td class="n">${p(s.naive_mape)}</td></tr>`).join("")}</table></div>
      <p class="note">For LD the trend overshoots below zero after its first year; last year's share is the best simple predictor here.</p>${src("posthoc")}</div></div>`;
}

async function renderView() {
  let html = "";
  try {
    if (S.view === "overview") html = viewOverview();
    else if (S.view === "flow") html = await viewFlow();
    else if (S.view === "energy") html = await viewEnergy();
    else if (S.view === "lab") html = viewLab();
    else if (S.view === "decisions") html = viewDecisions();
    else if (S.view === "records") html = await viewRecords();
    else if (S.view === "consistency") html = await viewConsistency();
    else if (S.view === "simval") html = await viewSimval();
    else html = await viewSection(S.view);
  } catch (e) { return fail(e); }
  const keep = window.scrollY, changed = S.lastView !== S.view;
  $("view").innerHTML = html; S.lastView = S.view;
  drawCharts();
  if (S.view === "lab") bindLab();
  const an = $("anim"); if (an) an.onchange = () => { S.noanim = !an.checked; renderView(); };
  window.scrollTo(0, changed ? 0 : keep);
}
function setTitle() { const t = TITLES[S.view] || TITLES.overview; $("ptitle").textContent = t[0]; $("psub").textContent = t[1]; document.title = t[0] + " | CircuLoop"; }

/* ------------------------------------------------------------ interactions */
function go(view) { if (location.hash.slice(1) === view) route(); else location.hash = view; }
function route() {
  const v = location.hash.slice(1); S.view = TITLES[v] ? v : "overview"; setTitle(); renderNav(); renderView();
}
window.addEventListener("hashchange", route);

function bindLab() {
  const L = S.lab; let t;
  const upd = () => { L.gen = +$("s-gen").value; L.buy = +$("s-buy").value; L.rec = +$("s-rec").value;
    $("o-gen").textContent = L.gen + "%"; $("o-buy").textContent = L.buy + "%"; $("o-rec").textContent = L.rec + "%";
    clearTimeout(t); t = setTimeout(() => runLab().catch(fail), 90); };
  ["s-gen", "s-buy", "s-rec"].forEach(i => $(i).addEventListener("input", upd));
  $("labReset").onclick = () => { L.gen = L.buy = L.rec = 0; renderView(); };
  runLab().catch(fail);
}

document.addEventListener("click", ev => {
  const t = ev.target.closest("[data-view],[data-flow],[data-lab],[data-act],[data-cons],#clearLog,.node"); if (!t) return;
  if (t.dataset.cons) { S.consSel = t.dataset.cons; renderView(); return; }
  if (t.dataset.act) {
    const a = ACTS[t.dataset.act]; if (!a) return;
    S.decisions[a.id] = t.dataset.dec;
    S.log.unshift({decision:t.dataset.dec, text:a.text, section:a.section || "", priority:a.priority, time:new Date().toLocaleTimeString("en-IN", {hour:"2-digit", minute:"2-digit"})});
    renderBand(); renderView(); return;
  }
  if (t.id === "clearLog") { S.log = []; renderView(); return; }
  if (t.dataset.lab) { S.lab.sid = t.dataset.lab; if (S.view === "lab") { renderView(); } else go("lab"); return; }
  if (t.dataset.flow || t.classList.contains("node")) { S.flowSel = t.dataset.flow; renderView(); return; }
  if (t.dataset.view) go(t.dataset.view);
});
document.addEventListener("keydown", ev => { if ((ev.key === "Enter" || ev.key === " ") && ev.target.classList && ev.target.classList.contains("node")) { ev.preventDefault(); S.flowSel = ev.target.dataset.flow; renderView(); } });

async function loadReading(i) {
  S.idx = Math.max(0, Math.min(S.max - 1, i)); S.busy = true;
  try {
    const [ser, exp] = await Promise.all([api(`/api/series?end=${S.idx}&n=96`), api(`/api/explain/${S.idx}`)]);
    S.ser = ser; S.exp = exp;
    $("whenTime").textContent = exp.time.slice(0, 16); $("whenIdx").textContent = `Reading ${int(S.idx)} of ${int(S.max)}`; $("slider").value = S.idx;
    renderBand();
    if (S.view === "overview" || S.view === "energy") await renderView();
  } finally { S.busy = false; }
}
function setPlaying(on) {
  S.playing = on; $("play").textContent = on ? "Pause" : "Play"; clearInterval(S.timer);
  if (on) S.timer = setInterval(() => { if (!S.busy) loadReading(S.idx + 1).catch(() => {}); }, 3500);
}
$("prev").onclick = () => { setPlaying(false); loadReading(S.idx - 1).catch(fail); };
$("next").onclick = () => { setPlaying(false); loadReading(S.idx + 1).catch(fail); };
$("play").onclick = () => setPlaying(!S.playing);
$("slider").oninput = e => { setPlaying(false); loadReading(+e.target.value).catch(fail); };
let rz; window.addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(drawCharts, 150); });

/* -------------------------------------------------------------------- chat */
function addMsg(who, text, extra) {
  S.chat.push({who, text, extra});
  $("msgs").innerHTML = S.chat.map(m => `<div class="m ${m.who}">${esc(m.text)}${m.extra ? `<small>${esc(m.extra)}</small>` : ""}</div>`).join("");
  $("msgs").scrollTop = $("msgs").scrollHeight;
}
function setChips(list) { $("chips").innerHTML = list.map(q => `<button class="chip" type="button">${esc(q)}</button>`).join(""); }
async function ask(q) {
  q = q.trim(); if (!q) return;
  addMsg("me", q); $("chatIn").value = "";
  try { const r = await api("/api/chat", {message:q, index:S.idx}); addMsg("bot", r.answer, r.intent ? "Topic: " + r.intent.replace("_", " ") : ""); setChips(r.suggestions); }
  catch (e) { addMsg("bot", "I could not reach the server. Check that it is running."); }
}
$("chatFab").onclick = () => { $("chat").hidden = false; $("chatIn").focus();
  if (!S.chat.length) { addMsg("bot", "Hello. I answer from the values on this dashboard: the energy forecast, the slag records, circularity figures, recommended actions and what-if changes. I am a question-matching assistant, not a general chatbot."); setChips(["Give me a summary", "What should I do?", "Why is LD slag flagged?", "What if we lose 30% of buyers?"]); } };
$("chatClose").onclick = () => { $("chat").hidden = true; };
$("chatForm").onsubmit = e => { e.preventDefault(); ask($("chatIn").value); };
$("chips").onclick = e => { const c = e.target.closest(".chip"); if (c) ask(c.textContent); };
document.addEventListener("keydown", e => { if (e.key === "Escape") $("chat").hidden = true; });

/* ------------------------------------------------------------------- start */
(async function start() {
  try {
    S.ov = await api("/api/overview"); S.hourly = await api("/api/hourly");
    S.max = S.ov.readings; $("slider").max = S.max - 1;
    await loadReading(S.idx);
    route();
    setPlaying(true);
  } catch (e) { fail(e); }
})();
