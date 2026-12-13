// Thin fetch wrapper. Every number on screen comes through here from the platform APIs.
export class ApiError extends Error {
  constructor(status, detail, url) {
    super(`${status}: ${detail}`);
    this.status = status; this.detail = detail; this.url = url;
  }
}

async function handle(r, url) {
  let body = null;
  try { body = await r.json(); } catch { body = null; }
  if (!r.ok) {
    let d = body && body.detail !== undefined ? body.detail : r.statusText;
    if (typeof d !== "string") d = JSON.stringify(d);
    throw new ApiError(r.status, d, url);
  }
  return body;
}

export async function getJSON(url) {
  return handle(await fetch(url, { headers: { Accept: "application/json" } }), url);
}

export async function postJSON(url, data) {
  return handle(await fetch(url, { method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" },
                                   body: JSON.stringify(data) }), url);
}

export async function postFile(url, file) {
  const fd = new FormData();
  fd.append("file", file);
  return handle(await fetch(url, { method: "POST", body: fd }), url);
}

export const enc = encodeURIComponent;
