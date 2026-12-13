// Plain SVG line chart with an optional band per series. Values come from API responses only.
// series: [{label, color, dashed, points: [{x: label, median, lo, hi}]}]; x labels are shared and ordered.
import { fmtNum } from "./format.js";

const NS = "http://www.w3.org/2000/svg";
function s(tag, attrs = {}, ...kids) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== null && v !== undefined) el.setAttribute(k, String(v));
  kids.flat().forEach(k => el.append(k instanceof Node ? k : document.createTextNode(String(k))));
  return el;
}

export function lineChart({ xs, series, unit, title, height = 260, floorZero = false }) {
  const W = 760, H = height, L = 72, R = 48, T = 16, B = 40;
  const vals = series.flatMap(se => se.points.flatMap(p => [p.median, p.lo, p.hi])).filter(v => typeof v === "number" && Number.isFinite(v));
  let lo = Math.min(...vals), hi = Math.max(...vals);
  if (floorZero) lo = Math.min(0, lo);
  if (!(hi > lo)) { hi = lo + 1; }
  const pad = (hi - lo) * 0.08; lo = floorZero ? Math.max(0, lo - pad) : lo - pad; hi += pad;
  const X = i => L + (xs.length > 1 ? (i * (W - L - R)) / (xs.length - 1) : (W - L - R) / 2);
  const Y = v => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", style: `max-width:${W}px`, role: "img", "aria-label": title || "line chart" });
  for (let k = 0; k <= 4; k++) {
    const v = lo + ((hi - lo) * k) / 4;
    svg.append(s("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: "#d5dde5" }),
      s("text", { x: L - 6, y: Y(v) + 4, "text-anchor": "end", "font-size": 11, fill: "#4f5d6b" }, fmtNum(v)));
  }
  svg.append(s("text", { x: 4, y: 12, "font-size": 11, fill: "#4f5d6b" }, unit ? `unit: ${unit}` : "unit not given"));
  xs.forEach((x, i) => svg.append(s("text", { x: X(i), y: H - B + 16, "text-anchor": "middle", "font-size": 11, fill: "#4f5d6b" }, x)));
  for (const se of series) {
    const idx = se.points.map(p => ({ i: xs.indexOf(p.x), ...p })).filter(p => p.i >= 0);
    const band = idx.filter(p => Number.isFinite(p.lo) && Number.isFinite(p.hi));
    if (band.length > 1) {
      const d = band.map((p, n) => `${n ? "L" : "M"}${X(p.i)},${Y(p.hi)}`).join("") + band.slice().reverse().map(p => `L${X(p.i)},${Y(p.lo)}`).join("") + "Z";
      svg.append(s("path", { d, fill: se.color, "fill-opacity": 0.15, stroke: "none" }));
    }
    const line = idx.filter(p => Number.isFinite(p.median));
    if (line.length) {
      svg.append(s("path", { d: line.map((p, n) => `${n ? "L" : "M"}${X(p.i)},${Y(p.median)}`).join(""), fill: "none", stroke: se.color,
        "stroke-width": 2, "stroke-dasharray": se.dashed ? "6 4" : null }));
      line.forEach(p => svg.append(s("circle", { cx: X(p.i), cy: Y(p.median), r: 3, fill: se.color },
        s("title", {}, `${se.label}, ${p.x}: ${fmtNum(p.median)}${unit ? " " + unit : ""}${Number.isFinite(p.lo) ? ` (5th to 95th percentile: ${fmtNum(p.lo)} to ${fmtNum(p.hi)})` : ""}`))));
    }
  }
  return svg;
}
