// Tests for app/static/platform/js/format.js. Run: node tests/format.test.mjs (also run by tests/test_platform_ui.py).
import assert from "node:assert/strict";
import { fmtNum, fmtQty, fmtPct, fmtInterval, esc, parseNote, isUnconfirmed, weakestBasis } from "../app/static/platform/js/format.js";

const D = "—";
const cases = [
  () => assert.equal(fmtNum(4016057), "4,016,057"),
  () => assert.equal(fmtNum(1407.300000000003), "1,407"),
  () => assert.equal(fmtNum(3.05), "3.05"),
  () => assert.equal(fmtNum(12.34), "12.3"),
  () => assert.equal(fmtNum(0), "0"),
  () => assert.equal(fmtNum(-0.0001, 2), "0"),
  () => assert.equal(fmtNum(1e21, 0), "1,000,000,000,000,000,000,000"),   // never "1e+21"
  () => assert.equal(fmtNum(0.000012), "0"),
  () => assert.equal(fmtNum(null), D),
  () => assert.equal(fmtNum(NaN), D),
  () => assert.equal(fmtNum(Infinity), D),
  () => assert.equal(fmtNum("8019"), "8,019"),
  () => assert.equal(fmtNum("abc"), D),
  () => assert.equal(fmtQty(46158.4, "t"), "46,158 t"),
  () => assert.equal(fmtQty(5, null), "5.00 (unit not given)".replace(".00", "")),
  () => assert.equal(fmtQty(null, "t"), D),
  () => assert.equal(fmtPct(0.55), "0.55 %"),
  () => assert.equal(fmtInterval(1234, 1000, 1500, "t"), "median 1,234 t (5th to 95th percentile: 1,000 to 1,500 t)"),
  () => assert.equal(fmtInterval(1234, null, 1500, "t"), "median 1,234 t (interval not given)"),
  () => assert.equal(esc('<script>alert("x")</script>&'), "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;&amp;"),
  () => assert.deepEqual(parseNote("statement FY2020-21; printed page 7; printed text '40,16,057'; visual check NO"),
                         { printedPage: "7", printedText: "40,16,057", visualCheck: "NO", teamConfirmed: false }),
  () => assert.equal(parseNote(null).printedPage, null),
  () => assert.equal(isUnconfirmed({ note: "visual check NO" }), true),
  () => assert.equal(isUnconfirmed({ note: "team confirmed 2026-12-01" }), false),
  () => assert.equal(isUnconfirmed({ unconfirmed: false, note: "" }), false),
  () => assert.equal(weakestBasis(["OBSERVED", "ASSUMED", "DERIVED"]), "ASSUMED"),
  () => assert.equal(weakestBasis([]), null),
];
let fails = 0;
cases.forEach((c, i) => { try { c(); } catch (e) { fails++; console.error(`case ${i}: ${e.message}`); } });
console.log(`${cases.length - fails}/${cases.length} format cases passed`);
process.exit(fails ? 1 : 0);
