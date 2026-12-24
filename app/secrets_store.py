"""Opt-in Windows DPAPI encrypted secret storage (zero external dependencies).

Uses `crypt32.CryptProtectData` / `CryptUnprotectData` so saved SSH passwords
can only be decrypted by the same Windows user account on the same machine.
Plaintext secrets are never written to disk.
"""

from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes as wintypes
import json
import sys
from pathlib import Path
from typing import Dict, Optional

DEFAULT_SECRETS_PATH = Path.home() / ".config" / "kubebastion" / "secrets.json"
_CRYPTPROTECT_UI_FORBIDDEN = 0x01


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def is_supported() -> bool:
    return sys.platform == "win32"


def _make_blob(data: bytes) -> _DATA_BLOB:
    buf = ctypes.create_string_buffer(data, len(data))
    return _DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))


def protect_text(plaintext: str) -> str:
    """Encrypt a UTF-8 string using Windows DPAPI and return base64 ciphertext."""
    if not is_supported():
        raise RuntimeError("DPAPI encrypted password storage is only supported on Windows.")
    raw = plaintext.encode("utf-8")
    in_blob = _make_blob(raw)
    out_blob = _DATA_BLOB()
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    ok = crypt32.CryptProtectData(
        ctypes.byref(in_blob),
        "KubeDeck",
        None,
        None,
        None,
        _CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise ctypes.WinError()
    try:
        encrypted = ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)
    return base64.b64encode(encrypted).decode("ascii")


def unprotect_text(b64_cipher: str) -> str:
    """Decrypt a base64 DPAPI ciphertext blob into a UTF-8 string."""
    if not is_supported():
        raise RuntimeError("DPAPI encrypted password storage is only supported on Windows.")
    raw = base64.b64decode(b64_cipher.encode("ascii"))
    in_blob = _make_blob(raw)
    out_blob = _DATA_BLOB()
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    ok = crypt32.CryptUnprotectData(
        ctypes.byref(in_blob),
        None,
        None,
        None,
        None,
        _CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise ctypes.WinError()
    try:
        decrypted = ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)
    return decrypted.decode("utf-8")


class SecretsStore:
    """Stores DPAPI-encrypted per-profile secrets in `~/.config/kubebastion/secrets.json`."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else DEFAULT_SECRETS_PATH

    def _read_all(self) -> Dict[str, str]:
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _write_all(self, data: Dict[str, str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _key(self, profile_id: str, kind: str) -> str:
        return f"{profile_id}:{kind}"

    def has_any(self, profile_id: str) -> bool:
        data = self._read_all()
        prefix = f"{profile_id}:"
        return any(k.startswith(prefix) for k in data)

    def get(self, profile_id: str, kind: str) -> Optional[str]:
        if not is_supported():
            return None
        enc = self._read_all().get(self._key(profile_id, kind))
        if not enc:
            return None
        try:
            return unprotect_text(enc)
        except Exception:
            return None

    def set_profile_secrets(
        self,
        profile_id: str,
        password: Optional[str] = None,
        jump_password: Optional[str] = None,
        passphrase: Optional[str] = None,
    ) -> None:
        if not is_supported():
            return
        data = self._read_all()
        mapping = {
            "server": password,
            "jump": jump_password,
            "passphrase": passphrase,
        }
        for kind, val in mapping.items():
            k = self._key(profile_id, kind)
            if val:
                data[k] = protect_text(val)
            else:
                data.pop(k, None)
        self._write_all(data)

    def delete_profile(self, profile_id: str) -> None:
        data = self._read_all()
        prefix = f"{profile_id}:"
        filtered = {k: v for k, v in data.items() if not k.startswith(prefix)}
        if len(filtered) != len(data):
            self._write_all(filtered)
