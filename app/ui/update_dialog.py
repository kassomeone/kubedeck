"""Minimal delta update dialog showing changed file count, KB size, and release notes."""

from __future__ import annotations

import os
import sys

from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

from app.updater import (
    UpdatePlan,
    apply_update_plan,
    clear_overlay,
    get_installed_version,
    has_active_overlay,
)
from app.workers import FunctionWorker


class UpdateDialog(QDialog):
    def __init__(self, plan: UpdatePlan, parent=None) -> None:
        super().__init__(parent)
        self._plan = plan
        self._workers = set()
        self.setWindowTitle("Podline Update")
        self.setMinimumWidth(440)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(10)

        title = QLabel(f"Update available: v{plan.remote_version}")
        title.setObjectName("DialogTitle")
        layout.addWidget(title)

        file_count = len(plan.files_to_download)
        summary = QLabel(
            f"Current version: v{plan.current_version}  →  New: v{plan.remote_version}\n"
            f"Delta download: {file_count} Python file{'s' if file_count != 1 else ''} "
            f"({plan.size_kb:.1f} KB total) — no .exe download required."
        )
        summary.setObjectName("Muted")
        summary.setWordWrap(True)
        layout.addWidget(summary)

        if plan.incompatible_base:
            warn = QLabel(
                f"⚠ This update requires base Podline v{plan.min_base_version} or newer."
            )
            warn.setStyleSheet("color: #B45309; font-weight: 600; font-size: 12px;")
            warn.setWordWrap(True)
            layout.addWidget(warn)

        notes_lbl = QLabel("What's new")
        notes_lbl.setObjectName("FieldLabel")
        layout.addWidget(notes_lbl)

        self.notes_box = QPlainTextEdit()
        self.notes_box.setReadOnly(True)
        self.notes_box.setFixedHeight(100)
        self.notes_box.setPlainText(plan.notes or "Bug fixes and minor improvements.")
        layout.addWidget(self.notes_box)

        if plan.files_to_download:
            files_lbl = QLabel("Changed files")
            files_lbl.setObjectName("FieldLabel")
            layout.addWidget(files_lbl)
            files_box = QPlainTextEdit()
            files_box.setReadOnly(True)
            files_box.setFixedHeight(90)
            lines = [
                f"{p}  ({m.get('size', 0) / 1024:.1f} KB)"
                for p, m in sorted(plan.files_to_download.items())
            ]
            files_box.setPlainText("\n".join(lines))
            layout.addWidget(files_box)

        self.progress = QProgressBar()
        self.progress.setObjectName("ThinLoader")
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(4)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.status_lbl = QLabel("")
        self.status_lbl.setObjectName("Muted")
        self.status_lbl.setStyleSheet("font-size: 11px;")
        layout.addWidget(self.status_lbl)

        btn_row = QHBoxLayout()
        if has_active_overlay():
            self.revert_btn = QPushButton("Revert to Built-in")
            self.revert_btn.setObjectName("GhostButton")
            self.revert_btn.clicked.connect(self._on_revert)
            btn_row.addWidget(self.revert_btn)
        btn_row.addStretch()

        self.later_btn = QPushButton("Later")
        self.later_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.later_btn)

        self.update_btn = QPushButton("Update Now")
        self.update_btn.setObjectName("PrimaryButton")
        self.update_btn.setEnabled(not plan.incompatible_base and plan.has_update)
        self.update_btn.clicked.connect(self._start_update)
        btn_row.addWidget(self.update_btn)
        layout.addLayout(btn_row)

    def _start_update(self) -> None:
        self.update_btn.setEnabled(False)
        self.later_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.status_lbl.setText("Downloading verified Python patch files…")

        worker = FunctionWorker(lambda: apply_update_plan(self._plan))
        self._workers.add(worker)

        def _done(count: int) -> None:
            self._workers.discard(worker)
            self.progress.setVisible(False)
            self.status_lbl.setText(f"Updated {count} file(s) to v{self._plan.remote_version}.")
            ans = QMessageBox.question(
                self,
                "Update Ready",
                f"Podline v{self._plan.remote_version} ({count} file{'s' if count != 1 else ''}, "
                f"{self._plan.size_kb:.1f} KB) has been installed.\n\nRestart Podline now to apply it?",
            )
            if ans == QMessageBox.StandardButton.Yes:
                self._restart_app()
            self.accept()

        def _err(msg: str) -> None:
            self._workers.discard(worker)
            self.progress.setVisible(False)
            self.update_btn.setEnabled(True)
            self.later_btn.setEnabled(True)
            self.status_lbl.setText(f"Update failed: {msg}")
            QMessageBox.warning(self, "Update Failed", str(msg))

        worker.signals.finished.connect(_done)
        worker.signals.error.connect(_err)
        QThreadPool.globalInstance().start(worker)

    def _on_revert(self) -> None:
        ans = QMessageBox.question(
            self,
            "Revert Update",
            f"Remove downloaded patch v{get_installed_version()} and revert to the built-in version?",
        )
        if ans == QMessageBox.StandardButton.Yes:
            clear_overlay()
            QMessageBox.information(self, "Reverted", "Restart Podline to run the built-in version.")
            self.accept()

    @staticmethod
    def _restart_app() -> None:
        try:
            os.execv(sys.executable, [sys.executable] + sys.argv)
        except OSError:
            pass
