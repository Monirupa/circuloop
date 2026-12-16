// Tests for app/static/platform/js/banner.js. Run: node tests/banner.test.mjs (also run by tests/test_platform_ui.py).
import assert from "node:assert/strict";
import { bannersFor } from "../app/static/platform/js/banner.js";

const cases = [
  () => assert.deepEqual(bannersFor("actions", true), { synthetic: true, docsNote: false }),
  () => assert.deepEqual(bannersFor("actions", false), { synthetic: false, docsNote: false }),
  () => assert.deepEqual(bannersFor("pathways", true), { synthetic: false, docsNote: true }),   // no upload figures
  () => assert.deepEqual(bannersFor("validation", true), { synthetic: true, docsNote: true }),  // uses upload figures
  () => assert.deepEqual(bannersFor("validation", false), { synthetic: false, docsNote: true }),
  () => assert.deepEqual(bannersFor("buyers", true), { synthetic: true, docsNote: true }),      // tonnes of the upload beside public documents
  () => assert.deepEqual(bannersFor("forecast", true), { synthetic: true, docsNote: false }),
  () => assert.deepEqual(bannersFor("unknown_page", true), { synthetic: false, docsNote: false }),
  () => assert.deepEqual(bannersFor("twin", true), { synthetic: true, docsNote: false }),
];
let fails = 0;
cases.forEach((c, i) => { try { c(); } catch (e) { fails++; console.error(`case ${i}: ${e.message}`); } });
console.log(`${cases.length - fails}/${cases.length} banner cases passed`);
process.exit(fails ? 1 : 0);
