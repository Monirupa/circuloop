"""Upload storage: save a CSV or XLSX under uploads/<id>/, read it, apply a mapping, write canonical facts and
the quality report. uploads/ is git-ignored."""
import csv
import io
import json
import re
import secrets
from datetime import datetime
from pathlib import Path

import pandas as pd

from .mapping import apply_mapping, check_unit_overrides, suggest_mapping
from .quality import quality_report
from .schema import COLUMNS

ROOT = Path(__file__).resolve().parent.parent.parent
UPLOADS = ROOT / "uploads"
MAX_BYTES = 20 * 1024 * 1024
ALLOWED = {".csv", ".xlsx"}
ID_RE = re.compile(r"^[a-f0-9]{16}$")


class UploadError(ValueError):
    pass


def _dir(upload_id):
    if not ID_RE.match(upload_id or ""):
        raise UploadError("invalid upload id")
    d = UPLOADS / upload_id
    if not d.is_dir():
        raise UploadError("unknown upload id")
    return d


def read_table(path):
    """All cells as text (numbers are parsed later), empty cells as ''."""
    if path.suffix.lower() == ".csv":
        df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    else:
        df = pd.read_excel(path, dtype=str, engine="openpyxl").fillna("")
    df.columns = [str(c).strip() for c in df.columns]
    return df.to_dict(orient="records"), list(df.columns)


def save_upload(filename, data: bytes):
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED:
        raise UploadError(f"only CSV or XLSX files are accepted (got {ext or 'no extension'})")
    if len(data) == 0:
        raise UploadError("empty file")
    if len(data) > MAX_BYTES:
        raise UploadError(f"file larger than {MAX_BYTES // (1024 * 1024)} MB")
    upload_id = secrets.token_hex(8)
    d = UPLOADS / upload_id
    d.mkdir(parents=True)
    path = d / f"original{ext}"
    path.write_bytes(data)
    try:
        rows, columns = read_table(path)
    except Exception as e:
        raise UploadError(f"could not read the file as {ext[1:].upper()}: {e}")
    meta = {"id": upload_id, "filename": Path(filename).name, "saved_as": path.name, "bytes": len(data),
            "rows": len(rows), "columns": columns, "uploaded_at": datetime.now().strftime("%Y-%m-%d %H:%M")}
    suggestion = suggest_mapping(columns)
    (d / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    (d / "suggested_mapping.json").write_text(json.dumps(suggestion, indent=1), encoding="utf-8")
    return {**meta, "preview": rows[:5], "suggested_mapping": suggestion}


def apply_upload_mapping(upload_id, mapping):
    d = _dir(upload_id)
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    rows, _ = read_table(d / meta["saved_as"])
    log = []
    facts, rejected, assumed = apply_mapping(rows, mapping, override_log=log)
    report = quality_report(facts, rejected, assumed, len(rows),
                            unit_overrides=check_unit_overrides(mapping.get("unit_overrides")), override_log=log)
    (d / "mapping.json").write_text(json.dumps(mapping, indent=1), encoding="utf-8")
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS)
    w.writeheader()
    for f in facts:
        w.writerow(f.model_dump())
    (d / "canonical.csv").write_text(buf.getvalue(), encoding="utf-8")
    (d / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return {"id": upload_id, "facts": len(facts), "report": report}
