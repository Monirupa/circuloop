"""Run the simulation validation report on any CSV of slag figures (for example real plant records).

CSV columns (see validation/README.md):
    period   year label, e.g. 2022-23 (calibration and validation periods are chosen on the command line)
    stream   "<stream>:<measure>", measure one of generated, recycled, sold, e.g. BF:generated, LD:sold
    tonnes   number, tonnes
    source   optional, where the figure comes from (copied into the report)

Usage (from the project folder):
    .\\venv\\Scripts\\python.exe -I validation\\loader.py FILE.csv --label "what this data is" --out OUTDIR
        [--calibration 2019-20,2020-21,2021-22] [--validation 2022-23,2023-24,2024-25,2025-26]

Writes OUTDIR/simulation_validation.md and OUTDIR/simulation_validation.csv with the same model, seed and
report as scripts/simulation_validation.py. The --label text is printed at the top of the report.
"""
import argparse
import csv
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import simulation as SIM  # noqa: E402

MEASURE_NAMES = ("generated", "recycled", "sold")


def read(path):
    """Read and check the CSV. Returns {(stream, period): {measure: tonnes, 'source': ...}}."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        missing = {"period", "stream", "tonnes"} - set(r.fieldnames or [])
        if missing:
            raise SystemExit(f"{path}: missing column(s) {sorted(missing)}; see validation/README.md")
        data, errors = defaultdict(dict), []
        for i, row in enumerate(r, start=2):
            st = (row["stream"] or "").strip()
            if ":" not in st or st.split(":", 1)[1] not in MEASURE_NAMES:
                errors.append(f"line {i}: stream {st!r} must be '<stream>:<generated|recycled|sold>'")
                continue
            s, m = st.split(":", 1)
            try:
                t = float(row["tonnes"])
            except ValueError:
                errors.append(f"line {i}: tonnes {row['tonnes']!r} is not a number")
                continue
            if t < 0:
                errors.append(f"line {i}: tonnes is negative")
            key = (s, row["period"].strip())
            if m in data[key]:
                errors.append(f"line {i}: duplicate {st} for {key[1]}")
            data[key][m] = t
            if row.get("source"):
                data[key].setdefault("source", set()).add(row["source"].strip())
        if errors:
            raise SystemExit("input errors:\n  " + "\n  ".join(errors))
    return data


def rows_for(data, periods):
    out, gaps = [], []
    for (s, p), v in sorted(data.items()):
        if p not in periods:
            continue
        miss = [m for m in MEASURE_NAMES if m not in v]
        if miss:
            gaps.append(f"{s} {p}: missing {miss}")
            continue
        if v["generated"] == 0:
            gaps.append(f"{s} {p}: generated is 0")
            continue
        out.append(dict(stream=s, period=p, generated_t=v["generated"], recycled_t=v["recycled"], sold_t=v["sold"],
                        version="", source="; ".join(sorted(v.get("source", [])))))
    return out, gaps


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--label", required=True, help="what this data is; printed at the top of the report")
    ap.add_argument("--out", required=True, help="output folder")
    ap.add_argument("--calibration", default="2019-20,2020-21,2021-22")
    ap.add_argument("--validation", default="2022-23,2023-24,2024-25,2025-26")
    a = ap.parse_args(argv)
    cal_p = [x.strip() for x in a.calibration.split(",") if x.strip()]
    val_p = [x.strip() for x in a.validation.split(",") if x.strip()]
    if set(cal_p) & set(val_p):
        raise SystemExit("calibration and validation periods overlap")
    data = read(a.csv)
    cal, g1 = rows_for(data, set(cal_p))
    val, g2 = rows_for(data, set(val_p))
    if not cal or not val:
        raise SystemExit(f"need complete rows in both sets; calibration {len(cal)}, validation {len(val)}; gaps: {g1 + g2}")
    per_stream = defaultdict(int)
    for r in cal:
        per_stream[r["stream"]] += 1
    few = {s: n for s, n in per_stream.items() if n < 2}
    if few:
        raise SystemExit(f"each stream needs at least 2 complete calibration periods to estimate a spread; too few: {few}")
    result = SIM.validate(cal, val)
    summ = SIM.summary(result, {"all validation periods": lambda r: True})
    ctx = [f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} by `validation/loader.py` from `{Path(a.csv).name}`.", "",
           f"- **Calibration periods:** {', '.join(cal_p)}. **Validation periods:** {', '.join(val_p)}.",
           "- **Model:** simulation-based digital model prototype (no live plant link), as in scripts/simulation_validation.py: "
           f"routing shares fitted on the calibration periods; {SIM.N_DRAWS:,} draws, seed {SIM.SEED}.",
           f"- **Rows skipped (incomplete):** {'; '.join(g1 + g2) if g1 + g2 else 'none'}."]
    md = SIM.render_markdown(result, summ, "Simulation validation", a.label, ctx)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "simulation_validation.md").write_text(md, encoding="utf-8")
    SIM.write_csv(result, out / "simulation_validation.csv")
    print(f"wrote {out / 'simulation_validation.md'} and {out / 'simulation_validation.csv'}")
    return summ


if __name__ == "__main__":
    main()
