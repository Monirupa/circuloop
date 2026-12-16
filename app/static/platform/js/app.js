// Shell: navigation, top bar (upload, period, assistant mode), SYNTHETIC banner, hash router.
import { getJSON, postJSON, enc } from "./api.js";
import { h, clear, Banner, EmptyState, ErrorState, closeDrawer } from "./components.js";
import { renderActions } from "./pages/actions.js";
import { renderFlows } from "./pages/flows.js";
import { renderFamilies, renderFamily } from "./pages/families.js";
import { renderUpload } from "./pages/upload.js";
import { renderProvenance } from "./provenance.js";
import { renderScenarios } from "./pages/scenarios.js";
import { bannersFor, DOCS_NOTE } from "./banner.js";
import { renderForecast } from "./pages/forecast.js";
import { renderPathways } from "./pages/pathways.js";
import { renderBuyers } from "./pages/buyers.js";
import { renderAssistant, mountDock } from "./pages/assistant.js";
import { renderValidation } from "./pages/validation.js";
import { renderTwin } from "./pages/twin.js";

const NAV = [
  ["Today", [["actions", "Actions"]]],
  ["Materials", [["flows", "Flows"], ["families", "Process families"], ["pathways", "Pathways"], ["buyers", "Potential buyers"]]],
  ["Plan", [["scenarios", "Scenario lab"], ["twin", "Twin view"], ["forecast", "Forecast and alerts"]]],
  ["Data", [["upload", "Upload and quality"], ["provenance", "Provenance"]]],
  ["Help", [["assistant", "Assistant"], ["validation", "What this system can and cannot tell you"]]],
];
const PAGES = { actions: renderActions, flows: renderFlows, families: renderFamilies, family: renderFamily,
                upload: renderUpload, provenance: renderProvenance, scenarios: renderScenarios, forecast: renderForecast,
                pathways: renderPathways, buyers: renderBuyers, assistant: renderAssistant, validation: renderValidation, twin: renderTwin };
const NEEDS_UPLOAD = new Set(["actions", "flows", "families", "family", "provenance", "scenarios", "forecast", "pathways", "buyers"]);

export const st = {
  uploadId: localStorage.getItem("cl.upload") || null,
  period: localStorage.getItem("cl.period") || "",
  uploads: [], samples: [], upload: null, periods: [], assistant: null,
};

function route() {
  const parts = (location.hash.replace(/^#\/?/, "") || "actions").split("/").map(decodeURIComponent);
  return { page: PAGES[parts[0]] ? parts[0] : "actions", arg: parts[1] || null };
}

function renderNav(page) {
  const side = clear(document.getElementById("side"));
  side.append(h("div", { class: "brand" }, "CircuLoop"));
  for (const [group, items] of NAV) {
    side.append(h("h2", {}, group));
    for (const [id, label] of items) {
      const cur = page === id || (id === "families" && page === "family");
      side.append(h("a", { href: `#/${id}`, "aria-current": cur ? "page" : null }, label));
    }
  }
  side.append(h("a", { href: "/", class: "back" }, "Back to the original dashboard"));
}

function uploadLabel(u) {
  return `${u.filename || u.id} (${u.uploaded_at || "time not recorded"})${u.synthetic ? " [SYNTHETIC]" : ""}${u.mapped ? "" : " [mapping not applied]"}`;
}

function renderTop() {
  const top = clear(document.getElementById("top"));
  const sel = h("select", { id: "upload-select", "aria-describedby": "upload-help" });
  sel.append(h("option", { value: "" }, st.uploads.length ? "Choose an upload" : "No uploads yet"));
  const og = h("optgroup", { label: "Uploads" });
  st.uploads.forEach(u => og.append(h("option", { value: u.id, selected: u.id === st.uploadId }, uploadLabel(u))));
  if (st.uploads.length) sel.append(og);
  const os = h("optgroup", { label: "Load a sample (creates a new upload)" });
  st.samples.forEach(s => os.append(h("option", { value: `sample:${s}` }, s)));
  if (st.samples.length) sel.append(os);
  sel.addEventListener("change", async () => {
    const v = sel.value;
    if (v.startsWith("sample:")) {
      sel.disabled = true;
      try {
        const r = await postJSON(`/api/platform/samples/${enc(v.slice(7))}`, {});
        await refreshUploads(); setUpload(r.id);
      } catch (e) { clear(document.getElementById("main")).append(ErrorState(e)); sel.disabled = false; }
      return;
    }
    setUpload(v || null);
  });
  const per = h("select", { id: "period-select" }, h("option", { value: "" }, "All periods"),
    st.periods.map(p => h("option", { value: p, selected: p === st.period }, p)));
  per.addEventListener("change", () => { st.period = per.value; localStorage.setItem("cl.period", st.period); render(); });
  const a = st.assistant;
  const badge = h("span", { class: "badge basis-unknown", title: a && a.offline_reason ? a.offline_reason : "" },
    `Assistant: ${a ? a.mode : "status unknown"}`);
  top.append(h("label", { for: "upload-select" }, "Upload", sel),
    h("label", { for: "period-select" }, "Period", per),
    h("span", { class: "grow" }), badge,
    h("span", { id: "upload-help", class: "muted", hidden: true }, "Selecting a sample loads it as a new upload."));
}

function setUpload(id) {
  st.uploadId = id; st.period = "";
  localStorage.setItem("cl.period", "");
  if (id) localStorage.setItem("cl.upload", id); else localStorage.removeItem("cl.upload");
  loadUploadContext().then(render);
}

async function refreshUploads() {
  const r = await getJSON("/api/platform/uploads");
  st.uploads = r.uploads; st.samples = r.samples;
}

async function loadUploadContext() {
  st.upload = st.uploads.find(u => u.id === st.uploadId) || null;
  if (!st.upload) { st.uploadId = null; st.periods = []; return; }
  st.periods = [];
  if (!st.upload.mapped) return;
  try {
    const cov = await getJSON(`/api/network/${enc(st.uploadId)}/coverage`);
    const ps = new Set();
    cov.families.forEach(f => (f.periods_covered || []).forEach(p => ps.add(p)));
    st.periods = [...ps].sort((a, b) => a.localeCompare(b, "en", { numeric: true }));
    if (st.period && !ps.has(st.period)) st.period = "";
  } catch { st.periods = []; }
}

export async function onUploaded(id) {
  await refreshUploads(); setUpload(id);
}

async function render() {
  const { page, arg } = route();
  renderNav(page); renderTop();
  const slot = clear(document.getElementById("synthetic-slot"));
  const b = bannersFor(page, st.upload && st.upload.synthetic);
  if (b.synthetic)
    slot.append(Banner("synthetic", "SYNTHETIC test data: not plant data. Every upload figure on this page comes from an invented test dataset."));
  if (b.docsNote) slot.append(Banner("info", DOCS_NOTE));
  const dock = document.getElementById("dock");
  if (dock) {   // the Assistant page has its own chat; hide the floating button there
    dock.hidden = page === "assistant";
    if (page === "assistant") { const p = document.getElementById("dock-panel"); if (p) p.hidden = true; dock.setAttribute("aria-expanded", "false"); }
  }
  const main = clear(document.getElementById("main"));
  if (NEEDS_UPLOAD.has(page) && !st.uploadId) {
    main.append(h("h1", {}, "No upload chosen"),
      EmptyState("Data needed", ["Choose an upload in the top bar, or load a sample there.", "Or add your own file on the Upload and quality page."],
        h("a", { class: "btn primary", href: "#/upload" }, "Go to Upload and quality")));
    return;
  }
  try { await PAGES[page](main, st, arg); } catch (e) { main.append(ErrorState(e)); }
}

async function boot() {
  st.onUploaded = onUploaded;
  mountDock(st);
  document.querySelector(".drawer-close").addEventListener("click", closeDrawer);
  document.addEventListener("keydown", e => { if (e.key === "Escape") closeDrawer(); });
  window.addEventListener("hashchange", () => { closeDrawer(); render().then(() => document.getElementById("main").focus()); });
  try { await refreshUploads(); } catch (e) { clear(document.getElementById("main")).append(ErrorState(e)); }
  try { st.assistant = await getJSON("/api/assistant/status"); } catch { st.assistant = null; }
  await loadUploadContext();
  await render();
}

boot();
