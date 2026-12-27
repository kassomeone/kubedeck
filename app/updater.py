"""Minimal delta code updater for Podline (JSON manifest + changed .py files only).

Designed for environments that block `.exe` downloads while allowing HTTPS reads
from GitHub (`raw.githubusercontent.com`). Only Python files whose SHA-256 hash
differs from the active install are downloaded — typically a few KB per update.
"""

from __future__ import annotations

import hashlib
import importlib.abc
import importlib.util
import json
import os
import shutil
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.version import APP_VERSION, REPO_BRANCH, REPO_NAME, REPO_OWNER

UPDATE_DIR = Path.home() / ".config" / "kubebastion" / "updates"
OVERLAY_META_PATH = UPDATE_DIR / "installed.json"
MANIFEST_URL = (
    f"https://raw.githubusercontent.com/{REPO_OWNER}/{REPO_NAME}/{REPO_BRANCH}/updates/manifest.json"
)
RAW_BASE_URL = f"https://raw.githubusercontent.com/{REPO_OWNER}/{REPO_NAME}/{REPO_BRANCH}"


def parse_version(v: str) -> Tuple[int, ...]:
    """Parse a version like 'v0.2.1' or '0.2.1' into a comparable tuple of ints."""
    s = (v or "").strip().lstrip("vV")
    parts: List[int] = []
    for token in s.split("."):
        digits = "".join(ch for ch in token if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts) or (0,)


def is_newer_version(remote: str, local: str) -> bool:
    return parse_version(remote) > parse_version(local)


def sha256_bytes(data: bytes) -> str:
    # Normalize CRLF -> LF so hashes match GitHub raw downloads across Windows/Linux
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def get_installed_version() -> str:
    """Return the active version (overlay version if newer than built-in, else APP_VERSION)."""
    try:
        if OVERLAY_META_PATH.exists():
            data = json.loads(OVERLAY_META_PATH.read_text(encoding="utf-8"))
            ov = str(data.get("version") or "")
            if ov and is_newer_version(ov, APP_VERSION):
                return ov
    except (OSError, json.JSONDecodeError):
        pass
    return APP_VERSION


def has_active_overlay() -> bool:
    return get_installed_version() != APP_VERSION and (UPDATE_DIR / "app").is_dir()


def clear_overlay() -> None:
    """Remove any downloaded delta overlay to revert cleanly to the built-in version."""
    try:
        app_dir = UPDATE_DIR / "app"
        if app_dir.exists():
            shutil.rmtree(app_dir, ignore_errors=True)
        if OVERLAY_META_PATH.exists():
            OVERLAY_META_PATH.unlink()
    except OSError:
        pass


class _OverlayMetaPathFinder(importlib.abc.MetaPathFinder):
    """Ensure downloaded `.py` files in UPDATE_DIR override PyInstaller frozen modules."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def find_spec(self, fullname: str, path=None, target=None):
        if fullname != "app" and not fullname.startswith("app."):
            return None
        rel = Path(*fullname.split("."))
        pkg_init = self._root / rel / "__init__.py"
        if pkg_init.is_file():
            return importlib.util.spec_from_file_location(
                fullname,
                pkg_init,
                submodule_search_locations=[str(pkg_init.parent)],
            )
        mod_file = self._root / f"{rel}.py"
        if mod_file.is_file():
            return importlib.util.spec_from_file_location(fullname, mod_file)
        return None


def install_overlay_finder() -> bool:
    """Install the overlay MetaPathFinder if a newer downloaded overlay exists.

    Must be called early in `main.py` before importing `app.ui.*`.
    Returns True if an overlay was activated.
    """
    if not has_active_overlay():
        return False
    # Remove any already-installed overlay finder to avoid duplicates
    sys.meta_path[:] = [f for f in sys.meta_path if not isinstance(f, _OverlayMetaPathFinder)]
    sys.meta_path.insert(0, _OverlayMetaPathFinder(UPDATE_DIR))
    return True


@dataclass
class UpdatePlan:
    current_version: str
    remote_version: str
    notes: str
    files_to_download: Dict[str, dict]  # rel_path -> {"sha256": ..., "size": ...}
    total_bytes: int
    incompatible_base: bool = False
    min_base_version: str = ""

    @property
    def has_update(self) -> bool:
        return is_newer_version(self.remote_version, self.current_version)

    @property
    def size_kb(self) -> float:
        return self.total_bytes / 1024.0


def _local_file_hash(rel_path: str, base_dir: Optional[Path] = None) -> Optional[str]:
    """Return SHA-256 of the currently active copy of `rel_path` (overlay first, then base)."""
    overlay_path = UPDATE_DIR / rel_path
    if overlay_path.is_file():
        try:
            return sha256_file(overlay_path)
        except OSError:
            pass
    root = base_dir
    if root is None:
        if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
            root = Path(sys._MEIPASS)  # type: ignore[attr-defined]
        else:
            root = Path(__file__).resolve().parent.parent
    local_path = root / rel_path
    if local_path.is_file():
        try:
            return sha256_file(local_path)
        except OSError:
            pass
    return None


def _http_get_bytes(url: str, timeout: int = 12) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": f"Podline/{APP_VERSION}"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def compute_update_plan(
    manifest: dict,
    current_version: Optional[str] = None,
    base_dir: Optional[Path] = None,
    base_version: Optional[str] = None,
) -> UpdatePlan:
    """Compare remote manifest against local file hashes to build a minimal delta plan."""
    cur_v = current_version or get_installed_version()
    b_v = base_version or APP_VERSION
    remote_v = str(manifest.get("version") or "0.0.0")
    notes = str(manifest.get("notes") or "")
    min_base = str(manifest.get("min_base_version") or "")
    incompatible = bool(min_base and is_newer_version(min_base, b_v))

    files = manifest.get("files") or {}
    to_dl: Dict[str, dict] = {}
    total = 0
    for rel_path, meta in files.items():
        if not isinstance(meta, dict):
            continue
        norm = str(rel_path).replace("\\", "/")
        if not norm.startswith("app/") or not norm.endswith(".py"):
            continue
        remote_hash = str(meta.get("sha256") or "")
        local_hash = _local_file_hash(norm, base_dir=base_dir)
        if remote_hash and local_hash == remote_hash:
            continue
        size = int(meta.get("size") or 0)
        to_dl[norm] = {"sha256": remote_hash, "size": size}
        total += size

    return UpdatePlan(
        current_version=cur_v,
        remote_version=remote_v,
        notes=notes,
        files_to_download=to_dl,
        total_bytes=total,
        incompatible_base=incompatible,
        min_base_version=min_base,
    )


def check_for_updates(manifest_url: str = MANIFEST_URL, timeout: int = 10) -> UpdatePlan:
    """Fetch remote manifest.json and compute the minimal delta update plan."""
    raw = _http_get_bytes(manifest_url, timeout=timeout)
    manifest = json.loads(raw.decode("utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError("Invalid update manifest format.")
    return compute_update_plan(manifest)


def apply_update_plan(
    plan: UpdatePlan,
    raw_base_url: str = RAW_BASE_URL,
    timeout: int = 15,
    on_progress=None,
) -> int:
    """Download only changed `.py` files, verify SHA-256, and write atomically into UPDATE_DIR."""
    if plan.incompatible_base:
        raise RuntimeError(
            f"Update v{plan.remote_version} requires base app v{plan.min_base_version} or newer."
        )
    UPDATE_DIR.mkdir(parents=True, exist_ok=True)
    total_files = len(plan.files_to_download)
    downloaded: List[Tuple[str, bytes]] = []

    # 1. Download and verify EVERY file in memory first (no partial writes on network error)
    for idx, (rel_path, meta) in enumerate(plan.files_to_download.items(), start=1):
        if on_progress:
            on_progress(idx, total_files, rel_path)
        url = f"{raw_base_url.rstrip('/')}/{rel_path.lstrip('/')}"
        data = _http_get_bytes(url, timeout=timeout)
        expected = str(meta.get("sha256") or "").lower()
        actual = sha256_bytes(data).lower()
        if expected and actual != expected:
            raise RuntimeError(f"Checksum mismatch for {rel_path} (expected {expected[:10]}…, got {actual[:10]}…)")
        downloaded.append((rel_path, data))

    # 2. Write verified files atomically
    for rel_path, data in downloaded:
        dest = UPDATE_DIR / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, dest)

    # 3. Record installed version
    OVERLAY_META_PATH.write_text(
        json.dumps(
            {
                "version": plan.remote_version,
                "base_version": APP_VERSION,
                "notes": plan.notes,
                "files_updated": [p for p, _d in downloaded],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return len(downloaded)
