// Friendly names. Ids from the APIs (bf_slag:bf_slag, Unit:BF, Use:Sold, proc:x, mat:y, r12) become plain labels built
// from the catalogue (GET /api/platform/catalogue) and the id's own text; the raw id is kept for tooltips and the drawer.
import { getJSON } from "./api.js";

let FAM = null;   // family id -> catalogue name
export async function loadNames() {
  if (!FAM) {
    const cat = await getJSON("/api/platform/catalogue");
    FAM = Object.fromEntries(cat.families.map(f => [f.id, f.name]));
    for (const f of cat.families) for (const r of f.reuse_routes) FAM[r.id] = r.name;
  }
  return FAM;
}
export function famName(id) { return (FAM && FAM[id]) || plain(id); }

function plain(s) { return String(s ?? "").replace(/_/g, " ").trim(); }

// "bf_slag:bf_slag" -> "Blast furnace slag"; "bf_slag:ld_slag" -> "Blast furnace slag: ld slag"
export function streamName(key) {
  const m = String(key ?? "").match(/^([a-z0-9_]+):([a-z0-9_]+)$/);
  if (!m || !FAM || !(m[1] in FAM)) return plain(key);
  return m[1] === m[2] ? FAM[m[1]] : `${FAM[m[1]]}: ${plain(m[2])}`;
}

// Node ids and labels in the network and Sankey
const BOUNDARY = { "boundary:unexplained_excess": "More recorded than produced", "boundary:unaccounted": "Not accounted for" };
export function nodeName(id, label) {
  if (BOUNDARY[id]) return BOUNDARY[id];
  const raw = String(label ?? id ?? "");
  const pid = String(id ?? "").replace(/^(proc|mat|family|route):/, "");
  if (FAM && FAM[pid]) return FAM[pid];
  const m = raw.match(/^(Use|Unit|Stock)\s*:\s*(.+)$/i);
  if (m) return m[1].toLowerCase() === "unit" ? `${m[2]} unit` : m[1].toLowerCase() === "stock" ? `${m[2]} stock` : plain(m[2]);
  return plain(raw);
}
export const BOUNDARY_NOTE = "“More recorded than produced” and “Not accounted for” are DERIVED balance terms, not plant units: " +
  "the difference between what the upload says was produced and what it says went to destinations.";

// Replace stream ids inside API text with friendly names (raw text kept by the caller in a tooltip).
export function friendlyText(s) {
  if (!FAM) return String(s ?? "");
  return String(s ?? "").replace(/\b([a-z0-9_]+):([a-z0-9_]+)\b/g, (all, a) => (a in FAM ? streamName(all) : all));
}

// Plain wording for the simulation's "not modelled" reasons, for display only. The API keeps its own text (and the key
// "not_modelled"); the reason itself is never dropped.
const REASON = [
  [/^not modell?ed: data needed$/i, "needs data: the upload has no figures for this family"],
  [/^no destinations reported: routing not modell?ed \(generation only\)$/i, "only the generated quantity is reported; where it went is not, so its routing can't be simulated yet"],
  [/^stream not modell?ed in this upload$/i, "this stream can't be simulated yet in this upload"],
];
export function plainReason(reason) {
  const r = String(reason ?? "").trim();
  for (const [rx, text] of REASON) if (rx.test(r)) return text;
  return r.replace(/\bnot modell?ed\b/gi, "can't be simulated yet") || "no reason given";
}
