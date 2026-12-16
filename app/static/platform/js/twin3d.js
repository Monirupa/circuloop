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

// ------------------------------------------------------------------ shapes by part
const C = { wall: "#8f99a3", roof: "#56616c", rust: "#8a5a40", steel: "#6f7a85", concrete: "#b5afa4", tank: "#7f97ab", slag: "#5d5853",
  ldslag: "#6e6258", scrap: "#7c6a55", water: "#5f8fb0", green: "#7a8a66" };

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
    faces = [...prism(x, y, 0, 2.4, 11, C.rust, 1.6), ...prism(x, y, 11, 1.2, 3, C.steel, 0.8),
      ...prism(x + 3.6, y - 1.6, 0, 1.0, 9, C.steel), ...prism(x + 3.6, y + 0.6, 0, 1.0, 9, C.steel), ...prism(x - 3.4, y + 1.6, 0, 1.0, 9, C.steel)];
    top = 14;
  } else if (mp === "bof_converter" || mp === "rolling_mill" || mp === "reheating_furnace") {
    faces = [...gable(x, y, 0, 9, 5, 6, 2, C.wall, C.roof), ...chimney(x + 3, y - 1.2, 8, 7)];
    top = 15;
  } else if (mp === "coke_oven") {
    faces = [...box(x, y, 0, 10, 3, 4, C.rust), ...chimney(x + 5.8, y, 0, 14)];
    top = 14;
  } else if (mp === "sinter_plant" || mp === "pellet_plant") {
    faces = [...gable(x, y, 0, 10, 4.5, 5, 1.6, C.wall, C.roof), ...chimney(x - 3.5, y + 1.6, 6.6, 9)];
    top = 15.6;
  } else if (mp === "power_plant") {
    faces = [...box(x, y, 0, 6, 4.5, 6, C.concrete), ...chimney(x + 1, y - 1, 6, 10), ...chimney(x - 1.4, y - 1, 6, 10),
      ...prism(x + 5.5, y + 2.5, 0, 2.6, 7, C.concrete, 1.7, 12)];
    top = 16;
  } else if (mp === "gas_holder") {
    faces = prism(x, y, 0, 2.6, 8, C.green, 2.6, 14); top = 8;
  } else if (mp === "water_treatment_plant") {
    faces = [...prism(x - 2, y, 0, 2, 1.6, C.water, 2, 14), ...prism(x + 2.2, y + 0.6, 0, 1.6, 1.6, C.water, 1.6, 14), ...box(x, y - 3, 0, 3, 2, 2.5, C.concrete)];
    top = 3;
  } else if (mp === "slag_yard" || mp === "scrap_yard" || mp === "refractory_store" || node.type === "storage") {
    const col = mp === "scrap_yard" ? C.scrap : mp === "refractory_store" ? C.concrete : node.label && /ld|bof|steel/i.test(node.label) ? C.ldslag : C.slag;
    faces = [...box(x, y, 0, 8, 6, 0.25, C.concrete), ...heap(x, y, 3.1, hh, col)];
    top = hh;
  } else if (mp === "slag_granulation_unit" || mp === "gas_cleaning_plant" || mp === "waste_heat_recovery_unit" || mp === "acid_regeneration_plant" || mp === "chemical_store") {
    faces = [...box(x - 1, y, 0, 4, 3.5, 4, C.wall), ...prism(x + 2.4, y, 0, 1.3, 5.5, C.tank)];
    top = 5.5;
  } else if (node.type === "route") {                       // a destination with no specific shape: small warehouse
    faces = gable(x, y, 0, 5, 3.5, 3, 1.2, C.concrete, C.roof); top = 4.2;
  } else {                                                   // a process with no specific shape: generic plant hall
    faces = [...gable(x, y, 0, 7, 4.5, 5, 1.6, C.wall, C.roof), ...chimney(x + 2.4, y - 1, 6.6, 6)];
    top = 12.6;
  }
  return { faces, top };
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
