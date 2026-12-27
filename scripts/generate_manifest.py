"""Generate updates/manifest.json with SHA-256 hashes for all Python files in app/."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "app"
OUT_PATH = ROOT / "updates" / "manifest.json"


def _read_version() -> str:
    ns: dict = {}
    exec((APP_DIR / "version.py").read_text(encoding="utf-8"), ns)
    return str(ns.get("APP_VERSION") or "0.0.0")


def main() -> int:
    notes = sys.argv[1] if len(sys.argv) > 1 else "Bug fixes and minor improvements."
    min_base = sys.argv[2] if len(sys.argv) > 2 else "0.2.0"

    files = {}
    for p in sorted(APP_DIR.rglob("*.py")):
        rel = p.relative_to(ROOT).as_posix()
        raw = p.read_bytes()
        # Normalize line endings to match GitHub raw LF checkouts
        norm = raw.replace(b"\r\n", b"\n")
        files[rel] = {
            "sha256": hashlib.sha256(norm).hexdigest(),
            "size": len(norm),
        }

    manifest = {
        "version": _read_version(),
        "min_base_version": min_base,
        "notes": notes,
        "files": files,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_PATH} for v{manifest['version']} ({len(files)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
