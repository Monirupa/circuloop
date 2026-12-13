"""Paper tables straight from the results files (Phase 8D). No number is typed by hand.

Writes docs/paper/tables/<name>.csv and <name>.md. Each .md file begins with its source file(s) and SHA-256.
Values are copied; the only transformations are named in each table's note (rounding for display, counting rows,
pivoting). Run: venv\\Scripts\\python.exe -I scripts\\build_paper_tables.py
"""
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "paper" / "tables"


def sha(p):
    return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()


def read_csv(p):
    with open(ROOT / p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def cell(v):
    """Display only: floats to at most 3 decimals, never exponent notation; everything else as written."""
    if isinstance(v, float):
        return f"{v:,.3f}".rstrip("0").rstrip(".") if abs(v) < 1e15 else f"{v:,.0f}"
    if isinstance(v, str) and re.fullmatch(r"-?\d+\.\d{4,}(e-?\d+)?", v):
        return cell(float(v))
    return "" if v is None else str(v)


def write(name, title, sources, cols, rows, note):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"{name}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
    head = "\n".join(f"Source: `{s}` (SHA-256 `{sha(s)}`)" for s in sources)
    md = [head, "", f"# {title}", "", note, "", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    md += ["| " + " | ".join(cell(r.get(c)).replace("|", "/") for c in cols) + " |" for r in rows]
    (OUT / f"{name}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return name, len(rows)


def md_tables(p):
    """Markdown tables of a results .md file as lists of dict rows."""
    lines = (ROOT / p).read_text(encoding="utf-8").splitlines()
    out, cur = [], None
    for ln in lines:
        if ln.startswith("|"):
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if cur is None:
                cur = {"cols": cells, "rows": []}
            elif not set("".join(cells)) <= set("-: "):
                cur["rows"].append(dict(zip(cur["cols"], cells)))
        elif cur is not None:
            out.append(cur); cur = None
    if cur:
        out.append(cur)
    return out


def main():
    made = []
    # 1 consistency check: injected errors (real Form V records)
    c = json.loads((ROOT / "results/consistency_evaluation.json").read_text(encoding="utf-8"))
    rows = [{"error_type": k, **v} for k, v in c["summary"]["by_error_type"].items()]
    rows += [{"error_type": k, **c["summary"][k]} for k in ("user_types_combined", "all_types_combined") if isinstance(c["summary"].get(k), dict)]
    cols = ["error_type", "trials", "applicable", "not_applicable", "detected", "detection_rate", "detected_by_balance",
            "detected_by_validators", "false_alarm_row_checks", "false_alarm_rows", "false_alarm_rate"]
    made.append(write("consistency_injected_errors", "Record-consistency check: injected errors on the public Form V records",
                      ["results/consistency_evaluation.json"], cols, rows,
                      f"Tolerance {c['tolerance_pct']} %; {c['rows_flagged_on_clean_data']} of {c['rows_total']} rows already flagged on clean data. "
                      "Rates are fractions (0 to 1) as stored. Limitations: " + " ".join(c["limitations"])))
    # 2 synthetic sweep
    r = read_csv("results/consistency_evaluation_synthetic_summary.csv")
    made.append(write("consistency_synthetic_sweep", "Record-consistency check: synthetic sweep (SYNTHETIC data)",
                      ["results/consistency_evaluation_synthetic_summary.csv"], list(r[0]), r,
                      "SYNTHETIC: injected errors on generated records; tests the code path, not the plant. Copied row by row."))
    # 3, 4 simulation validation (shares) and production-driven
    for name, src, title in (("simulation_validation", "results/simulation_validation.csv", "Slag simulation: held-out validation (routing)"),
                             ("simulation_validation_production", "results/simulation_validation_production.csv", "Slag simulation: production-driven variant")):
        r = read_csv(src)
        made.append(write(name, title, [src], list(r[0]), r,
                          "Copied row by row; pct_error columns are signed percentage errors against the printed value. "
                          "'naive' columns are the baselines. Per the notes, the LD routing model is worse than the naive baseline."))
    # 5 plausibility
    for name, src in (("slag_plausibility", "results/slag_plausibility.csv"), ("slag_plausibility_production", "results/slag_plausibility_production.csv")):
        r = read_csv(src)
        made.append(write(name, "Slag generation plausibility against the published kg per tonne band", [src], list(r[0]), r,
                          "Copied row by row. Band source: Indian Minerals Yearbook 2018 (see the catalogue entry); rows say which inputs are text-extraction only."))
    # 6 energy walk-forward with the 00:00 sensitivity (ordering B)
    r = read_csv("results/energy_walkforward.csv")
    models = list(dict.fromkeys(x["model"] for x in r))
    piv = defaultdict(dict)
    for x in r:
        piv[(x["ordering"], int(x["fold"]))][x["model"]] = float(x["mae"])
    rows = [{"ordering": o, "fold": f, **{m: v.get(m) for m in models}} for (o, f), v in sorted(piv.items())]
    made.append(write("energy_walkforward", "Energy forecast: walk-forward MAE (kWh) per fold; ordering B = 00:00 rows moved to the next day",
                      ["results/energy_walkforward.csv", "results/energy_walkforward.md"], ["ordering", "fold"] + models, rows,
                      "UCI Steel Industry Energy Consumption (DAEWOO Steel, Korea, CC BY 4.0): a different plant from the slag data. "
                      "Pivot of the MAE column only (RMSE and R squared are in the source). Ordering B is the 00:00 sensitivity described in energy_walkforward.md."))
    # 7 SHAP top features
    t = md_tables("results/energy_shap.md")[0]
    made.append(write("energy_shap_top_features", "Energy model: mean absolute SHAP per feature", ["results/energy_shap.md"], t["cols"], t["rows"],
                      "First table of energy_shap.md, copied. SHAP shows what the model uses, not what causes energy use."))
    # 8 post-hoc routing
    r = read_csv("results/routing_walkforward_posthoc.csv")
    made.append(write("routing_walkforward_posthoc", "POST-HOC: routing walk-forward (chosen after seeing the validation results)",
                      ["results/routing_walkforward_posthoc.csv"], list(r[0]), r,
                      "POST-HOC analysis: designed after the pre-registered validation was seen. Do not report it as a pre-planned test."))
    # 9 network injected errors: counts by label, error and outcome
    r = read_csv("results/network_evaluation.csv")
    cnt = Counter((x["label"], x["error"], x["outcome"]) for x in r)
    rows = [{"data": a, "error": b, "outcome": o, "rows": n} for (a, b, o), n in sorted(cnt.items())]
    made.append(write("network_injected_errors", "Process network: injected-error outcomes (counts of rows)", ["results/network_evaluation.csv"],
                      ["data", "error", "outcome", "rows"], rows, "Counts of rows of network_evaluation.csv by data set, error and outcome."))
    # 10 matching: evidence classes
    r = read_csv("data/matching/pathways.csv")
    cnt = Counter(x["evidence_class"] for x in r)
    rows = [{"evidence_class": k, "records": v, "companies": "; ".join(sorted({x["company"] for x in r if x["evidence_class"] == k}))} for k, v in cnt.most_common()]
    made.append(write("matching_evidence_classes", "By-product matching: records by evidence class", ["data/matching/pathways.csv"],
                      ["evidence_class", "records", "companies"], rows,
                      "Counts of pathway records. Every quote awaits the team's visual check (docs/verification/). No company is a buyer of any plant's material."))
    traceability()
    print("\n".join(f"{n}: {k} rows" for n, k in made))


def traceability():
    """docs/paper/TRACEABILITY_FOR_PAPER.md from the table in docs/DESIGN_TRACEABILITY.md, with columns for the team."""
    src = "docs/DESIGN_TRACEABILITY.md"
    t = md_tables(src)[0]
    cols = ["Module", "Design decision", "Source (as logged)", "Intended use", "Full text read by team (as logged)",
            "Read by (name, date): team fills", "What the paper may cite it for: team fills"]
    lines = [f"Source: `{src}` (SHA-256 `{sha(src)}`)", "", "# Traceability for the paper", "",
             "**Instruction for the team:** while reading each paper in full, fill the two right-hand columns: your name and the",
             "date, and one sentence on what the paper actually supports. Leave a row blank until the full text has been read;",
             "an abstract is not enough. Nothing here is marked as read by this script.", "",
             "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in t["rows"]:
        vals = [r.get(t["cols"][0], ""), r.get(t["cols"][1], ""), r.get(t["cols"][2], ""), r.get(t["cols"][3], ""), r.get(t["cols"][4], ""), "", ""]
        lines.append("| " + " | ".join(vals) + " |")
    (ROOT / "docs" / "paper" / "TRACEABILITY_FOR_PAPER.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
