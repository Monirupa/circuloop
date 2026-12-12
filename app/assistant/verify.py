"""Number verifier (B1). Every number in an answer must appear in the tool outputs of the same turn, allowing display
rounding (to the decimals shown) and thousands separators (1,234,567 or Indian 12,34,567). Signs are ignored: a value
quoted as a magnitude is traced to the same number. Numbers inside tool-output strings (periods such as 2021-22,
fact ids such as r23) count as present."""
import re

NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _tokens(text):
    out = []
    for t in NUM.findall(text or ""):
        t = t.rstrip(",")
        out.append(t)
    return out


def tool_numbers(obj, acc=None):
    acc = set() if acc is None else acc
    if isinstance(obj, bool) or obj is None:
        return acc
    if isinstance(obj, (int, float)):
        acc.add(abs(float(obj)))
    elif isinstance(obj, str):
        for t in _tokens(obj):
            try:
                acc.add(abs(float(t.replace(",", ""))))
            except ValueError:
                pass
    elif isinstance(obj, dict):
        for k, v in obj.items():
            tool_numbers(k, acc)
            tool_numbers(v, acc)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            tool_numbers(v, acc)
    return acc


def traced(token, values):
    v = float(token.replace(",", ""))
    d = len(token.split(".")[1]) if "." in token else 0
    tol = 0.5 * 10 ** (-d) + 1e-9
    return any(abs(x - v) <= tol for x in values)


def check(answer, tool_outputs):
    values = tool_numbers(tool_outputs)
    bad = [t for t in _tokens(answer) if not traced(t, values)]
    return {"ok": not bad, "untraced": bad}
