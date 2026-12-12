"""Assistant turn (B1 rules): access and mode, budget, live tool loop or offline answer, number verifier with one retry
and a verified-summary fallback, key redaction, citations, proposals, logging (never the key)."""
import os
import re

from . import offline, store
from .agents import ROLES, route, run_live
from .verify import check

DEFAULT_MODEL = "claude-opus-5-5"     # checked 2026-12-12 on Anthropic's Models overview page (RESEARCH_NOTES B1)


class BudgetExceeded(Exception):
    pass


def settings():
    L = store.limits()
    return {"model": os.environ.get("CIRCULOOP_MODEL", DEFAULT_MODEL), "max_tokens": L["max_tokens"], "max_rounds": L["max_rounds"],
            "effort": os.environ.get("CIRCULOOP_EFFORT", "low"), "fallbacks": os.environ.get("CIRCULOOP_FALLBACKS", "on") != "off"}


def live_client():
    """A real client only when a key is set and the SDK is installed; otherwise None (offline)."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None, "no ANTHROPIC_API_KEY in the environment"
    try:
        import anthropic
    except ImportError:
        return None, "the anthropic SDK is not installed"
    return anthropic.Anthropic(), None


def redact(text):
    key = os.environ.get("ANTHROPIC_API_KEY")
    return text.replace(key, "[redacted]") if key and text else text


def citations(steps, outputs):
    cites = []
    for s, o in zip(steps, outputs):
        out = o["output"]
        c = {"tool": s["tool"], "result_id": out.get("result_id")}
        if s["tool"] == "get_insights":
            c["insight_ids"] = [i["id"] for i in out.get("insights", [])][:20]
        if s["tool"] == "get_balance":
            c["balance_rows"] = [r["result_id"] for r in out.get("rows", [])][:20]
        if s["tool"] == "get_lineage":
            c["facts"] = [{"fact_id": p["fact_id"], "source_doc": p["source_doc"], "page": p["page"]} for p in out.get("path", [])]
        cites.append(c)
    return cites


def verified_summary(outputs):
    parts = []
    for o in outputs:
        out = o["output"]
        line = f"{o['tool']} [{out.get('result_id')}]"
        if "insights" in out:
            line += ": " + " ".join(i["statement"] for i in out["insights"][:3])
        elif "families" in out:
            line += ": " + ", ".join(f"{c['name']} {c['status']}" for c in out["families"])
        parts.append(line)
    return "verified summary (assistant answer withheld): " + ("; ".join(parts) or "no tool results")


def proposals_from(outputs):
    return [o["output"]["proposal"] for o in outputs if o["tool"] == "propose_action" and "proposal" in o["output"]]


def chat(upload_id, session_id, message, client=None, offline_reason=None):
    """client: an injected client (tests use a fake); None -> live if a key and the SDK are available, else offline."""
    b = store.budget(session_id)
    mode, reason = "offline", offline_reason
    if client is None and offline_reason is None:
        client, reason = live_client()
    if client is not None and offline_reason is None:
        if b["remaining"] <= 0:
            raise BudgetExceeded(f"model-call limit reached (session {b['session_used']}/{b['session_limit']}, "
                                 f"day {b['daily_used']}/{b['daily_limit']}); try again later or ask offline questions")
        mode = "live"
    s = settings()
    if mode == "offline" or offline.REFUSE.search(message.lower()):
        r = offline.answer(upload_id, message)
        steps, outputs, text = r["steps"], r["outputs"], r["answer"]
        if mode == "live":
            mode, reason = "offline", "refused before any model call (rule B1)"
    else:
        def on_call():
            if store.budget(session_id)["remaining"] <= 0:
                raise BudgetExceeded("model-call limit reached during this question")
            store.count_call(session_id)
        roles = route(message)
        r = run_live(client, s, upload_id, message, roles, on_call)
        steps, outputs, text = r["steps"], r["outputs"], r["answer"]
        if r["refused"]:
            text = verified_summary(outputs)
    text = redact(text)
    v = check(text, [o["output"] for o in outputs])
    verified = v["ok"]
    if not verified and mode == "live":
        def on_call2():
            if store.budget(session_id)["remaining"] <= 0:
                raise BudgetExceeded("model-call limit reached during the retry")
            store.count_call(session_id)
        retry_msg = (message + f"\n\n(Your previous answer contained numbers not found in the tool results: {v['untraced']}. "
                     "Answer again using only numbers that appear in the tool results, or no numbers.)")
        r2 = run_live(client, s, upload_id, retry_msg, route(message), on_call2)
        steps += r2["steps"]
        outputs += r2["outputs"]
        text = redact(r2["answer"])
        verified = check(text, [o["output"] for o in outputs])["ok"]
    if not verified:
        text = verified_summary(outputs)
        verified = check(text, [o["output"] for o in outputs])["ok"]
    result = {"answer": text, "citations": citations(steps, outputs), "steps": steps, "mode": mode, "offline_reason": reason,
              "verified": verified, "proposals": proposals_from(outputs), "budget": store.budget(session_id)}
    store.append_history(session_id, {"upload_id": upload_id, "question": message, "answer": text, "mode": mode,
                                      "verified": verified, "steps": steps})
    store.log({"session": session_id, "upload_id": upload_id, "question": message, "tool_calls": steps, "answer": text, "mode": mode})
    return result


def status(is_local=True):
    _, reason = live_client()
    s = settings()
    code = bool(os.environ.get("CIRCULOOP_CHAT_ACCESS_CODE"))
    mode = "live" if reason is None and (code or is_local) else "offline"
    return {"mode": mode, "offline_reason": reason if reason else (None if mode == "live" else "public deployment without an access code"),
            "model": s["model"], "max_tokens": s["max_tokens"], "max_rounds": s["max_rounds"], "effort": s["effort"],
            "fallbacks": s["fallbacks"], "access_code_required": code, "limits": store.limits(), "budget_today": store.budget("_status"),
            "roles": {k: v["tools"] for k, v in ROLES.items()}}
