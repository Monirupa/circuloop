"""Browser smoke test for the /platform dashboard (Phase 7A-7).

Drives an installed Chromium browser (Edge or Chrome) in headless mode over the Chrome DevTools Protocol, using only
the Python standard library (a minimal WebSocket client is included below). For each of the three samples it opens
every implemented page, records console errors and uncaught exceptions (there must be none), saves one JPEG
screenshot per page to docs/screens/ (each kept below 300 KB), and runs accessibility spot checks. It also uploads a
file whose material name contains <script> and an HTML tag and checks that the name renders as text.

Usage (the app must already be running):
    venv/Scripts/python.exe scripts/ui_smoke.py --base http://127.0.0.1:8004
Writes docs/screens/*.jpg and docs/screens/ui_smoke_results.json; exit code 1 on any failure.
The uploads it creates are deleted at the end.
"""
import argparse
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCREENS = ROOT / "docs" / "screens"
PAGES = ["actions", "flows", "families", "family/bf_slag", "family/_unclassified", "upload", "provenance",
         "scenarios", "twin", "forecast", "pathways", "buyers", "assistant", "validation"]
TABLET = ["actions", "flows", "scenarios", "twin", "buyers", "assistant"]          # also checked at 1024 x 768
KEYWALK = ["actions", "buyers", "assistant"]                               # Tab key walk
SAMPLES = ["tata_formv_as_upload", "tata_formv_extended", "synthetic_factory"]
MAX_BYTES = 300 * 1024
# Known failures of EXISTING endpoints, reported in the results file instead of hidden. Each must name the API call.
KNOWN = {}   # the model-parts 500 on tata_formv_extended was fixed on 2026-12-13 (app/sim/state.py)
XSS = '<img src=x onerror="window.__xss=1"><script>window.__xss=2</script><b>bold-test</b>'
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe"]


# ----------------------------------------------------------------- minimal WebSocket client (RFC 6455, text frames)
class WS:
    def __init__(self, url):
        assert url.startswith("ws://")
        host_port, path = url[5:].split("/", 1)
        host, port = host_port.split(":")
        self.s = socket.create_connection((host, int(port)), timeout=60)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET /{path} HTTP/1.1\r\nHost: {host_port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.s.recv(4096)
        head, self.rest = buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise RuntimeError(f"websocket upgrade failed: {head[:200]!r}")

    def _read(self, n):
        while len(self.rest) < n:
            chunk = self.s.recv(1 << 20)
            if not chunk:
                raise ConnectionError("websocket closed")
            self.rest += chunk
        out, self.rest = self.rest[:n], self.rest[n:]
        return out

    def send(self, text):
        data = text.encode()
        hdr = bytearray([0x81])
        n = len(data)
        if n < 126:
            hdr.append(0x80 | n)
        elif n < 65536:
            hdr += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            hdr += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mask = os.urandom(4)
        self.s.sendall(bytes(hdr) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self):
        msg = b""
        while True:
            b0, b1 = self._read(2)
            op, n = b0 & 0x0F, b1 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            mask = self._read(4) if b1 & 0x80 else None
            data = self._read(n)
            if mask:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            if op == 0x9:                       # ping -> pong
                self.s.sendall(bytes([0x8A, 0x80 | len(data)]) + b"\0\0\0\0" + data)
                continue
            if op == 0x8:
                raise ConnectionError("websocket closed by peer")
            msg += data
            if b0 & 0x80:
                return msg.decode("utf-8", "replace")


class CDP:
    def __init__(self, ws_url):
        self.ws, self.n, self.events = WS(ws_url), 0, []

    def call(self, method, **params):
        self.n += 1
        mid = self.n
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == mid:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']}")
                return m.get("result", {})
            if "method" in m:
                self.events.append(m)

    def eval(self, expr):
        r = self.call("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(f"evaluate failed: {r['exceptionDetails'].get('text')}")
        return r["result"].get("value")

    def drain_errors(self):
        errs = []
        for e in self.events:
            m, p = e["method"], e.get("params", {})
            if m == "Runtime.consoleAPICalled" and p.get("type") in ("error", "assert"):
                errs.append("console." + p["type"] + ": " + " ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", [])))
            elif m == "Runtime.exceptionThrown":
                d = p.get("exceptionDetails", {})
                errs.append("exception: " + str(d.get("exception", {}).get("description") or d.get("text")))
            elif m == "Log.entryAdded" and p.get("entry", {}).get("level") == "error":
                errs.append("log: " + p["entry"].get("text", "") + " " + p["entry"].get("url", ""))
        self.events = []
        return errs


# ----------------------------------------------------------------- helpers
def http_json(url, data=None, files=None):
    if files:
        boundary = uuid.uuid4().hex
        name, content = files
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\n"
                f"Content-Type: text/csv\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    elif data is not None:
        req = urllib.request.Request(url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    else:
        req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


def xss_upload(base):
    rows = ["period,process_id,material,direction,quantity,unit,basis,source_doc,page,note",
            f'SMOKE-1,smoke_unknown_process,"{XSS.replace(chr(34), chr(34) * 2)}",out,10,t,ASSUMED,"UI smoke test file (scripts/ui_smoke.py); not plant data",,SYNTHETIC',
            f'SMOKE-1,smoke_receiver,"{XSS.replace(chr(34), chr(34) * 2)}",in,10,t,ASSUMED,"UI smoke test file (scripts/ui_smoke.py); not plant data",,SYNTHETIC']
    m = http_json(f"{base}/api/upload", files=("xss_test.csv", ("\n".join(rows) + "\n").encode()))
    http_json(f"{base}/api/upload/{m['id']}/mapping", data={"fields": {k: {"column": v["column"], "constant": v["constant"]}
                                                                    for k, v in m["suggested_mapping"]["fields"].items()}})
    return m["id"]


WAIT = """(async () => {
  const t0 = Date.now();
  await new Promise(r => setTimeout(r, 300));
  while (Date.now() - t0 < 20000) {
    const m = document.getElementById("main");
    if (m && m.children.length && !document.querySelector('[aria-busy="true"]')) return true;
    await new Promise(r => setTimeout(r, 200));
  }
  return false;
})()"""

A11Y = r"""(() => {
  const out = {};
  out.landmarks = { nav: !!document.querySelector("nav"), main: !!document.querySelector("main"),
                    banner: !!document.querySelector("header[role=banner], header"), complementary: !!document.querySelector("aside") };
  const tables = [...document.querySelectorAll("table")];
  out.tables = tables.length;
  out.tables_without_th = tables.filter(t => !t.querySelector("th")).length;
  const inter = [...document.querySelectorAll("a[href], button, select, input, textarea, [role=button], [tabindex]")]
    .filter(e => e.id !== "main" && !e.closest("[hidden]") && !e.closest("dialog:not([open])"));
  out.interactive = inter.length;
  out.not_keyboard_reachable = inter.filter(e => e.tabIndex < 0 || e.disabled === undefined && e.getAttribute("role") === "button" && e.tabIndex < 0).map(e => e.outerHTML.slice(0, 80));
  out.unlabelled_controls = [...document.querySelectorAll("select, input:not([type=file])")]
    .filter(e => !e.labels?.length && !e.getAttribute("aria-label")).map(e => e.outerHTML.slice(0, 80));
  out.error_states = document.querySelectorAll("main .error").length;
  // numbers in exponent form as JavaScript prints them (1e+21, 5e-16); hashes such as 81e03e5 do not match
  out.exponent_numbers = (document.body.innerText.match(/\b\d+(\.\d+)?e[+-]\d+\b/gi) || []).slice(0, 5);
  out.horizontal_scroll = document.documentElement.scrollWidth > window.innerWidth;
  // a null or undefined passed to DOM append() shows up as literal text
  out.stray_null_text = (document.getElementById("main").innerText.match(/\b(null|undefined|NaN)\b/g) || []).slice(0, 3);
  return out;
})()"""


KEYS = """(() => {
  const vis = e => e.checkVisibility ? e.checkVisibility({ visibilityProperty: true }) : e.offsetParent !== null;
  const all = [...document.querySelectorAll("a[href], button, select, input:not([type=hidden]), textarea, summary, [tabindex]")]
    .filter(e => e.tabIndex >= 0 && !e.disabled && vis(e) && !e.closest("[hidden]") && !e.closest("dialog:not([open])"));
  all.forEach((e, i) => e.setAttribute("data-kw", String(i)));
  document.activeElement && document.activeElement.blur();
  window.__seen = new Set();
  document.addEventListener("focusin", ev => { const k = ev.target.getAttribute && ev.target.getAttribute("data-kw"); if (k !== null) window.__seen.add(k); }, true);
  return all.length;
})()"""


def key_walk(cdp, n):
    for _ in range(n):
        for t in ("keyDown", "keyUp"):
            cdp.call("Input.dispatchKeyEvent", type=t, key="Tab", code="Tab", windowsVirtualKeyCode=9, nativeVirtualKeyCode=9)
    return cdp.eval("""(() => { const all = [...document.querySelectorAll("[data-kw]")];
      const missed = all.filter(e => !window.__seen.has(e.getAttribute("data-kw"))).map(e => e.outerHTML.slice(0, 90));
      return { focusable: all.length, reached: window.__seen.size, missed: missed.slice(0, 8) }; })()""")


def shoot(cdp, path):
    for q in (75, 60, 45, 30):
        data = base64.b64decode(cdp.call("Page.captureScreenshot", format="jpeg", quality=q)["data"])
        if len(data) < MAX_BYTES:
            path.write_bytes(data)
            return len(data), q
    path.write_bytes(data)
    return len(data), q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8004")
    ap.add_argument("--port", type=int, default=9333)
    a = ap.parse_args()
    exe = next((b for b in BROWSERS if Path(b).exists()), None)
    if not exe:
        print("No Chromium browser (Edge or Chrome) found; the smoke test cannot run.")
        return 2
    SCREENS.mkdir(parents=True, exist_ok=True)
    created, results, fails = [], {"browser": Path(exe).name, "pages": [], "xss": {}, "base": a.base}, []
    for s in SAMPLES:
        created.append((s, http_json(f"{a.base}/api/platform/samples/{s}", data={})["id"]))
    xid = xss_upload(a.base)
    prof = tempfile.mkdtemp(prefix="cl_smoke_")
    proc = subprocess.Popen([exe, "--headless=new", f"--remote-debugging-port={a.port}", f"--user-data-dir={prof}",
                             "--window-size=1366,900", "--no-first-run", "--no-default-browser-check", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                tabs = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/json/list", timeout=2).read())
                page = next(t for t in tabs if t.get("type") == "page")
                break
            except Exception:
                time.sleep(0.2)
        cdp = CDP(page["webSocketDebuggerUrl"])
        for dom in ("Page", "Runtime", "Log"):
            cdp.call(f"{dom}.enable")
        cdp.call("Emulation.setDeviceMetricsOverride", width=1366, height=900, deviceScaleFactor=1, mobile=False)

        def open_page(uid, p):
            cdp.call("Page.navigate", url=f"{a.base}/platform")
            time.sleep(0.8)
            cdp.eval(f"localStorage.setItem('cl.upload', {json.dumps(uid)}); localStorage.setItem('cl.period', ''); true")
            cdp.call("Page.navigate", url=f"{a.base}/platform#/{p}")
            time.sleep(0.5)
            cdp.eval("location.reload(); true")
            time.sleep(0.8)
            return cdp.eval(WAIT)

        for s, uid in created:
            for p in PAGES:
                cdp.drain_errors()
                ok = open_page(uid, p)
                acc = cdp.eval(A11Y)
                errs = cdp.drain_errors()
                fn = SCREENS / f"{s}__{p.replace('/', '_')}.jpg"
                size, q = shoot(cdp, fn)
                rec = {"sample": s, "page": p, "loaded": ok, "console_errors": errs, "screenshot": fn.name, "bytes": size,
                       "jpeg_quality": q, "a11y": acc}
                results["pages"].append(rec)
                bad = [k for k, v in (("not loaded", not ok), ("console errors", errs), ("over 300 KB", size >= MAX_BYTES),
                                      ("error state shown", acc["error_states"]), ("table without th", acc["tables_without_th"]),
                                      ("not keyboard reachable", acc["not_keyboard_reachable"]),
                                      ("unlabelled control", acc["unlabelled_controls"]),
                                      ("missing landmark", not all(acc["landmarks"].values())),
                                      ("number in exponent form", acc["exponent_numbers"]),
                                      ("horizontal scroll", acc["horizontal_scroll"]),
                                      ("stray null/undefined text", acc["stray_null_text"])) if v]
                if bad and (s, p) in KNOWN and set(bad) <= {"console errors", "error state shown"} \
                        and all("/api/sim/model-parts" in e for e in errs):
                    rec["known_failure"] = KNOWN[(s, p)]
                    bad = []
                if bad:
                    fails.append(f"{s} {p}: {', '.join(bad)}")
                print(f"{s:22s} {p:22s} loaded={ok} errors={len(errs)} {size // 1024} KB q{q} tables={acc['tables']} {'FAIL ' + ', '.join(bad) if bad else 'ok'}")

        # tablet width 1024 x 768 on the SYNTHETIC sample
        syn = dict(created)["synthetic_factory"]
        cdp.call("Emulation.setDeviceMetricsOverride", width=1024, height=768, deviceScaleFactor=1, mobile=False)
        results["tablet"] = []
        for p in TABLET:
            cdp.drain_errors()
            ok = open_page(syn, p)
            acc = cdp.eval(A11Y)
            errs = cdp.drain_errors()
            fn = SCREENS / f"tablet1024__{p}.jpg"
            size, q = shoot(cdp, fn)
            results["tablet"].append({"page": p, "loaded": ok, "console_errors": errs, "horizontal_scroll": acc["horizontal_scroll"],
                                      "screenshot": fn.name, "bytes": size})
            bad = [k for k, v in (("not loaded", not ok), ("console errors", errs), ("horizontal scroll", acc["horizontal_scroll"]),
                                  ("over 300 KB", size >= MAX_BYTES)) if v]
            if bad:
                fails.append(f"tablet {p}: {', '.join(bad)}")
            print(f"tablet1024 {p:20s} {'FAIL ' + ', '.join(bad) if bad else 'ok'} {size // 1024} KB")
        cdp.call("Emulation.setDeviceMetricsOverride", width=1366, height=900, deviceScaleFactor=1, mobile=False)

        # keyboard walk: Tab through the page; every visible focusable control must receive focus
        results["keyboard"] = {}
        for p in KEYWALK:
            open_page(syn, p)
            n = cdp.eval(KEYS)
            kw = key_walk(cdp, n + 10)
            results["keyboard"][p] = kw
            if kw["missed"] or kw["reached"] < kw["focusable"]:
                fails.append(f"keyboard {p}: {kw}")
            print(f"keyboard {p:12s} focusable={kw['focusable']} reached={kw['reached']} {'ok' if not kw['missed'] else 'FAIL ' + str(kw['missed'])}")

        # XSS on the new inputs: scenario coefficient note, assistant question, pathway property field
        def flagless(page_js):
            return cdp.eval(f"""(async () => {{ {page_js}
              const m = document.getElementById("main");
              for (let t = 0; t < 100; t++) {{ if (m.innerText.includes({json.dumps(XSS)}) || m.querySelector(".error")) break;
                                              await new Promise(r => setTimeout(r, 200)); }}
              return {{ window_xss: window.__xss === undefined ? null : window.__xss, injected_b: [...m.querySelectorAll("b")].some(b => b.textContent === "bold-test"),
                        injected_img: !!m.querySelector("img"), injected_script: !!m.querySelector("script"), shown_as_text: m.innerText.includes({json.dumps(XSS)}),
                        api_error_shown: !!m.querySelector(".error") }}; }})()""")
        xin = {}
        open_page(syn, "scenarios")
        xin["scenario_note"] = flagless(f"""document.querySelector("#sc-name").value = "smoke_xss";
            document.querySelector('input[id^="cf-c_bf_slag_cement"]').value = "0.5"; document.querySelector("#cf-by").value = "Smoke Test";
            document.querySelector("#cf-note").value = {json.dumps(XSS)}; document.querySelector("main form.card").requestSubmit();""")
        open_page(syn, "assistant")
        xin["assistant_question"] = flagless(f"""document.querySelector("#as-q").value = {json.dumps(XSS)};
            document.querySelector("main form.chat-form").requestSubmit();""")
        open_page(syn, "pathways")
        xin["pathway_property"] = flagless(f"""await new Promise(r => setTimeout(r, 1500)); const i = document.querySelector("#pw-iron"); i.value = {json.dumps(XSS)};
            i.dispatchEvent(new Event("input")); [...document.querySelectorAll("main button")].find(b => b.textContent === "Show pathways").click();""")
        for k, v in xin.items():
            ok = v["window_xss"] is None and not (v["injected_b"] or v["injected_img"] or v["injected_script"])
            ok = ok and (v["shown_as_text"] or (k == "pathway_property" and v["api_error_shown"]))
            if not ok:
                fails.append(f"xss {k}: {v}")
            print(f"xss {k:20s} {'ok' if ok else 'FAIL'} {v}")
        results["xss_new_inputs"] = xin

        # XSS: the material name must render as text on the pages that show it
        for p in ("provenance", "upload", "family/_unclassified"):
            cdp.drain_errors()
            open_page(xid, p)
            chk = cdp.eval(f"""(() => ({{ shown_as_text: document.getElementById("main").innerText.includes({json.dumps(XSS)}),
                window_xss: window.__xss === undefined ? null : window.__xss,
                injected_script: !!document.querySelector("main script"), injected_b: [...document.querySelectorAll("main b")].some(b => b.textContent === "bold-test"),
                injected_img: !!document.querySelector("main img") }}))()""")
            chk["console_errors"] = cdp.drain_errors()
            results["xss"][p] = chk
            ok = chk["shown_as_text"] and chk["window_xss"] is None and not (chk["injected_script"] or chk["injected_b"] or chk["injected_img"])
            if not ok:
                fails.append(f"xss {p}: {chk}")
            print(f"xss {p:22s} {'ok' if ok else 'FAIL'} {chk}")
            if p == "provenance":
                size, q = shoot(cdp, SCREENS / "xss_test__provenance.jpg")
                results["xss"]["screenshot"] = "xss_test__provenance.jpg"
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(prof, ignore_errors=True)
        for _, uid in created + [("xss", xid)]:
            shutil.rmtree(ROOT / "uploads" / uid, ignore_errors=True)
    results["failures"] = fails
    (SCREENS / "ui_smoke_results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print("FAILURES:" if fails else "all checks passed", *fails, sep="\n  ")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
