"""Hosted-deployment safety (Phase 8E). Local behaviour is unchanged.

Hosted = the RENDER environment variable is present, or CIRCULOOP_HOSTED=1. When hosted:
  - uploads (POST /api/upload, POST /api/upload/{id}/mapping) are refused (403) unless CIRCULOOP_ALLOW_UPLOAD=1;
  - when uploads are allowed: at most 5 MB per request, only .csv / .xlsx (checked again by app/ingest/store.py),
    at most UPLOADS_PER_HOUR uploads per client address per hour (429), and uploads older than 24 hours are deleted;
  - the committed samples can always be loaded (POST /api/platform/samples/{name}); they are public filings or SYNTHETIC;
  - the assistant stays offline unless both ANTHROPIC_API_KEY and CIRCULOOP_CHAT_ACCESS_CODE are set (enforced by
    app/assistant/routes.py: without an access code, non-local requests get offline answers only).
GET /api/platform/health reports status, version and mode, and reveals no secret and no path.
"""
import os
import shutil
import subprocess
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi.responses import JSONResponse

ROOT = Path(__file__).resolve().parent.parent
UPLOADS = ROOT / "uploads"
MAX_HOSTED_BYTES = 5 * 1024 * 1024
UPLOADS_PER_HOUR = 10
MAX_AGE_S = 24 * 3600
_hits = defaultdict(deque)


def hosted():
    return bool(os.environ.get("RENDER")) or os.environ.get("CIRCULOOP_HOSTED") == "1"


def uploads_allowed():
    return (not hosted()) or os.environ.get("CIRCULOOP_ALLOW_UPLOAD") == "1"


def version():
    v = os.environ.get("RENDER_GIT_COMMIT", "")[:7]
    if not v:
        try:
            v = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            v = ""
    return v or "unknown"


def cleanup(now=None):
    """Delete upload folders older than 24 hours (hosted mode only). Returns the number deleted."""
    now = now or time.time()
    n = 0
    if UPLOADS.exists():
        for d in UPLOADS.iterdir():
            if d.is_dir() and not d.name.startswith("_") and now - d.stat().st_mtime > MAX_AGE_S:
                shutil.rmtree(d, ignore_errors=True)
                n += 1
    return n


def _is_upload(request):
    p = request.url.path
    return request.method == "POST" and (p == "/api/upload" or (p.startswith("/api/upload/") and p.endswith("/mapping")))


async def guard(request, call_next):
    if hosted() and (_is_upload(request) or (request.method == "POST" and request.url.path.startswith("/api/platform/samples/"))):
        cleanup()
    if hosted() and _is_upload(request):
        if not uploads_allowed():
            return JSONResponse({"detail": "uploads are disabled on this hosted deployment; load a committed sample instead"}, 403)
        if request.url.path == "/api/upload":
            try:
                size = int(request.headers.get("content-length", "0"))
            except ValueError:
                size = 0
            if size > MAX_HOSTED_BYTES:
                return JSONResponse({"detail": "file too large for the hosted deployment (5 MB limit)"}, 413)
            who = request.client.host if request.client else "unknown"
            q, now = _hits[who], time.time()
            while q and now - q[0] > 3600:
                q.popleft()
            if len(q) >= UPLOADS_PER_HOUR:
                return JSONResponse({"detail": f"too many uploads from this address (limit {UPLOADS_PER_HOUR} per hour)"}, 429)
            q.append(now)
    return await call_next(request)


def health_info():
    key, code = bool(os.environ.get("ANTHROPIC_API_KEY")), bool(os.environ.get("CIRCULOOP_CHAT_ACCESS_CODE"))
    return {"status": "ok", "version": version(), "mode": "hosted" if hosted() else "local",
            "uploads": "enabled" if uploads_allowed() else "disabled (committed samples only)",
            "assistant": "live possible (access code required)" if key and code else
                         ("offline for remote users (no access code)" if key else "offline (no API key)")}
