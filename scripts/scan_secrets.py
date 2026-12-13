"""Scan the git history of the current branch (every added line of every commit) and the working tree for key-like
strings. Known test canaries (strings containing "CANARY") are listed separately and do not fail the scan.

Run: venv\\Scripts\\python.exe -I scripts\\scan_secrets.py      exit 1 if anything key-like (other than a canary) is found
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = {
    "anthropic key": r"sk-ant-[A-Za-z0-9_\-]{8,}",
    "openai-style key": r"\bsk-[A-Za-z0-9]{32,}\b",
    "aws access key": r"\bAKIA[0-9A-Z]{16}\b",
    "github token": r"\bgh[pousr]_[A-Za-z0-9]{30,}\b",
    "google api key": r"\bAIza[0-9A-Za-z_\-]{35}\b",
    "slack token": r"\bxox[baprs]-[A-Za-z0-9\-]{10,}",
    "private key block": r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    "assigned secret": r"(?i)\b(?:api[_-]?key|secret|token|password)\s*[:=]\s*['\"][A-Za-z0-9_\-/+]{20,}['\"]",
}
RX = {k: re.compile(v) for k, v in PATTERNS.items()}


def scan_text(text):
    """[(kind, match)] for every key-like string; canaries are returned with kind 'canary (test fixture)'."""
    out = []
    for kind, rx in RX.items():
        for m in rx.finditer(text):
            s = m.group(0)
            out.append(("canary (test fixture)" if "CANARY" in s else kind, s))
    return out


def history_text():
    r = subprocess.run(["git", "log", "-p", "--no-color", "--unified=0", "HEAD"], cwd=ROOT, capture_output=True, timeout=600)
    lines = r.stdout.decode("utf-8", "replace").splitlines()
    return "\n".join(l[1:] for l in lines if l.startswith("+") and not l.startswith("+++"))


def tracked_text():
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    parts = []
    for f in files:
        p = ROOT / f
        if p.suffix.lower() in (".jpg", ".png", ".pdf", ".joblib", ".glb", ".xlsx") or not p.exists():
            continue
        try:
            parts.append(p.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, OSError):
            continue
    return "\n".join(parts)


def main():
    commits = subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    found = scan_text(history_text()) + scan_text(tracked_text())
    real = sorted({(k, s) for k, s in found if not k.startswith("canary")})
    canaries = sorted({s for k, s in found if k.startswith("canary")})
    print(f"scanned {commits} commits (added lines) and the tracked files")
    print(f"test canaries (allowed): {canaries}")
    for k, s in real:
        print(f"FOUND {k}: {s[:12]}... (masked)")
    print("no key-like strings found" if not real else f"{len(real)} key-like string(s) found")
    return 1 if real else 0


if __name__ == "__main__":
    sys.exit(main())
