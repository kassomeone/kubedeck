"""Unit tests for Podline's minimal delta code updater."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app import updater


class TestUpdater(unittest.TestCase):
    def test_version_comparison(self):
        self.assertTrue(updater.is_newer_version("0.2.2", "0.2.1"))
        self.assertTrue(updater.is_newer_version("v0.2.10", "0.2.2"))
        self.assertFalse(updater.is_newer_version("0.2.1", "0.2.1"))
        self.assertFalse(updater.is_newer_version("0.2.0", "0.2.1"))

    def test_delta_plan_only_selects_changed_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "app").mkdir(parents=True)
            unchanged = b"x = 1\n"
            changed_old = b"y = 1\n"
            changed_new = b"y = 2\n"
            (base / "app" / "same.py").write_bytes(unchanged)
            (base / "app" / "diff.py").write_bytes(changed_old)

            manifest = {
                "version": "0.2.2",
                "min_base_version": "0.2.0",
                "notes": "Tiny bug fix",
                "files": {
                    "app/same.py": {"sha256": updater.sha256_bytes(unchanged), "size": len(unchanged)},
                    "app/diff.py": {"sha256": updater.sha256_bytes(changed_new), "size": len(changed_new)},
                    "README.md": {"sha256": "deadbeef", "size": 10},  # ignored (not app/*.py)
                },
            }

            with mock.patch.object(updater, "UPDATE_DIR", base / "overlay"):
                plan = updater.compute_update_plan(
                    manifest,
                    current_version="0.2.1",
                    base_dir=base,
                    base_version="0.2.1",
                )
            self.assertTrue(plan.has_update)
            self.assertFalse(plan.incompatible_base)
            self.assertEqual(list(plan.files_to_download.keys()), ["app/diff.py"])
            self.assertEqual(plan.total_bytes, len(changed_new))

    def test_incompatible_base_flagged(self):
        manifest = {"version": "1.0.0", "min_base_version": "0.9.0", "files": {}}
        plan = updater.compute_update_plan(manifest, current_version="0.2.1", base_version="0.2.1")
        self.assertTrue(plan.incompatible_base)

    def test_sha256_normalizes_crlf(self):
        self.assertEqual(updater.sha256_bytes(b"a\r\nb\r\n"), updater.sha256_bytes(b"a\nb\n"))

    def test_apply_rejects_checksum_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            upd_dir = Path(tmp) / "updates"
            plan = updater.UpdatePlan(
                current_version="0.2.1",
                remote_version="0.2.2",
                notes="test",
                files_to_download={"app/foo.py": {"sha256": "0" * 64, "size": 5}},
                total_bytes=5,
            )
            with mock.patch.object(updater, "UPDATE_DIR", upd_dir), \
                 mock.patch.object(updater, "OVERLAY_META_PATH", upd_dir / "installed.json"), \
                 mock.patch.object(updater, "_http_get_bytes", return_value=b"bad!\n"):
                with self.assertRaises(RuntimeError):
                    updater.apply_update_plan(plan)
            self.assertFalse((upd_dir / "app" / "foo.py").exists())


if __name__ == "__main__":
    unittest.main()
