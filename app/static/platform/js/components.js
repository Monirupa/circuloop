// UI components. All text is set with textContent (via h()); values from uploads or APIs are never parsed as HTML.
import { isUnconfirmed, fmtNum } from "./format.js";

// h("div", {class: "x", onclick: fn, "aria-label": "..."}, child, "text", [more])
export function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k === "dataset") Object.assign(el.dataset, v);
    else el.setAttribute(k, v === true ? "" : String(v));
  }
  append(el, kids);
  return el;
}

function append(el, kids) {
  for (const k of kids.flat(Infinity)) {
    if (k === null || k === undefined || k === false) continue;
    el.append(k instanceof Node ? k : document.createTextNode(String(k)));
  }
}

export function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); return el; }

// Basis badge with the text label (never colour only) and an UNCONFIRMED marker.
export function Badge(basis, unconfirmed = false, disputed = false) {
  const b = ["OBSERVED", "DERIVED", "ASSUMED"].includes(basis) ? basis : "UNKNOWN";
  return h("span", { class: "badges" },
    h("span", { class: `badge basis-${b.toLowerCase()}`, title: `Basis: ${b}` }, b === "UNKNOWN" ? "BASIS NOT GIVEN" : b),
    disputed ? h("span", { class: "badge disputed", title: "A team member's visual check found a mismatch" }, "DISPUTED")
      : unconfirmed ? h("span", { class: "badge unconfirmed", title: "Not team-confirmed, or rests on text extraction only" }, "UNCONFIRMED") : null);
}

export function BadgeFor(item) {
  return Badge(item && item.basis, isUnconfirmed(item), Boolean(item && (item.disputed || (item.confirmation && item.confirmation.status === "DISPUTED"))));
}

export function SeverityPill(sev) {
  const s = ["info", "review", "action"].includes(sev) ? sev : "other";
  return h("span", { class: `pill sev-${s}` }, String(sev || "no severity").toUpperCase());
}

export function Card(title, ...body) {
  return h("section", { class: "card" }, title ? h("h3", { class: "card-title" }, title) : null, ...body);
}

export function Banner(kind, ...text) {
  return h("div", { class: `banner banner-${kind}`, role: kind === "synthetic" ? "alert" : "note" }, ...text);
}

export function EmptyState(title, missing = [], extra) {
  return h("div", { class: "empty" },
    h("strong", { class: "empty-title" }, title || "Data needed"),
    missing.length ? h("ul", {}, missing.map(m => h("li", {}, m))) : null,
    extra || null);
}

export function Skeleton(lines = 3) {
  return h("div", { class: "skeleton", "aria-busy": "true", "aria-label": "Loading" },
    Array.from({ length: lines }, () => h("div", { class: "sk-line" })));
}

const ERR = {
  404: ["That upload or item was not found.", "Choose another upload in the top bar."],
  409: ["The column mapping has not been applied to this upload yet.", "Open Upload and quality and apply the mapping."],
  400: ["The request was missing something or a value was not valid.", "Correct the value and try again."],
  422: ["The server could not read the request.", "Check the file or the form fields."],
  429: ["Too many requests, or the daily limit was reached.", "Wait and try again later."],
};

export function ErrorState(err) {
  const st = err && err.status;
  const [msg, next] = ERR[st] || [`Something went wrong${st ? ` (status ${st})` : ""}.`, "Reload the page."];
  return h("div", { class: "error", role: "alert" },
    h("strong", {}, msg),
    err && err.detail ? h("p", { class: "muted" }, "Server reason: ", String(err.detail)) : (err && err.message && !st ? h("p", { class: "muted" }, String(err.message)) : null),
    h("p", {}, "Next: ", next),
    st === 409 ? h("a", { href: "#/upload", class: "btn" }, "Go to Upload and quality") : null);
}

// Sortable, keyboard-accessible table. columns: [{key, label, num?, render?(row) -> Node|string, sort?(row) -> value}]
export function DataTable(columns, rows, { caption, empty = "No rows." } = {}) {
  let sortKey = null, dir = 1;
  const tbody = h("tbody");
  const ths = columns.map(c => {
    const th = h("th", { scope: "col", class: c.num ? "num" : "", "aria-sort": "none" });
    const btn = h("button", { class: "th-btn", type: "button" }, c.label);
    btn.addEventListener("click", () => { dir = sortKey === c.key ? -dir : 1; sortKey = c.key; draw(); });
    th.append(btn);
    return th;
  });
  function val(c, r) { return c.sort ? c.sort(r) : r[c.key]; }
  function draw() {
    let rs = rows.slice();
    if (sortKey !== null) {
      const c = columns.find(x => x.key === sortKey);
      rs.sort((a, b) => {
        const x = val(c, a), y = val(c, b);
        if (x === y) return 0;
        if (x === null || x === undefined) return 1;
        if (y === null || y === undefined) return -1;
        return (typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "en", { numeric: true })) * dir;
      });
    }
    ths.forEach((th, i) => th.setAttribute("aria-sort", columns[i].key === sortKey ? (dir > 0 ? "ascending" : "descending") : "none"));
    clear(tbody);
    if (!rs.length) tbody.append(h("tr", {}, h("td", { colspan: columns.length, class: "muted" }, empty)));
    for (const r of rs) {
      tbody.append(h("tr", {}, columns.map(c => {
        const v = c.render ? c.render(r) : (c.num ? fmtNum(r[c.key]) : r[c.key]);
        return h("td", { class: c.num ? "num" : "" }, v ?? "—");
      })));
    }
  }
  draw();
  return h("div", { class: "table-wrap" },
    h("table", { class: "dt" }, caption ? h("caption", {}, caption) : null, h("thead", {}, h("tr", {}, ths)), tbody));
}

// Right-hand drawer. Escape closes it and focus returns to the opener.
let lastFocus = null;
export function openDrawer(title, contentNode) {
  const d = document.getElementById("drawer");
  lastFocus = document.activeElement;
  clear(d.querySelector(".drawer-title")).append(title);
  clear(d.querySelector(".drawer-body")).append(contentNode);
  d.hidden = false;
  d.querySelector(".drawer-close").focus();
}
export function closeDrawer() {
  const d = document.getElementById("drawer");
  if (d.hidden) return;
  d.hidden = true;
  if (lastFocus && lastFocus.focus) lastFocus.focus();
}

// Modal dialog asking for a person's name (and optional extra fields). Resolves to {name, ...} or null.
export function askName(title, explain, extraFields = []) {
  return new Promise(resolve => {
    const dlg = document.getElementById("dialog");
    const form = h("form", { method: "dialog", class: "dlg-form" });
    const nameIn = h("input", { id: "dlg-name", name: "name", required: true, autocomplete: "name" });
    const extras = extraFields.map(f => {
      const inp = f.options
        ? h("select", { id: `dlg-${f.key}`, name: f.key, required: true }, f.options.map(o => h("option", { value: o }, o)))
        : h("input", { id: `dlg-${f.key}`, name: f.key, required: true, value: f.value || "" });
      return h("label", { for: `dlg-${f.key}` }, f.label, inp);
    });
    form.append(h("h2", {}, title), ...[].concat(explain || []).map(t => h("p", {}, t)), ...extras,
      h("label", { for: "dlg-name" }, "Your name (recorded with the decision)", nameIn),
      h("div", { class: "dlg-actions" },
        h("button", { type: "button", class: "btn ghost", value: "cancel", onclick: () => { dlg.close(); } }, "Cancel"),
        h("button", { type: "submit", class: "btn primary", value: "ok" }, "Confirm")));
    clear(dlg).append(form);
    form.addEventListener("submit", e => {
      e.preventDefault();
      if (!nameIn.value.trim()) { nameIn.focus(); return; }
      const out = { name: nameIn.value.trim() };
      extraFields.forEach(f => { out[f.key] = form.elements[f.key].value.trim(); });
      dlg.close(); resolve(out);
    });
    dlg.addEventListener("close", () => resolve(null), { once: true });
    dlg.showModal();
    (extras.length ? extras[0].querySelector("input,select") : nameIn).focus();
  });
}

export function kv(pairs) {
  return h("dl", { class: "kv" }, pairs.filter(Boolean).map(([k, v]) => [h("dt", {}, k), h("dd", {}, v ?? "—")]));
}
