"""Import returned verification files into data/team_confirmations.csv (Phase 8B).

Usage: venv\\Scripts\\python.exe -I scripts\\import_confirmations.py docs\\verification\\returned\\checker_*.csv
Rows with an empty result are skipped; any result other than match / mismatch / unreadable stops the import.
Existing confirmations are kept; identical rows are not duplicated. Prints the status counts (rule in app/verification.py)
and the agreement on the overlap sample (items checked by two people).
"""
import csv
import glob
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from verification import CONFIRMATIONS, PACK, RESULTS, aggregate  # noqa: E402

COLS = ["item_id", "checker", "date", "result", "comment"]


def read(p):
    with open(p, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def main(paths):
    files = [f for p in paths for f in sorted(glob.glob(p))]
    if not files:
        print("no returned files given"); return 2
    known = {r["item_id"] for r in read(PACK)}
    new, errors, overlap = [], [], {}
    for f in files:
        for i, r in enumerate(read(f), start=2):
            res = (r.get("result") or "").strip().lower()
            if not res:
                continue
            if res not in RESULTS:
                errors.append(f"{f} line {i}: result {res!r} is not one of {RESULTS}")
                continue
            if r["item_id"] not in known:
                errors.append(f"{f} line {i}: unknown item {r['item_id']!r}")
                continue
            if not (r.get("checker") or "").strip():
                errors.append(f"{f} line {i}: checker name missing")
                continue
            row = {"item_id": r["item_id"], "checker": r["checker"].strip(), "date": (r.get("date") or "").strip(),
                   "result": res, "comment": (r.get("comment") or "").strip()}
            new.append(row)
            if (r.get("overlap") or "").strip():
                overlap.setdefault(r["item_id"], []).append(res)
    if errors:
        print("\n".join(errors)); print("nothing imported"); return 1
    old = read(CONFIRMATIONS) if CONFIRMATIONS.exists() else []
    seen, merged = set(), []
    for r in old + new:
        k = tuple(r[c] for c in COLS)
        if k not in seen:
            seen.add(k); merged.append({c: r[c] for c in COLS})
    with open(CONFIRMATIONS, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader(); w.writerows(merged)
    st = aggregate(merged)
    counts = {}
    for v in st.values():
        counts[v["status"]] = counts.get(v["status"], 0) + 1
    pairs = [v for v in overlap.values() if len(v) >= 2]
    agree = sum(1 for v in pairs if len(set(v)) == 1)
    print(f"imported {len(new)} rows from {len(files)} file(s); {len(merged)} rows in {CONFIRMATIONS}")
    print(f"items by status: {counts}; items in the pack: {len(known)} (the rest stay unconfirmed)")
    print(f"agreement on the overlap sample: {agree} of {len(pairs)} items with two results"
          + (f" ({100 * agree / len(pairs):.1f} %)" if pairs else " (no pairs yet)"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
