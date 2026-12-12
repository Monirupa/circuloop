"""Assistant endpoints (B5). No existing endpoint changes (POST /api/chat is untouched).

POST /api/assistant/chat {upload_id, session_id, message}
     -> {answer, citations, steps, mode, verified, proposals, budget}; 429 when the model-call budget is spent
GET  /api/assistant/status                 mode, model name (never the key), limits, remaining budget
GET  /api/assistant/session/{session_id}   history (404 if unknown)
POST /api/assistant/proposals/{id}/confirm {by}  forwards to the EXISTING endpoint function with the person's name;
                                                 it adds no write path of its own
Access: if CIRCULOOP_CHAT_ACCESS_CODE is set, requests must send it in the X-Circuloop-Access header (403 otherwise);
if it is not set and the request is not from localhost, answers are offline only.
"""
import os

from fastapi import APIRouter, Body, HTTPException, Request

from graph.routes import _load

from . import service, store

router = APIRouter()
LOCAL = {"127.0.0.1", "::1", "localhost", "testclient"}


def _access(request: Request):
    code = os.environ.get("CIRCULOOP_CHAT_ACCESS_CODE")
    local = (request.client.host if request.client else "") in LOCAL
    if code:
        if request.headers.get("x-circuloop-access") != code:
            raise HTTPException(403, "access code required in the X-Circuloop-Access header")
        return None
    return None if local else "public deployment without an access code: offline mode only"


@router.post("/api/assistant/chat")
def assistant_chat(request: Request, body: dict = Body(...)):
    offline_reason = _access(request)
    if not isinstance(body, dict) or not all(isinstance(body.get(k), str) and body.get(k) for k in ("upload_id", "session_id", "message")):
        raise HTTPException(400, "body must be {upload_id, session_id, message}")
    if len(body["message"]) > 2000:
        raise HTTPException(400, "message longer than 2000 characters")
    _load(body["upload_id"])                                       # 404 / 409 as before
    try:
        return service.chat(body["upload_id"], body["session_id"], body["message"], offline_reason=offline_reason)
    except service.BudgetExceeded as e:
        raise HTTPException(429, str(e))


@router.get("/api/assistant/status")
def assistant_status(request: Request):
    return service.status(is_local=(request.client.host if request.client else "") in LOCAL)


@router.get("/api/assistant/session/{session_id}")
def assistant_session(session_id: str):
    h = store.history(session_id)
    if h is None:
        raise HTTPException(404, f"unknown session {session_id!r}")
    return {"session_id": session_id, "history": h}


@router.post("/api/assistant/proposals/{pid}/confirm")
def confirm(pid: str, request: Request, body: dict = Body(...)):
    _access(request)
    p = store.get_proposal(pid)
    if p is None:
        raise HTTPException(404, f"unknown proposal {pid!r}")
    if p["status"] != "proposed":
        raise HTTPException(409, f"proposal already {p['status']}")
    by = body.get("by") if isinstance(body, dict) else None
    if not isinstance(by, str) or not by.strip():
        raise HTTPException(400, "'by' (the confirming person) is required")
    up, pay = p["upload_id"], p["payload"] or {}
    if p["action"] == "insight_status":
        from insights.routes import set_status
        res = set_status(up, pay.get("insight_id", ""), {"status": pay.get("status"), "by": by.strip()})
    elif p["action"] == "save_scenario":
        from sim.routes import run
        res = run({"upload_id": up, "scenario": pay.get("scenario")})
    elif p["action"] in ("apply_mapping", "unit_override"):
        from ingest.api import upload_mapping
        res = upload_mapping(up, pay.get("mapping") or {})
    else:
        raise HTTPException(422, f"unknown action {p['action']!r}")
    store.mark_proposal(pid, status="confirmed", confirmed_by=by.strip(), confirmed_at=store.now())
    return {"proposal": store.get_proposal(pid), "forwarded_to": p["action"], "result_summary": {k: res[k] for k in list(res)[:6]}}
