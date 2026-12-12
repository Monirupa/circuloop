"""Assistant state under uploads/_assistant/ (git-ignored): sessions, proposals, budget counters, logs.
The API key is never written anywhere; logs hold the question, tool calls and answer only."""
import json
import os
import secrets
from datetime import datetime, timezone

from ingest.store import UPLOADS

BASE = UPLOADS / "_assistant"


def _f(name):
    BASE.mkdir(parents=True, exist_ok=True)
    return BASE / name


def _read(name, default):
    p = _f(name)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def _write(name, data):
    _f(name).write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def limits():
    g = lambda k, d: int(os.environ.get(k, d))
    return {"max_tokens": g("CIRCULOOP_MAX_TOKENS", 800), "max_rounds": 6,
            "session_calls": g("CIRCULOOP_SESSION_CALLS", 20), "daily_calls": g("CIRCULOOP_DAILY_CALLS", 100)}


def budget(session_id):
    b = _read("budget.json", {})
    day = now()[:10]
    used_day = b.get("days", {}).get(day, 0)
    used_s = b.get("sessions", {}).get(session_id, 0)
    L = limits()
    return {"day": day, "daily_used": used_day, "daily_limit": L["daily_calls"], "session_used": used_s,
            "session_limit": L["session_calls"], "remaining": max(0, min(L["daily_calls"] - used_day, L["session_calls"] - used_s))}


def count_call(session_id):
    b = _read("budget.json", {})
    day = now()[:10]
    b.setdefault("days", {})[day] = b.get("days", {}).get(day, 0) + 1
    b.setdefault("sessions", {})[session_id] = b.get("sessions", {}).get(session_id, 0) + 1
    _write("budget.json", b)


def append_history(session_id, entry):
    h = _read("sessions.json", {})
    h.setdefault(session_id, []).append({"at": now(), **entry})
    _write("sessions.json", h)


def history(session_id):
    return _read("sessions.json", {}).get(session_id)


def log(entry):
    """Question, tool calls and answer only (never the key or headers)."""
    with open(_f("log.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": now(), **entry}, default=str) + "\n")


def new_proposal(upload_id, action, payload):
    p = {"id": secrets.token_hex(6), "upload_id": upload_id, "action": action, "payload": payload, "status": "proposed",
         "created": now()}
    ps = _read("proposals.json", {})
    ps[p["id"]] = p
    _write("proposals.json", ps)
    return p


def get_proposal(pid):
    return _read("proposals.json", {}).get(pid)


def mark_proposal(pid, **kw):
    ps = _read("proposals.json", {})
    ps[pid].update(kw)
    _write("proposals.json", ps)
    return ps[pid]
