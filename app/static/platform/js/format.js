// Number, unit and text helpers for the platform dashboard. Pure functions; tested by tests/format.test.mjs.
// Rules (docs/DASHBOARD_DESIGN.md): units always shown, no scientific notation, thousands separators,
// intervals as "median (5th to 95th percentile)". A missing value is shown as an em dash, never as 0.

const DASH = "—";

export function isNum(v) {
  return typeof v === "number" && Number.isFinite(v);
}

// Decimal places chosen from the size of the number unless given.
function autoDp(v) {
  const a = Math.abs(v);
  if (a >= 1000) return 0;
  if (a >= 10) return 1;
  if (a >= 0.01 || a === 0) return 2;
  return 4;
}

export function fmtNum(v, dp) {
  if (typeof v === "string" && v.trim() !== "" && !Number.isNaN(Number(v))) v = Number(v);
  if (!isNum(v)) return DASH;
  const d = dp === undefined ? autoDp(v) : dp;
  // en-US grouping gives "1,234,567"; toLocaleString never switches to exponent notation for finite numbers
  const s = v.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: d, useGrouping: true });
  return s === "-0" ? "0" : s;
}

export function fmtQty(v, unit, dp) {
  const n = fmtNum(v, dp);
  if (n === DASH) return DASH;
  return unit ? `${n} ${unit}` : `${n} (unit not given)`;
}

export function fmtPct(v, dp = 2) {
  const n = fmtNum(v, dp);
  return n === DASH ? DASH : `${n} %`;
}

// "median 1,234 t (5th to 95th percentile: 1,000 to 1,500 t)"
export function fmtInterval(median, p5, p95, unit, dp) {
  if (!isNum(median)) return DASH;
  const u = unit ? ` ${unit}` : " (unit not given)";
  const iv = isNum(p5) && isNum(p95) ? ` (5th to 95th percentile: ${fmtNum(p5, dp)} to ${fmtNum(p95, dp)}${u})` : " (interval not given)";
  return `median ${fmtNum(median, dp)}${u}${iv}`;
}

export function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// Printed page, printed text and visual check, parsed from a fact note such as
// "statement FY2020-21; printed page 7; printed text '8,019'; visual check NO". Absent parts are null.
export function parseNote(note) {
  const s = String(note ?? "");
  const pp = s.match(/printed page\s+([^;,\s]+)/i);
  const pt = s.match(/printed text\s+'([^']*)'/i);
  const vc = s.match(/visual check\s+(YES|NO)/i);
  return { printedPage: pp ? pp[1] : null, printedText: pt ? pt[1] : null, visualCheck: vc ? vc[1].toUpperCase() : null,
           teamConfirmed: /team confirmed/i.test(s) };
}

// UNCONFIRMED unless the evidence says it was team-confirmed. An explicit "unconfirmed" flag from the API wins.
export function isUnconfirmed(item) {
  if (!item) return true;
  if (item.confirmation && item.confirmation.status) return item.confirmation.status !== "CONFIRMED";
  if (typeof item.unconfirmed === "boolean") return item.unconfirmed;
  return !parseNote(item.note).teamConfirmed;
}

export const BASIS_RANK = { OBSERVED: 0, DERIVED: 1, ASSUMED: 2 };

export function weakestBasis(list) {
  let w = null;
  for (const b of list) if (b in BASIS_RANK && (w === null || BASIS_RANK[b] > BASIS_RANK[w])) w = b;
  return w;
}
