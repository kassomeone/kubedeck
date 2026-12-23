"""Multi-tab closable inspector drawer.

Tabs are opened only when the user right-clicks a resource and picks an action
(Describe, YAML, Logs, or Console). Each (kind, name, namespace) gets its own
independent tab, and closing the last tab emits `all_tabs_closed`.
"""

from __future__ import annotations

import fnmatch
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Tuple

from PySide6.QtCore import QDate, QDateTime, QSize, Qt, QTime, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QTabWidget,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from app.ui import icons
from app.ui.highlighter import DescribeHighlighter, LogHighlighter, YamlHighlighter
from app.ui.terminal_widget import TerminalWidget

TabKey = Tuple[str, str, str]  # (kind, name, namespace)
LOG_PREFS_PATH = Path.home() / ".config" / "kubebastion" / "logs_prefs.json"


def _load_log_prefs() -> dict:
    defaults = {
        "range_mode": "",
        "from_time": "12:00",
        "to_time": "14:00",
        "tail": 300,
        "timestamps": False,
        "previous": False,
        "wrap": False,
    }
    if not LOG_PREFS_PATH.exists():
        return defaults
    try:
        saved = json.loads(LOG_PREFS_PATH.read_text(encoding="utf-8"))
        if isinstance(saved, dict):
            defaults.update(saved)
    except (OSError, json.JSONDecodeError):
        pass
    return defaults


def _save_log_prefs(prefs: dict) -> None:
    try:
        LOG_PREFS_PATH.parent.mkdir(parents=True, exist_ok=True)
        LOG_PREFS_PATH.write_text(json.dumps(prefs, indent=2), encoding="utf-8")
    except OSError:
        pass


class _DescribeTab(QWidget):
    def __init__(self, target_label: str, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        bar = QFrame()
        bar.setObjectName("DrawerSubBar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 6, 12, 6)
        bl.setSpacing(8)
        lbl = QLabel(target_label)
        lbl.setObjectName("Muted")
        bl.addWidget(lbl)
        bl.addStretch()
        copy_btn = QPushButton(" Copy")
        copy_btn.setObjectName("GhostButton")
        copy_btn.setIcon(icons.icon("copy", "#9AA5B1", 12))
        copy_btn.setIconSize(QSize(12, 12))
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(self.view.toPlainText()))
        bl.addWidget(copy_btn)
        layout.addWidget(bar)

        self.view = QPlainTextEdit()
        self.view.setObjectName("CodeView")
        self.view.setReadOnly(True)
        self.view.setPlaceholderText("Loading describe output...")
        self._hl = DescribeHighlighter(self.view.document())
        layout.addWidget(self.view, 1)

    def set_text(self, text: str) -> None:
        self.view.setPlaceholderText("No describe output." if not text.strip() else "")
        self.view.setPlainText(text)


class _YamlTab(QWidget):
    apply_requested = Signal(str)

    def __init__(self, target_label: str, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        bar = QFrame()
        bar.setObjectName("DrawerSubBar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 6, 12, 6)
        bl.setSpacing(8)
        lbl = QLabel(target_label)
        lbl.setObjectName("Muted")
        bl.addWidget(lbl)
        bl.addStretch()

        copy_btn = QPushButton(" Copy")
        copy_btn.setObjectName("GhostButton")
        copy_btn.setIcon(icons.icon("copy", "#9AA5B1", 12))
        copy_btn.setIconSize(QSize(12, 12))
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(self.view.toPlainText()))
        bl.addWidget(copy_btn)

        apply_btn = QPushButton("Apply Changes")
        apply_btn.setObjectName("PrimaryButton")
        apply_btn.clicked.connect(lambda: self.apply_requested.emit(self.view.toPlainText()))
        bl.addWidget(apply_btn)
        layout.addWidget(bar)

        self.view = QPlainTextEdit()
        self.view.setObjectName("CodeView")
        self.view.setPlaceholderText("Loading YAML manifest...")
        self._hl = YamlHighlighter(self.view.document())
        layout.addWidget(self.view, 1)

    def set_text(self, text: str) -> None:
        self.view.setPlaceholderText("No YAML content returned." if not text.strip() else "")
        self.view.setPlainText(text)


class _LogsTab(QWidget):
    # tail, previous, since, since_time_iso, until_time_iso, timestamps
    refresh_requested = Signal(int, bool, str, str, str, bool)

    def __init__(self, target_label: str, parent=None) -> None:
        super().__init__(parent)
        self._raw_logs = ""
        self._until_dt: datetime | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        bar = QFrame()
        bar.setObjectName("DrawerSubBar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(10, 6, 10, 6)
        bl.setSpacing(7)

        # Time-range selector (including Custom HH:mm - HH:mm window)
        self.since_combo = QComboBox()
        self.since_combo.setFixedWidth(108)
        self.since_combo.setFixedHeight(26)
        self.since_combo.setToolTip("Log time range")
        for label, val in (
            ("All", ""),
            ("15m", "15m"),
            ("1h", "1h"),
            ("6h", "6h"),
            ("24h", "24h"),
            ("Custom…", "__custom__"),
        ):
            self.since_combo.addItem(label, val)
        self.since_combo.currentIndexChanged.connect(self._on_range_mode_changed)
        bl.addWidget(self.since_combo)

        # Inline From–To time window (shown only when "Custom…" is selected)
        from PySide6.QtWidgets import QAbstractSpinBox

        self.from_time = QTimeEdit(QTime(12, 0))
        self.from_time.setDisplayFormat("HH:mm")
        self.from_time.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.from_time.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.from_time.setFixedWidth(58)
        self.from_time.setFixedHeight(26)
        self.from_time.setToolTip("Start time (today, local)")
        self.from_time.setVisible(False)
        bl.addWidget(self.from_time)

        self.dash_lbl = QLabel("–")
        self.dash_lbl.setObjectName("Muted")
        self.dash_lbl.setVisible(False)
        bl.addWidget(self.dash_lbl)

        self.to_time = QTimeEdit(QTime(14, 0))
        self.to_time.setDisplayFormat("HH:mm")
        self.to_time.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.to_time.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.to_time.setFixedWidth(58)
        self.to_time.setFixedHeight(26)
        self.to_time.setToolTip("End time (today, local)")
        self.to_time.setVisible(False)
        bl.addWidget(self.to_time)

        self.apply_range_btn = QPushButton("Apply")
        self.apply_range_btn.setStyleSheet("padding: 2px 10px;")
        self.apply_range_btn.setFixedHeight(26)
        self.apply_range_btn.setVisible(False)
        self.apply_range_btn.clicked.connect(self._emit_refresh)
        bl.addWidget(self.apply_range_btn)

        # Tail-line slider (hidden in Custom time-window mode)
        self.tail_slider = QSlider(Qt.Orientation.Horizontal)
        self.tail_slider.setRange(50, 2000)
        self.tail_slider.setSingleStep(50)
        self.tail_slider.setPageStep(200)
        self.tail_slider.setValue(300)
        self.tail_slider.setFixedWidth(100)
        self.tail_slider.setToolTip("Trailing log lines")
        self.tail_value_lbl = QLabel("300L")
        self.tail_value_lbl.setStyleSheet(
            'color: #8B949E; font-family: "Cascadia Code", "Consolas", monospace; '
            'font-size: 11px; min-width: 38px;'
        )
        self.tail_slider.valueChanged.connect(lambda v: self.tail_value_lbl.setText(f"{v}L"))
        self.tail_slider.sliderReleased.connect(self._emit_refresh)
        bl.addWidget(self.tail_slider)
        bl.addWidget(self.tail_value_lbl)

        self.ts_check = QCheckBox("Time")
        self.ts_check.setChecked(True)
        self.ts_check.setToolTip("Show timestamps")
        self.ts_check.toggled.connect(self._emit_refresh)
        bl.addWidget(self.ts_check)

        self.prev_check = QCheckBox("Prev")
        self.prev_check.setToolTip("Previous terminated container")
        self.prev_check.toggled.connect(self._emit_refresh)
        bl.addWidget(self.prev_check)

        self.wrap_check = QCheckBox("Wrap")
        self.wrap_check.setToolTip("Toggle soft line wrapping")
        self.wrap_check.toggled.connect(self._on_wrap_toggled)
        bl.addWidget(self.wrap_check)

        self.follow_check = QCheckBox("Follow")
        self.follow_check.setToolTip("Live-tail new logs every 2 seconds")
        self.follow_check.toggled.connect(self._on_follow_toggled)
        bl.addWidget(self.follow_check)

        self._follow_timer = QTimer(self)
        self._follow_timer.setInterval(2000)
        self._follow_timer.timeout.connect(self._emit_refresh)

        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Filter (e.g. *err*, timeout)...")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.setMinimumWidth(160)
        self.filter_edit.setMaximumWidth(260)
        self.filter_edit.setFixedHeight(26)
        self.filter_edit.setStyleSheet("padding: 1px 8px; font-size: 12px;")
        self.filter_edit.textChanged.connect(self._apply_filter)
        bl.addWidget(self.filter_edit, 1)

        bl.addStretch()

        copy_btn = QPushButton()
        copy_btn.setObjectName("GhostButton")
        copy_btn.setIcon(icons.icon("copy", "#9AA5B1", 12))
        copy_btn.setIconSize(QSize(12, 12))
        copy_btn.setFixedSize(22, 22)
        copy_btn.setToolTip("Copy visible logs")
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(self.view.toPlainText()))
        bl.addWidget(copy_btn)

        refresh_btn = QPushButton()
        refresh_btn.setObjectName("GhostButton")
        refresh_btn.setIcon(icons.icon("refresh", "#C9D1D9", 12))
        refresh_btn.setIconSize(QSize(12, 12))
        refresh_btn.setFixedSize(22, 22)
        refresh_btn.setToolTip("Refresh logs")
        refresh_btn.clicked.connect(self._emit_refresh)
        bl.addWidget(refresh_btn)
        layout.addWidget(bar)

        self.view = QPlainTextEdit()
        self.view.setObjectName("CodeView")
        self.view.setReadOnly(True)
        self.view.setPlaceholderText("No logs loaded yet.")
        self._hl = LogHighlighter(self.view.document())
        layout.addWidget(self.view, 1)

        # Restore remembered log presets (timestamps OFF by default)
        prefs = _load_log_prefs()
        self.since_combo.blockSignals(True)
        self.tail_slider.blockSignals(True)
        self.ts_check.blockSignals(True)
        self.prev_check.blockSignals(True)
        r_idx = self.since_combo.findData(prefs.get("range_mode", ""))
        self.since_combo.setCurrentIndex(max(0, r_idx))
        ft = QTime.fromString(str(prefs.get("from_time", "12:00")), "HH:mm")
        tt = QTime.fromString(str(prefs.get("to_time", "14:00")), "HH:mm")
        if ft.isValid():
            self.from_time.setTime(ft)
        if tt.isValid():
            self.to_time.setTime(tt)
        tail_val = int(prefs.get("tail", 300))
        self.tail_slider.setValue(max(50, min(2000, tail_val)))
        self.tail_value_lbl.setText(f"{self.tail_slider.value()}L")
        self.ts_check.setChecked(bool(prefs.get("timestamps", False)))
        self.prev_check.setChecked(bool(prefs.get("previous", False)))
        self.wrap_check.blockSignals(True)
        self.wrap_check.setChecked(bool(prefs.get("wrap", False)))
        self.wrap_check.blockSignals(False)
        self._apply_wrap_mode()
        self.since_combo.blockSignals(False)
        self.tail_slider.blockSignals(False)
        self.ts_check.blockSignals(False)
        self.prev_check.blockSignals(False)
        self._sync_range_visibility()

    def _sync_range_visibility(self) -> None:
        is_custom = self.since_combo.currentData() == "__custom__"
        self.from_time.setVisible(is_custom)
        self.dash_lbl.setVisible(is_custom)
        self.to_time.setVisible(is_custom)
        self.apply_range_btn.setVisible(is_custom)
        self.tail_slider.setVisible(not is_custom)
        self.tail_value_lbl.setVisible(not is_custom)
        self.follow_check.setEnabled(not is_custom)
        if is_custom and self.follow_check.isChecked():
            self.follow_check.setChecked(False)

    def _on_follow_toggled(self, checked: bool) -> None:
        if checked and self.since_combo.currentData() != "__custom__":
            self._follow_timer.start()
            self._emit_refresh()
        else:
            self._follow_timer.stop()

    def stop_follow(self) -> None:
        self._follow_timer.stop()

    def _apply_wrap_mode(self) -> None:
        mode = (
            QPlainTextEdit.LineWrapMode.WidgetWidth
            if self.wrap_check.isChecked()
            else QPlainTextEdit.LineWrapMode.NoWrap
        )
        self.view.setLineWrapMode(mode)

    def _on_wrap_toggled(self, _checked: bool) -> None:
        self._apply_wrap_mode()
        self._persist_prefs()

    def _persist_prefs(self) -> None:
        _save_log_prefs({
            "range_mode": str(self.since_combo.currentData() or ""),
            "from_time": self.from_time.time().toString("HH:mm"),
            "to_time": self.to_time.time().toString("HH:mm"),
            "tail": self.tail_slider.value(),
            "timestamps": self.ts_check.isChecked(),
            "previous": self.prev_check.isChecked(),
            "wrap": self.wrap_check.isChecked(),
        })

    def _on_range_mode_changed(self, _idx: int) -> None:
        self._sync_range_visibility()
        self._persist_prefs()
        if self.since_combo.currentData() != "__custom__":
            self._until_dt = None
            self._emit_refresh()

    def current_params(self) -> Tuple[int, bool, str, str, str, bool]:
        mode = str(self.since_combo.currentData() or "")
        since = ""
        since_time = ""
        until_time = ""
        if mode == "__custom__":
            today = QDate.currentDate()
            start_qdt = QDateTime(today, self.from_time.time()).toUTC()
            end_qdt = QDateTime(today, self.to_time.time()).toUTC()
            if end_qdt <= start_qdt:
                end_qdt = end_qdt.addDays(1)
            since_time = start_qdt.toString(Qt.DateFormat.ISODate)
            until_time = end_qdt.toString(Qt.DateFormat.ISODate)
            self._until_dt = datetime.fromisoformat(until_time.replace("Z", "+00:00"))
        else:
            since = mode
            self._until_dt = None
        return (
            self.tail_slider.value(),
            self.prev_check.isChecked(),
            since,
            since_time,
            until_time,
            self.ts_check.isChecked(),
        )

    def _emit_refresh(self, *_args) -> None:
        self._persist_prefs()
        self.refresh_requested.emit(*self.current_params())

    def set_loading(self) -> None:
        if not self.view.toPlainText():
            self.view.setPlaceholderText("Loading logs...")

    def set_logs(self, text: str) -> None:
        self._raw_logs = text
        self._apply_filter(self.filter_edit.text())

    def set_error(self, message: str) -> None:
        self.view.setPlaceholderText(f"Could not load logs: {message}")

    def _apply_filter(self, needle: str) -> None:
        sb = self.view.verticalScrollBar()
        was_at_bottom = (sb.maximum() - sb.value()) <= 40
        prev_val = sb.value()

        pattern = needle.strip().lower()
        use_wildcard = ("*" in pattern) or ("?" in pattern)
        lines = self._raw_logs.splitlines()
        out = []
        for line in lines:
            if self._until_dt is not None:
                # Kubernetes timestamp prefix: YYYY-MM-DDTHH:MM:SS(.nnn)Z
                head = line.split(" ", 1)[0]
                if head.endswith("Z") and "T" in head:
                    try:
                        dt = datetime.fromisoformat(head.replace("Z", "+00:00"))
                        if dt > self._until_dt:
                            continue
                    except ValueError:
                        pass
            if not pattern:
                out.append(line)
            else:
                low = line.lower()
                if use_wildcard:
                    if fnmatch.fnmatchcase(low, pattern) or fnmatch.fnmatchcase(low, f"*{pattern}*"):
                        out.append(line)
                elif pattern in low:
                    out.append(line)
        joined = "\n".join(out)
        if not joined:
            if pattern:
                self.view.setPlaceholderText(f"No logs match '{needle.strip()}'.")
            elif self._until_dt is not None:
                self.view.setPlaceholderText("No logs found in the selected time window.")
            else:
                self.view.setPlaceholderText("No logs returned for this container.")
        else:
            self.view.setPlaceholderText("")
        self.view.setPlainText(joined)
        if was_at_bottom or self.follow_check.isChecked():
            sb.setValue(sb.maximum())
        else:
            sb.setValue(min(prev_val, sb.maximum()))


class _ConsoleTab(QWidget):
    command_requested = Signal(str, str)  # cmd, container
    upload_requested = Signal(str)  # container
    download_requested = Signal(str)  # container

    def __init__(self, pod_name: str, namespace: str, parent=None) -> None:
        super().__init__(parent)
        self.pod_name = pod_name
        self.namespace = namespace
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        bar = QFrame()
        bar.setObjectName("DrawerSubBar")
        tl = QHBoxLayout(bar)
        tl.setContentsMargins(12, 6, 12, 6)
        tl.setSpacing(8)

        label = f"{pod_name} ({namespace})" if namespace else pod_name
        lbl = QLabel(label)
        lbl.setObjectName("Muted")
        tl.addWidget(lbl)

        tl.addSpacing(8)
        c_lbl = QLabel("Container:")
        c_lbl.setObjectName("Muted")
        tl.addWidget(c_lbl)
        self.container_edit = QLineEdit()
        self.container_edit.setPlaceholderText("default")
        self.container_edit.setFixedWidth(120)
        tl.addWidget(self.container_edit)

        tl.addStretch()

        upload_btn = QPushButton(" Upload")
        upload_btn.setIcon(icons.icon("upload", "#79C0FF", 12))
        upload_btn.setIconSize(QSize(12, 12))
        upload_btn.setToolTip("Upload a local file into the Pod at the current directory")
        upload_btn.clicked.connect(
            lambda: self.upload_requested.emit(self.container_edit.text().strip())
        )
        tl.addWidget(upload_btn)

        download_btn = QPushButton(" Download")
        download_btn.setIcon(icons.icon("download", "#4ADE80", 12))
        download_btn.setIconSize(QSize(12, 12))
        download_btn.setToolTip("Download a file from the Pod to your computer")
        download_btn.clicked.connect(
            lambda: self.download_requested.emit(self.container_edit.text().strip())
        )
        tl.addWidget(download_btn)

        copy_btn = QPushButton(" Copy")
        copy_btn.setObjectName("GhostButton")
        copy_btn.setIcon(icons.icon("copy", "#9AA5B1", 12))
        copy_btn.setIconSize(QSize(12, 12))
        copy_btn.clicked.connect(
            lambda: QApplication.clipboard().setText(self.terminal.toPlainText())
        )
        tl.addWidget(copy_btn)

        clear_btn = QPushButton("Clear")
        clear_btn.setObjectName("GhostButton")
        clear_btn.clicked.connect(lambda: self.terminal.clear_screen())
        tl.addWidget(clear_btn)
        layout.addWidget(bar)

        self.terminal = TerminalWidget()
        self.terminal.reset_for_pod(pod_name, "/")
        self.terminal.command_entered.connect(
            lambda cmd: self.command_requested.emit(cmd, self.container_edit.text().strip())
        )
        layout.addWidget(self.terminal, 1)


class DetailDrawer(QFrame):
    """Dynamic multi-tab inspector drawer."""

    apply_yaml_requested = Signal(str)
    logs_refresh_requested = Signal(str, str, int, bool, str, str, str, bool)
    console_command_requested = Signal(str, str, str, str)  # name, ns, cmd, container
    console_upload_requested = Signal(str, str, str)  # name, ns, container
    console_download_requested = Signal(str, str, str)  # name, ns, container
    all_tabs_closed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("DrawerFrame")
        self._tabs_by_key: Dict[TabKey, QWidget] = {}
        self._keys_by_widget: Dict[QWidget, TabKey] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self._close_tab_at)
        root.addWidget(self.tabs)

    def tab_count(self) -> int:
        return self.tabs.count()

    def has_tabs(self) -> bool:
        return self.tabs.count() > 0

    def close_all_tabs(self) -> None:
        for w in self._keys_by_widget:
            if isinstance(w, _LogsTab):
                w.stop_follow()
        self.tabs.clear()
        self._tabs_by_key.clear()
        self._keys_by_widget.clear()

    def _short_name(self, name: str) -> str:
        return name if len(name) <= 22 else name[:20] + "…"

    def _open_or_focus(self, key: TabKey, title: str, factory) -> QWidget:
        existing = self._tabs_by_key.get(key)
        if existing is not None:
            idx = self.tabs.indexOf(existing)
            if idx >= 0:
                self.tabs.setCurrentIndex(idx)
                return existing
        widget = factory()
        self._tabs_by_key[key] = widget
        self._keys_by_widget[widget] = key
        idx = self.tabs.addTab(widget, title)
        self.tabs.setCurrentIndex(idx)
        return widget

    def _close_tab_at(self, idx: int) -> None:
        widget = self.tabs.widget(idx)
        self.tabs.removeTab(idx)
        if widget is not None:
            if isinstance(widget, _LogsTab):
                widget.stop_follow()
            key = self._keys_by_widget.pop(widget, None)
            if key is not None:
                self._tabs_by_key.pop(key, None)
            widget.deleteLater()
        if self.tabs.count() == 0:
            self.all_tabs_closed.emit()

    def open_describe_tab(self, spec_key: str, name: str, namespace: str) -> _DescribeTab:
        key: TabKey = ("describe", f"{spec_key}/{name}", namespace)
        target = f"{spec_key}/{name}" + (f" ({namespace})" if namespace else "")
        tab = self._open_or_focus(
            key,
            f"Describe: {self._short_name(name)}",
            lambda: _DescribeTab(target),
        )
        return tab  # type: ignore[return-value]

    def open_yaml_tab(self, spec_key: str, name: str, namespace: str) -> _YamlTab:
        key: TabKey = ("yaml", f"{spec_key}/{name}", namespace)
        target = f"{spec_key}/{name}" + (f" ({namespace})" if namespace else "")

        def _make():
            w = _YamlTab(target)
            w.apply_requested.connect(self.apply_yaml_requested.emit)
            return w

        tab = self._open_or_focus(key, f"YAML: {self._short_name(name)}", _make)
        return tab  # type: ignore[return-value]

    def open_logs_tab(self, name: str, namespace: str) -> _LogsTab:
        key: TabKey = ("logs", name, namespace)
        target = f"pod/{name}" + (f" ({namespace})" if namespace else "")

        def _make():
            w = _LogsTab(target)
            w.refresh_requested.connect(
                lambda tail, prev, since, since_time, until_time, ts: self.logs_refresh_requested.emit(
                    name, namespace, tail, prev, since, since_time, until_time, ts
                )
            )
            return w

        tab = self._open_or_focus(key, f"Logs: {self._short_name(name)}", _make)
        return tab  # type: ignore[return-value]

    def open_console_tab(self, name: str, namespace: str) -> _ConsoleTab:
        key: TabKey = ("console", name, namespace)

        def _make():
            w = _ConsoleTab(name, namespace)
            w.command_requested.connect(
                lambda cmd, container: self.console_command_requested.emit(name, namespace, cmd, container)
            )
            w.upload_requested.connect(
                lambda container: self.console_upload_requested.emit(name, namespace, container)
            )
            w.download_requested.connect(
                lambda container: self.console_download_requested.emit(name, namespace, container)
            )
            return w

        tab = self._open_or_focus(key, f"Console: {self._short_name(name)}", _make)
        tab.terminal.setFocus()
        return tab  # type: ignore[return-value]

    def get_console_tab(self, name: str, namespace: str) -> _ConsoleTab | None:
        w = self._tabs_by_key.get(("console", name, namespace))
        return w if isinstance(w, _ConsoleTab) else None
