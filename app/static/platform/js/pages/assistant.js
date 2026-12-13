// Assistant: a page and a dock on every page. Example questions come from the committed evaluation set. Answers are
// always rendered as text; citations open the Provenance drawer; "How I got this" lists role, tool and result id;
// proposals need a confirm dialog with the person's name. Mode, budget and the withheld-answer notice come from the API.
import { getJSON, postJSON, enc } from "../api.js";
import { h, clear, Card, ErrorState, Skeleton, openDrawer, askName, kv } from "../components.js";
import { fmtNum } from "../format.js";
import { openLineage } from "../provenance.js";
import { loadNames, friendlyText, nodeName } from "../names.js";

const ORIGINAL = new Map();   // friendly example text -> committed question text (sent unchanged)
function friendlyQuestion(q) {
  return friendlyText(q).replace(/\|([A-Za-z_]+(?::[A-Za-z_]+)?)(@v(\d+))?/g, (m, r, _v, n) => `: ${r === "generated" ? "generated" : nodeName(r, r).toLowerCase()}${n ? ` (version set ${n})` : ""}`);
}

function newSession() {
  const b = new Uint8Array(8); crypto.getRandomValues(b);
  return "ui-" + [...b].map(x => x.toString(16).padStart(2, "0")).join("");
}
const SESSION = sessionStorage.getItem("cl.session") || (() => { const s = newSession(); sessionStorage.setItem("cl.session", s); return s; })();
let examples = null;
const PAGE_FOR = { coverage: "#/upload", quality: "#/upload", balance: "#/families", insights: "#/actions", forecast: "#/forecast",
  series: "#/forecast", pathways: "#/pathways", scenario: "#/scenarios", scenarios: "#/scenarios", parts: "#/scenarios", validation: "#/validation" };

function citationDrawer(st, c, steps) {
  const rid = String(c.result_id || "");
  const kind = rid.split(":")[0];
  if (kind === "lineage" && st.uploadId) return openLineage(st.uploadId, rid.slice("lineage:".length));
  const step = (steps || []).find(s => s.result_id === rid);
  openDrawer(`Source: ${c.tool}`, h("div", {},
    kv([["Result id", h("code", {}, rid)], ["Tool", c.tool], step ? ["Role", step.role] : null,
        step ? ["Arguments", h("code", {}, JSON.stringify(step.arguments || {}))] : null]),
    PAGE_FOR[kind] ? h("p", {}, h("a", { class: "btn", href: PAGE_FOR[kind] }, "Open the page with this data")) : null,
    h("p", { class: "muted" }, "The assistant only reads the platform APIs. This is the call it made; the page shows the same data with its evidence badges.")));
}

function answerView(st, R, chat) {
  const withheld = /^verified summary \(assistant answer withheld\)/.test(R.answer || "");
  return h("article", { class: "card answer" },
    h("div", { class: "meta" }, h("span", { class: "badge basis-unknown" }, `mode: ${R.mode}`),
      R.verified ? h("span", { class: "badge basis-observed" }, "numbers verified") : h("span", { class: "badge unconfirmed" }, "NOT VERIFIED"),
      R.budget ? h("span", { class: "muted" }, `${fmtNum(R.budget.remaining, 0)} model calls left in this session; ${fmtNum(R.budget.daily_limit - R.budget.daily_used, 0)} today`) : null),
    withheld ? h("p", { class: "note" }, "The assistant's own wording was withheld because a number in it could not be traced; this is the verified summary of the tool results instead.") : null,
    h("p", { class: "answer-text" }, R.answer),
    (R.citations || []).length ? h("div", { class: "meta" }, "Sources: ", R.citations.map((c, n) =>
      h("button", { type: "button", class: "btn small ghost", title: c.result_id, onclick: () => citationDrawer(st, c, R.steps) }, `Source ${n + 1} (${c.tool})`))) : null,
    h("details", {}, h("summary", {}, "How I got this"),
      h("ol", {}, (R.steps || []).map(s => h("li", {}, `${s.role}: ${s.tool} → `, h("code", {}, s.result_id || "no result id"),
        typeof s.elapsed_ms === "number" ? ` (${fmtNum(s.elapsed_ms, 0)} ms)` : "")))),
    (R.proposals || []).map(p => proposalCard(st, p, chat)));
}

function proposalCard(st, p, chat) {
  const res = h("div");
  return h("section", { class: "card proposal" },
    h("h4", {}, `Proposal: ${p.action}`),
    h("p", { class: "muted" }, "The assistant cannot change anything itself. Confirming forwards this to the existing endpoint with your name."),
    h("pre", { class: "payload" }, JSON.stringify(p.payload || {}, null, 1)),
    h("button", { type: "button", class: "btn primary", onclick: async () => {
      const who = await askName(`Confirm: ${p.action}`, ["This forwards the proposal to the existing endpoint with your name.", JSON.stringify(p.payload || {})]);
      if (!who) return;
      try {
        const r = await postJSON(`/api/assistant/proposals/${enc(p.id)}/confirm`, { by: who.name });
        clear(res).append(h("p", {}, `Forwarded to ${r.forwarded_to}.`), kv(Object.entries(r.result_summary || {}).map(([k, v]) => [k, typeof v === "object" ? JSON.stringify(v) : String(v)])));
      } catch (e) { clear(res).append(ErrorState(e)); }
    } }, "Confirm"), res);
}

function chatBox(st, { compact = false } = {}) {
  const log = h("div", { class: "chat-log", "aria-live": "polite" });
  const ta = h("textarea", { id: compact ? "dock-q" : "as-q", rows: compact ? 2 : 3, maxlength: 2000, placeholder: "Ask about this upload" });
  const send = h("button", { type: "submit", class: "btn primary" }, "Ask");
  const status = h("div", { class: "muted" });
  const chat = { log };
  const f = h("form", { class: "chat-form" }, h("label", { for: ta.id }, "Your question"), ta, h("div", {}, send));
  f.addEventListener("submit", async e => {
    e.preventDefault();
    const typed = ta.value.trim();
    const q = ORIGINAL.get(typed) || typed;
    if (!q) { ta.focus(); return; }
    log.append(h("p", { class: "question" }, h("strong", {}, "You: "), typed));
    const wait = Skeleton(2); log.append(wait); send.disabled = true;
    try {
      const R = await postJSON("/api/assistant/chat", { upload_id: st.uploadId, session_id: SESSION, message: q });
      wait.replaceWith(answerView(st, R, chat)); ta.value = "";
    } catch (e2) { wait.replaceWith(ErrorState(e2)); }
    send.disabled = false;
  });
  (async () => {
    try {
      const S = await getJSON("/api/assistant/status");
      status.append(`Mode: ${S.mode}${S.offline_reason ? ` (${S.offline_reason})` : ""}. Model calls left in this session: ${fmtNum(S.budget_today.remaining, 0)}.`);
    } catch (e) { status.append(ErrorState(e)); }
  })();
  return { node: h("div", { class: "chat" }, status, log, f), ta };
}

export async function renderAssistant(main, st) {
  main.append(h("h1", {}, "Assistant"),
    h("p", { class: "lead" }, "Ask about the chosen upload. The assistant reads the same APIs as these pages, cites every result it uses, and can only propose changes that you confirm."));
  const { node, ta } = chatBox(st);
  const ex = h("div", { class: "examples" }, Skeleton(1));
  main.append(Card("Example questions (from the committed evaluation set)", ex), Card("Conversation", node));
  try {
    await loadNames();
    examples = examples || (await getJSON("/api/platform/eval-questions")).questions;
    const seen = new Set();
    const uniq = examples.filter(x => x.kind === "answerable" && !seen.has(x.q) && seen.add(x.q)).slice(0, 10);
    clear(ex).append(h("div", { class: "chips" }, uniq.map(x => {
      const f = friendlyQuestion(x.q);
      ORIGINAL.set(f, x.q);
      return h("button", { type: "button", class: "btn small ghost", title: `evaluation question ${x.id}: ${x.q}`, onclick: () => { ta.value = f; ta.focus(); } }, f);
    })));
  } catch (e) { clear(ex).append(ErrorState(e)); }
}

// Dock: a button fixed at the bottom right that opens a small chat panel; available on every page.
export function mountDock(st) {
  if (document.getElementById("dock")) return;
  const panel = h("section", { id: "dock-panel", class: "dock-panel", hidden: true, "aria-label": "Assistant" });
  const btn = h("button", { id: "dock", type: "button", class: "btn primary dock-btn", "aria-expanded": "false", "aria-controls": "dock-panel" }, "Ask the assistant");
  btn.addEventListener("click", () => {
    const open = panel.hidden;
    panel.hidden = !open; btn.setAttribute("aria-expanded", String(open));
    if (open && !panel.firstChild) {
      const { node, ta } = chatBox(st, { compact: true });
      panel.append(h("div", { class: "dock-head" }, h("strong", {}, "Assistant"),
        h("button", { type: "button", class: "btn small ghost", onclick: () => { panel.hidden = true; btn.setAttribute("aria-expanded", "false"); btn.focus(); } }, "Close")), node);
      ta.focus();
    }
  });
  document.body.append(panel, btn);
}
