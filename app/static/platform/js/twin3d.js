// Small 3D scene for the Twin view (no library): industrial shapes by part type, a camera (plan = isometric,
// orbit = perspective), flat shading and painter's-algorithm depth order. Shapes are ILLUSTRATIVE by part type
// (model_part name, else node type); positions are the catalogue's drawing hints. Nothing here reads data values except
// the heap height of a storage part, which shows its stock relative to its own highest level (a drawing scale).

const LIGHT = norm([-0.45, -0.55, 0.7]);
function norm(v) { const l = Math.hypot(...v) || 1; return v.map(x => x / l); }
function sub(a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
function cross(a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
function shade(hex, k) {
  const n = parseInt(hex.slice(1), 16);
  const c = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map(x => Math.max(0, Math.min(255, Math.round(x * k))));
  return "#" + c.map(x => x.toString(16).padStart(2, "0")).join("");
}

// ------------------------------------------------------------------ primitives (faces in world units, z up)
function quad(a, b, c, d, color) { return { pts: [a, b, c, d], color }; }
function box(cx, cy, z0, w, d, h, color) {
  const x0 = cx - w / 2, x1 = cx + w / 2, y0 = cy - d / 2, y1 = cy + d / 2, z1 = z0 + h;
  return [quad([x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1], color),
    quad([x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], color), quad([x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1], color),
    quad([x1, y1, z0], [x0, y1, z0], [x0, y1, z1], [x1, y1, z1], color), quad([x0, y1, z0], [x0, y0, z0], [x0, y0, z1], [x0, y1, z1], color)];
}
function prism(cx, cy, z0, r, h, color, rTop = r, sides = 10) {
  const f = [], top = [];
  for (let i = 0; i < sides; i++) {
    const a0 = (2 * Math.PI * i) / sides, a1 = (2 * Math.PI * (i + 1)) / sides;
    const p = (a, rr, z) => [cx + rr * Math.cos(a), cy + rr * Math.sin(a), z];
    f.push(quad(p(a0, r, z0), p(a1, r, z0), p(a1, rTop, z0 + h), p(a0, rTop, z0 + h), color));
    top.push(p(a0, rTop, z0 + h));
  }
  f.push({ pts: top, color });
  return f;
}
function gable(cx, cy, z0, w, d, h, roofH, wall, roof) {        // hall with a pitched roof (ridge along x)
  const x0 = cx - w / 2, x1 = cx + w / 2, y0 = cy - d / 2, y1 = cy + d / 2, z1 = z0 + h, zr = z1 + roofH;
  return [quad([x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], wall), quad([x1, y1, z0], [x0, y1, z0], [x0, y1, z1], [x1, y1, z1], wall),
    { pts: [[x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, cy, zr], [x1, y0, z1]], color: wall },
    { pts: [[x0, y1, z0], [x0, y0, z0], [x0, y0, z1], [x0, cy, zr], [x0, y1, z1]], color: wall },
    quad([x0, y0, z1], [x1, y0, z1], [x1, cy, zr], [x0, cy, zr], roof), quad([x1, y1, z1], [x0, y1, z1], [x0, cy, zr], [x1, cy, zr], roof)];
}
function heap(cx, cy, r, h, color) {
  const f = [], n = 9;
  for (let i = 0; i < n; i++) {
    const a0 = (2 * Math.PI * i) / n, a1 = (2 * Math.PI * (i + 1)) / n;
    f.push({ pts: [[cx + r * Math.cos(a0), cy + r * Math.sin(a0), 0], [cx + r * Math.cos(a1), cy + r * Math.sin(a1), 0], [cx, cy, h]], color });
  }
  return f;
}
const chimney = (cx, cy, z0, h) => prism(cx, cy, z0, 0.55, h, "#9b8f86", 0.45, 6);
// a banded stack: red and white segments, as on steelworks chimneys (decoration only)
function stack(cx, cy, z0, h, r = 0.6) {
  const f = [], n = 6, seg = h / n;
  for (let i = 0; i < n; i++) f.push(...prism(cx, cy, z0 + i * seg, r - 0.12 * (i / n), seg, i % 2 ? "#e6e1da" : "#a8433b", r - 0.12 * ((i + 1) / n), 8));
  return f;
}
// a straight tube between two points (pipes, conveyor galleries); sides = 4 gives a box gallery
function tube(p0, p1, r, color, sides = 6) {
  const d = sub(p1, p0), up = Math.abs(d[2]) / (Math.hypot(...d) || 1) > 0.9 ? [1, 0, 0] : [0, 0, 1];
  const u = norm(cross(d, up)), v = norm(cross(d, u)), f = [];
  const ring = (p, a) => [p[0] + r * (Math.cos(a) * u[0] + Math.sin(a) * v[0]), p[1] + r * (Math.cos(a) * u[1] + Math.sin(a) * v[1]), p[2] + r * (Math.cos(a) * u[2] + Math.sin(a) * v[2])];
  for (let i = 0; i < sides; i++) {
    const a0 = (2 * Math.PI * i) / sides + Math.PI / sides, a1 = (2 * Math.PI * (i + 1)) / sides + Math.PI / sides;
    f.push(quad(ring(p0, a0), ring(p0, a1), ring(p1, a1), ring(p1, a0), color));
  }
  return f;
}
// a dark window band on the two walls that face +x and +y, slightly proud of the wall
function windows(cx, cy, w, d, z, hb, color = "#3d4852") {
  const x1 = cx + w / 2 + 0.03, y1 = cy + d / 2 + 0.03, x0 = cx - w / 2, y0 = cy - d / 2;
  return [quad([x1, y0 + 0.4, z], [x1, y1 - 0.4, z], [x1, y1 - 0.4, z + hb], [x1, y0 + 0.4, z + hb], color),
    quad([x1 - 0.4, y1, z], [x0 + 0.4, y1, z], [x0 + 0.4, y1, z + hb], [x1 - 0.4, y1, z + hb], color)];
}
function hall(cx, cy, w, d, h, roofH, wall, roof) {          // gabled hall with window bands and a roof monitor
  return [...gable(cx, cy, 0, w, d, h, roofH, wall, roof), ...windows(cx, cy, w, d, h * 0.55, h * 0.18),
    ...gable(cx, cy, h + roofH * 0.55, w * 0.6, d * 0.22, roofH * 0.35, roofH * 0.25, wall, roof)];
}
function cone(cx, cy, z0, r, h, color) { return heap(cx, cy, r, h, color).map(f => ({ ...f, pts: f.pts.map(p => [p[0], p[1], p[2] + z0]) })); }

// ------------------------------------------------------------------ shapes by part
const C = { wall: "#8f99a3", roof: "#56616c", rust: "#8a5a40", steel: "#6f7a85", concrete: "#b5afa4", tank: "#7f97ab", slag: "#5d5853",
  ldslag: "#6e6258", scrap: "#7c6a55", water: "#5f8fb0", green: "#7a8a66", rail: "#5b5148", pipe: "#8d8f8a" };

// a family that needs data: the same shape, all grey (the viewer draws no flow or number for it)
export function ghostShape(node) {
  const s = partShape(node, 0.3);
  return { faces: s.faces.map(f => ({ ...f, color: "#c9cdd2" })), top: s.top };
}

export function partShape(node, heapLevel) {
  const { x, y } = node, mp = node.model_part || "";
  const hh = 1.5 + 5 * (heapLevel ?? 0.4);
  let faces, top;
  if (mp === "blast_furnace") {
    faces = [...box(x + 2.2, y + 2.6, 0, 6, 3.2, 3.5, C.wall), ...windows(x + 2.2, y + 2.6, 6, 3.2, 1.8, 0.7),        // cast house
      ...prism(x, y, 0, 2.4, 11, C.rust, 1.6, 12), ...prism(x, y, 11, 1.2, 3, C.steel, 0.8),                          // furnace shell and top
      ...tube([x, y, 13.5], [x - 3, y - 3, 13], 0.35, C.pipe), ...tube([x - 3, y - 3, 13], [x - 4, y - 4, 4], 0.35, C.pipe), // downcomer
      ...prism(x - 4, y - 4, 0, 1.1, 4, C.steel, 1.1, 10), ...cone(x - 4, y - 4, 4, 1.1, 1, C.steel),                   // dust catcher
      ...[[3.8, -2], [3.8, 0.3], [-3.6, 1.8]].flatMap(([dx, dy]) => [...prism(x + dx, y + dy, 0, 1.0, 8.5, C.steel, 1.0, 10), ...cone(x + dx, y + dy, 8.5, 1.0, 1.1, C.steel)]), // stoves
      ...tube([x + 3.8, y - 2, 6], [x + 3.8, y + 0.3, 6], 0.25, C.pipe), ...stack(x + 5.6, y - 3.4, 0, 13, 0.5)];
    top = 14;
  } else if (mp === "bof_converter" || mp === "rolling_mill" || mp === "reheating_furnace") {
    const w = mp === "rolling_mill" ? 13 : 10, d = mp === "rolling_mill" ? 4.5 : 5.5;
    faces = [...hall(x, y, w, d, 6.5, 2, C.wall, C.roof), ...stack(x + w / 2 - 1, y - d / 2 - 0.8, 0, mp === "bof_converter" ? 15 : 11)];
    if (mp === "bof_converter") faces.push(...box(x - w / 2 - 1.2, y, 0, 2.4, 3, 9, C.steel), ...windows(x - w / 2 - 1.2, y, 2.4, 3, 5, 1.5)); // gas cleaning tower
    if (mp === "reheating_furnace") faces.push(...box(x + w / 2 + 1, y, 0, 2, 2.4, 3, C.rust));
    top = mp === "bof_converter" ? 15 : 11;
  } else if (mp === "coke_oven") {
    faces = [...box(x, y, 0, 11, 3, 4.2, C.rust),
      ...Array.from({ length: 9 }, (_, i) => quad([x - 5 + i * 1.2, y + 1.53, 0.4], [x - 4.6 + i * 1.2, y + 1.53, 0.4], [x - 4.6 + i * 1.2, y + 1.53, 3.8], [x - 5 + i * 1.2, y + 1.53, 3.8], "#4a3a32")), // oven doors
      ...box(x, y, 4.2, 11, 1.2, 0.6, C.steel), ...stack(x + 6.6, y, 0, 15, 0.6), ...box(x - 7, y + 0.5, 0, 1.8, 1.8, 7, C.concrete)];  // quench tower
    top = 15;
  } else if (mp === "sinter_plant" || mp === "pellet_plant") {
    faces = [...hall(x, y, 11, 4.5, 5.5, 1.6, C.wall, C.roof), ...stack(x - 4, y + 2.4, 0, 12, 0.55),
      ...tube([x + 5.5, y, 4], [x + 10, y + 3, 1.2], 0.55, C.steel, 4)];                                             // conveyor gallery
    top = 12;
  } else if (mp === "power_plant") {
    const tower = [];
    const rings = [[2.9, 0], [2.3, 2.5], [1.9, 5], [2.0, 6.5], [2.2, 7.5]];                                          // a curved cooling tower
    for (let i = 0; i < rings.length - 1; i++) tower.push(...prism(x + 6, y + 2.5, rings[i][1], rings[i][0], rings[i + 1][1] - rings[i][1], C.concrete, rings[i + 1][0], 14));
    faces = [...box(x, y, 0, 7, 4.5, 6, C.concrete), ...windows(x, y, 7, 4.5, 3, 1.2), ...box(x - 5, y, 0, 3, 4, 4, C.wall),
      ...stack(x + 1, y - 1, 6, 11), ...stack(x - 1.5, y - 1, 6, 11), ...tower];
    top = 17;
  } else if (mp === "gas_holder") {
    faces = [...prism(x, y, 0, 2.6, 8, C.green, 2.6, 16), ...prism(x, y, 8, 2.75, 0.4, C.steel, 2.75, 16), ...cone(x, y, 8.4, 2.6, 0.8, C.green),
      ...[0, 1, 2, 3].flatMap(i => tube([x + 2.75 * Math.cos(i * 1.57), y + 2.75 * Math.sin(i * 1.57), 0], [x + 2.75 * Math.cos(i * 1.57), y + 2.75 * Math.sin(i * 1.57), 8.4], 0.12, C.steel, 4))];
    top = 9.2;
  } else if (mp === "water_treatment_plant") {
    faces = [...prism(x - 2.2, y, 0, 2, 1.6, C.water, 2, 16), ...prism(x - 2.2, y, 1.6, 2.15, 0.2, C.concrete, 2.15, 16),
      ...prism(x + 2.2, y + 0.6, 0, 1.6, 1.6, C.water, 1.6, 16), ...prism(x + 2.2, y + 0.6, 1.6, 1.75, 0.2, C.concrete, 1.75, 16),
      ...box(x, y - 3.2, 0, 3.4, 2, 2.6, C.concrete), ...windows(x, y - 3.2, 3.4, 2, 1.2, 0.6), ...tube([x - 2.2, y, 1], [x + 2.2, y + 0.6, 1], 0.2, C.pipe)];
    top = 3;
  } else if (mp === "slag_yard" || mp === "scrap_yard" || mp === "refractory_store" || node.type === "storage") {
    const col = mp === "scrap_yard" ? C.scrap : mp === "refractory_store" ? C.concrete : node.label && /ld|bof|steel/i.test(node.label) ? C.ldslag : C.slag;
    faces = [...box(x, y, 0, 9, 6.5, 0.25, C.concrete), ...heap(x - 0.8, y, 3.1, hh, col),
      ...box(x, y + 3.9, 0.05, 9.5, 0.25, 0.15, C.rail), ...box(x, y + 4.7, 0.05, 9.5, 0.25, 0.15, C.rail),           // rail track
      ...prism(x + 3.4, y - 2.2, 0, 0.5, 3, C.steel, 0.5, 6), ...tube([x + 3.4, y - 2.2, 3], [x - 0.4, y - 0.5, hh + 0.8], 0.25, C.steel, 4)]; // stacker boom
    top = Math.max(hh, 3.6);
  } else if (mp === "slag_granulation_unit" || mp === "gas_cleaning_plant" || mp === "waste_heat_recovery_unit" || mp === "acid_regeneration_plant" || mp === "chemical_store") {
    faces = [...box(x - 1, y, 0, 4.5, 3.5, 4, C.wall), ...windows(x - 1, y, 4.5, 3.5, 2, 0.8), ...prism(x + 2.6, y, 0, 1.3, 6, C.tank, 1.3, 12),
      ...cone(x + 2.6, y, 6, 1.3, 0.6, C.tank), ...tube([x + 1.2, y, 4.5], [x + 2.6, y, 5.5], 0.2, C.pipe)];
    top = 6.6;
  } else if (node.type === "route") {                       // a destination with no specific shape: dispatch shed
    faces = [...gable(x, y, 0, 5.5, 3.5, 3, 1.2, C.concrete, C.roof), ...windows(x, y, 5.5, 3.5, 1.4, 0.6)]; top = 4.2;
  } else {                                                   // a process with no specific shape: generic plant hall
    faces = [...hall(x, y, 8, 4.5, 5, 1.6, C.wall, C.roof), ...stack(x + 2.8, y - 1.2, 0, 10, 0.5)];
    top = 10;
  }
  return { faces, top };
}

// ------------------------------------------------------------------ site layout (illustrative)
// A typical integrated steelworks arranged west to east along the process route: coke ovens and sinter (raw-material side),
// blast furnace with its gas cleaning and slag granulation, steel melt shop with its scrap and LD slag areas, then rolling;
// power plant and gas holder to the north, water treatment to the south. NOT the real plant plan: a drawing arrangement.
export const SITE = {
  coke_oven: [16, 24], waste_heat_recovery_unit: [27, 14], sinter_plant: [20, 42], pellet_plant: [13, 58],
  gas_cleaning_plant: [34, 28], blast_furnace: [38, 44], slag_granulation_unit: [41, 60], slag_yard: [36, 76],
  gas_holder: [52, 22], power_plant: [68, 16], bof_converter: [60, 44], scrap_yard: [58, 62], refractory_store: [70, 62],
  reheating_furnace: [78, 30], rolling_mill: [84, 44], acid_regeneration_plant: [90, 60], chemical_store: [90, 72],
  water_treatment_plant: [80, 84] };
// Nodes are moved to the site plan by model_part. A stock sits beside its producer; a destination with no part of its own
// goes to a dispatch area along the southern rail line; two parts on one spot are spread apart. Only drawing positions change.
export function siteLayout(nodes) {
  const pos = {}, used = new Map(), out = [];
  const place = (n, xy) => {
    let [px, py] = xy, k = `${Math.round(px)},${Math.round(py)}`, i = 0;
    while (used.has(k) && i < 8) { i++; px = xy[0] + 9 * Math.ceil(i / 2) * (i % 2 ? 1 : -1); k = `${Math.round(px)},${Math.round(py)}`; }
    used.set(k, true);
    const m = { ...n, x: Math.max(2, Math.min(98, px)), y: Math.max(2, Math.min(98, py)) };
    pos[n.id] = [m.x, m.y]; out.push(m);
  };
  const isStock = n => String(n.id).startsWith("stock:");
  nodes.filter(n => !isStock(n) && SITE[n.model_part]).forEach(n => place(n, SITE[n.model_part]));
  let dock = 0;
  nodes.filter(n => !isStock(n) && !SITE[n.model_part]).forEach(n => place(n, [14 + 12 * (dock++ % 7), 93 - 10 * Math.floor(dock / 8)]));
  nodes.filter(isStock).forEach(n => {
    const p = pos[`src:${String(n.id).slice(6)}`];
    place(n, p ? [p[0] + 1, p[1] + 13] : [n.x, n.y]);
  });
  return out;
}

// ------------------------------------------------------------------ camera
// cam = {yaw (deg), pitch (deg), persp (bool), dist}. World x, y in 0..100 are centred on (50, 50).
export function makeProjector(cam) {
  const ya = (cam.yaw * Math.PI) / 180, pa = (cam.pitch * Math.PI) / 180;
  const cy = Math.cos(ya), sy = Math.sin(ya), cp = Math.cos(pa), sp = Math.sin(pa);
  const toView = p => {
    const X = p[0] - 50, Y = p[1] - 50, Z = p[2];
    const xr = X * cy - Y * sy, yr = X * sy + Y * cy;
    return { sx: xr, up: yr * sp + Z * cp, depth: yr * cp - Z * sp };
  };
  const project = p => {
    const v = toView(p);
    const k = cam.persp ? (cam.dist * 9) / (cam.dist + v.depth) : 9;
    return { x: v.sx * k, y: -v.up * k, depth: v.depth };
  };
  // a face is visible when its outward normal points towards the camera (convex shapes)
  const facing = f => {
    const n = cross(sub(f.pts[1], f.pts[0]), sub(f.pts[2], f.pts[0]));
    const vy = n[0] * sy + n[1] * cy;                       // normal in yawed coordinates
    return -(vy * cp - n[2] * sp) > -1e-9;
  };
  const light = f => {
    const n = norm(cross(sub(f.pts[1], f.pts[0]), sub(f.pts[2], f.pts[0])));
    return 0.55 + 0.5 * Math.max(0, n[0] * LIGHT[0] + n[1] * LIGHT[1] + n[2] * LIGHT[2]);
  };
  return { project, facing, light };
}

export function faceSvg(f, pr) {
  const ps = f.pts.map(pr.project);
  return { points: ps.map(p => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" "), depth: ps.reduce((a, p) => a + p.depth, 0) / ps.length,
    fill: shade(f.color, pr.light(f)) };
}
