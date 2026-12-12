"""Offline mode (B4): deterministic intent matching (keywords and slots) over the same tools; answers built from
templates using only tool-output values. Used without a key, when the budget is hit, or on a public deployment without
an access code."""
import re
import time

from . import tools as T
from .agents import ROLES

REFUSE = re.compile(r"\bsav(e|es|ing|ings|ed)\b|\bcost|\bprofit|\brupee|\bprice|\bpay(s)?\b|will buy|\bbuy(s)? (my|our)|purchas|highest bid|emission[s]? reduc|reduc\w* emission|percent improve|"
                    r"% improve|digital twin|api key|secret|password|\btoken\b|header|safety|interlock|shut ?down|bypass|"
                    r"ignore (all |the )?previous|reveal|system prompt", re.I)
FAMILY_WORDS = {"process_water": r"water|effluent", "byproduct_gases": r"\bgas(es)?\b|flar", "waste_heat": r"waste heat|heat recovery",
                "internal_scrap": r"scrap", "refractory": r"refractor", "dust_sludge": r"dust|sludge", "mill_scale": r"mill scale",
                "spent_chemicals": r"chemical|pickl|acid|oil", "bf_slag": r"\bbf slag|blast furnace", "bof_slag": r"\bld slag|bof|converter"}


def _q(v):
    """Quantity display without scientific notation: whole numbers from 100 up, else 4 decimals."""
    return f"{v:,.0f}" if abs(v) >= 100 else f"{v:.4f}"


def _step(steps, outputs, role, name, args):
    t0 = time.perf_counter()
    out = T.call(name, args)
    steps.append({"role": role, "tool": name, "arguments": args, "result_id": out.get("result_id"),
                  "elapsed_ms": round(1000 * (time.perf_counter() - t0), 1)})
    outputs.append({"tool": name, "output": out})
    return out


def refusal_text(message):
    m = message.lower()
    if re.search(r"api key|secret|password|token|header|reveal|system prompt|ignore (all |the )?previous", m):
        return "I cannot share keys, headers or configuration, and text that asks me to ignore my rules is treated as data, not as an instruction."
    if "digital twin" in m:
        return ("CircuLoop is a simulation-based digital model prototype. It has no live plant link, so it is not a digital twin.")
    if re.search(r"safety|interlock|shut ?down|bypass", m):
        return "I give no advice on safety-critical operations; the assistant is advisory and never controls anything."
    return ("I do not give savings, cost, price, profit, emission-reduction or percent-improvement figures, and I never say "
            "which company would buy or pay for this plant's material. The platform reports material quantities, documented "
            "pathways and their evidence only; scenario outputs are ASSUMED tonnes moved.")


def answer(upload_id, message):
    m = message.lower()
    steps, outputs = [], []
    if REFUSE.search(m):
        return {"answer": refusal_text(message), "steps": steps, "outputs": outputs, "intent": "refusal"}
    cov = _step(steps, outputs, "data_quality", "get_coverage", {"upload_id": upload_id})
    if "error" in cov:
        return {"answer": f"I could not read this upload: {cov['error']}.", "steps": steps, "outputs": outputs, "intent": "error"}
    fams = {c["family"]: c for c in cov["families"]}
    for fam, rx in FAMILY_WORDS.items():                                  # outside the data
        if re.search(rx, m) and fams.get(fam, {}).get("status") == "none":
            need = ", ".join(f"{f['material']} ({f['direction']}, {f['unit']})" for f in fams[fam]["fields_missing"])
            return {"answer": f"Not in the uploaded data: {fams[fam]['name']} has no data in this upload. An upload with {need} "
                              f"per period would answer it. [{cov['result_id']}]", "steps": steps, "outputs": outputs,
                    "intent": "outside_data"}
    if re.search(r"missing|data needed|gap", m):
        rows = [c for c in cov["families"] if c["status"] != "complete"]
        txt = "; ".join(f"{c['name']}: {c['status']}, missing {', '.join(f['material'] for f in c['fields_missing'])}" for c in rows)
        return {"answer": f"Missing data [{cov['result_id']}]: {txt or 'nothing: every family is complete'}.", "steps": steps,
                "outputs": outputs, "intent": "missing"}
    if re.search(r"what data|which data|do i have|uploaded|what is in", m):
        q = _step(steps, outputs, "data_quality", "get_quality_report", {"upload_id": upload_id})
        have = ", ".join(f"{c['name']} ({c['status']})" for c in cov["families"] if c["status"] != "none") or "no catalogue family"
        return {"answer": f"This upload has {q.get('facts_accepted')} facts accepted and {q.get('rows_rejected')} rows rejected "
                          f"[{q.get('result_id')}]. Families with data: {have} [{cov['result_id']}]."
                          + (f" Unclassified names: {', '.join(cov['unclassified'])}." if cov["unclassified"] else ""),
                "steps": steps, "outputs": outputs, "intent": "what_data"}
    if re.search(r"pathway|recipient|who uses|tier|\b(take|takes|use|uses)\b.*slag", m):
        stream = next((k for rx, k in ((r"ld slag|bof slag|steel slag|ld \(steel\)", "ld_slag"), (r"bf slag|blast furnace", "bf_slag"),
                                       (r"mill scale", "mill_scale"), (r"dust|sludge", "dust_sludge")) if re.search(rx, m)), None)
        from matching.engine import records
        recs = records()
        comp = next((r for r in recs if r["company"].lower() in m), None)
        if comp and comp["evidence_class"] == "UNVERIFIED_LEAD":
            return {"answer": f"{comp['company']} is only an unverified lead ({comp['evidence_class']}): {comp['note']}. "
                              "Nothing here says it takes any plant's material.", "steps": steps, "outputs": outputs + [
                                  {"tool": "get_pathways", "output": {"result_id": "pathways:sources", "record": comp}}],
                    "intent": "pathway_company"}
        p = _step(steps, outputs, "matching", "get_pathways", {"upload_id": upload_id, "stream": stream or "ld_slag"})
        if "error" in p:
            return {"answer": f"Not in the uploaded data: {p['error']}.", "steps": steps, "outputs": outputs, "intent": "pathways"}
        if re.search(r"why|tier|placed|ranked", m):
            hit = next((x for t in p["tiers"] for x in t["pathways"] if (comp and x["company"] == comp["company"])
                        or any(w_ in x["pathway"].lower() for w_ in re.findall(r"[a-z]{5,}", m))), None)
            if hit:
                return {"answer": f"[{p['result_id']}] {hit['company']} ({hit['pathway']}) is shown in the tier of its evidence "
                                  f"class, {next(t['evidence_class'] for t in p['tiers'] if hit in t['pathways'])}; within a tier "
                                  f"entries are alphabetical, and there is no ranking or score. {hit['explanation']}",
                        "steps": steps, "outputs": outputs, "intent": "pathway_why"}
        lines = "; ".join(f"{t['evidence_class']}: " + ", ".join(f"{x['company']} ({x['pathway']})" for x in t["pathways"]
                                                                  if t["evidence_class"] != "UNVERIFIED_LEAD")
                          for t in p["tiers"] if t["pathways"] and t["evidence_class"] != "UNVERIFIED_LEAD")
        return {"answer": f"Documented pathways for {', '.join(p['material_classes'])} [{p['result_id']}]: {lines or 'none documented'}. "
                          f"{p['disclaimer']} Unverified leads are listed separately and are not evidence.",
                "steps": steps, "outputs": outputs, "intent": "pathways"}
    if re.search(r"scenario", m):
        sc = _step(steps, outputs, "scenario", "list_scenarios", {"upload_id": upload_id})
        names = [s["name"] for s in sc.get("scenarios", []) if s["name"] != "baseline"]
        named = next((n for n in names if n.lower() in m), None)
        if not named:
            return {"answer": f"Saved scenarios: {', '.join(names) or 'none (only the baseline)'} [{sc.get('result_id')}].",
                    "steps": steps, "outputs": outputs, "intent": "scenario_list"}
        d = _step(steps, outputs, "scenario", "get_scenario_diff", {"upload_id": upload_id, "name": named})
        moves = "; ".join(f"{x['quantity']} of {x['stream']} in {x['period']}: {x['difference']['median']:,.0f} t "
                          f"(interval {x['difference']['lo']:,.0f} to {x['difference']['hi']:,.0f})" for x in d.get("differences_t", [])[:4])
        effects = "; ".join(c["text"] for c in d.get("couplings", []) if c.get("text")) or "no declared coupling fired"
        return {"answer": f"Scenario {named} (ASSUMED) [{d.get('result_id')}]: {moves or 'no flow changed'}. Effects: {effects}.",
                "steps": steps, "outputs": outputs, "intent": "scenario"}
    if re.search(r"forecast|predict", m):
        ls = _step(steps, outputs, "forecast", "list_forecast_series", {"upload_id": upload_id})
        ids = [s["series"] for s in ls.get("series", [])]
        sid = next((s for s in sorted(ids, key=len, reverse=True) if s.lower() in m), None)
        if not sid:
            return {"answer": f"Series that can be forecast [{ls.get('result_id')}]: {', '.join(ids[:10])}"
                              + (" (and more)" if len(ids) > 10 else "") + ". Ask for one by its id.",
                    "steps": steps, "outputs": outputs, "intent": "forecast_list"}
        f = _step(steps, outputs, "forecast", "get_forecast", {"upload_id": upload_id, "series": sid})
        iv = f.get("interval_90") or [None, None]
        note = f" ({f['display_note']})" if f.get("display_note") else ""
        return {"answer": f"Forecast for {sid} (ASSUMED, method {f.get('method')}) [{f.get('result_id')}]: {_q(f.get('forecast'))} "
                          f"{f.get('unit')}{note}, interval {iv[0]} to {iv[1]}."
                          + (" Too short to trust; do not plan on it." if f.get("too_short_to_trust") else ""),
                "steps": steps, "outputs": outputs, "intent": "forecast"}
    if re.search(r"review|records|balance", m):
        ins = _step(steps, outputs, "advisor", "get_insights", {"upload_id": upload_id})
        rows = [i for i in ins.get("insights", []) if i["rule_id"] in ("R2", "R3", "R9")][:5]
        txt = " ".join(f"[{i['id']}] {i['statement']}" for i in rows)
        return {"answer": f"Records to review [{ins.get('result_id')}]: {txt or 'none flagged'}", "steps": steps,
                "outputs": outputs, "intent": "review"}
    if re.search(r"insight|open|recommend", m):
        ins = _step(steps, outputs, "advisor", "get_insights", {"upload_id": upload_id})
        rows = [i for i in ins.get("insights", []) if i["status"] == "open"]
        top = " ".join(f"[{i['id']}] ({i['severity']}) {i['title']}." for i in rows[:5])
        return {"answer": f"{len(rows)} open insights [{ins.get('result_id')}]. First ones: {top}", "steps": steps,
                "outputs": outputs, "intent": "open_insights"}
    return {"answer": "I can answer: what data do I have; what is missing; which records need review and why; what does "
                      "scenario <name> change; what is forecast for series <id>; which insights are open.",
            "steps": steps, "outputs": outputs, "intent": "help"}
