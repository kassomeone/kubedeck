"""Modern resource table with rounded status pill badges and context actions."""

from __future__ import annotations

from typing import List, Optional, Tuple

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QAction, QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QMenu,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
)

# (bg_hex, border_hex, text_hex, dot_hex)
STATUS_STYLES = {
    "running": ("#0D281E", "#1B5E3F", "#4ADE80", "#22C55E"),
    "ready": ("#0D281E", "#1B5E3F", "#4ADE80", "#22C55E"),
    "active": ("#0D281E", "#1B5E3F", "#4ADE80", "#22C55E"),
    "succeeded": ("#0F2038", "#1E40AF", "#60A5FA", "#3B82F6"),
    "completed": ("#0F2038", "#1E40AF", "#60A5FA", "#3B82F6"),
    "normal": ("#0F2038", "#1E40AF", "#79C0FF", "#3B82F6"),
    "pending": ("#2B210B", "#714D0D", "#FBBF24", "#F59E0B"),
    "containercreating": ("#2B210B", "#714D0D", "#FBBF24", "#F59E0B"),
    "terminating": ("#2B190C", "#7C2D12", "#FB923C", "#F97316"),
    "warning": ("#2B210B", "#714D0D", "#FBBF24", "#F59E0B"),
    "failed": ("#2D1418", "#7F1D1D", "#F87171", "#EF4444"),
    "error": ("#2D1418", "#7F1D1D", "#F87171", "#EF4444"),
    "crashloopbackoff": ("#2D1418", "#7F1D1D", "#F87171", "#EF4444"),
    "imagepullbackoff": ("#2D1418", "#7F1D1D", "#F87171", "#EF4444"),
    "errimagepull": ("#2D1418", "#7F1D1D", "#F87171", "#EF4444"),
    "oomkilled": ("#2D1418", "#7F1D1D", "#F87171", "#EF4444"),
    "notready": ("#2D1418", "#7F1D1D", "#F87171", "#EF4444"),
    "unknown": ("#1B2028", "#30363D", "#9AA5B1", "#6E7681"),
}


class StatusPillDelegate(QStyledItemDelegate):
    """Paints a crisp rounded pill with a colored indicator dot inside status cells."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.theme: str = "dark"

    def paint(self, painter: QPainter, option, index) -> None:
        text = str(index.data() or "").strip()
        if not text:
            super().paint(painter, option, index)
            return

        key = text.split(",")[0].strip().lower()
        style = STATUS_STYLES.get(key)
        if not style:
            super().paint(painter, option, index)
            return

        bg_hex, border_hex, text_hex, dot_hex = style
        is_light = self.theme == "light"
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Draw row background (theme-aware hover / selection)
        self.initStyleOption(option, index)
        if option.state & option.state.State_Selected:
            painter.fillRect(option.rect, QColor("#FFF1F2" if is_light else "#2B1417"))
        elif option.state & option.state.State_MouseOver:
            painter.fillRect(option.rect, QColor("#F3F4F6" if is_light else "#141A24"))
        elif index.row() % 2 == 1:
            painter.fillRect(option.rect, QColor("#F9FAFB" if is_light else "#12161E"))
        else:
            painter.fillRect(option.rect, QColor("#FFFFFF" if is_light else "#10141A"))

        # Subtle bottom hairline divider
        painter.setPen(QColor("#F3F4F6" if is_light else "#191E26"))
        painter.drawLine(option.rect.bottomLeft(), option.rect.bottomRight())

        if is_light:
            light_map = {
                "running": ("#ECFDF5", "#A7F3D0", "#047857", "#10B981"),
                "ready": ("#ECFDF5", "#A7F3D0", "#047857", "#10B981"),
                "active": ("#ECFDF5", "#A7F3D0", "#047857", "#10B981"),
                "succeeded": ("#EFF6FF", "#BFDBFE", "#1D4ED8", "#3B82F6"),
                "completed": ("#EFF6FF", "#BFDBFE", "#1D4ED8", "#3B82F6"),
                "normal": ("#EFF6FF", "#BFDBFE", "#1D4ED8", "#3B82F6"),
                "pending": ("#FFFBEB", "#FDE68A", "#B45309", "#F59E0B"),
                "containercreating": ("#FFFBEB", "#FDE68A", "#B45309", "#F59E0B"),
                "terminating": ("#FFF7ED", "#FED7AA", "#C2410C", "#F97316"),
                "warning": ("#FFFBEB", "#FDE68A", "#B45309", "#F59E0B"),
                "failed": ("#FEF2F2", "#FECACA", "#B91C1C", "#EF4444"),
                "error": ("#FEF2F2", "#FECACA", "#B91C1C", "#EF4444"),
                "crashloopbackoff": ("#FEF2F2", "#FECACA", "#B91C1C", "#EF4444"),
                "imagepullbackoff": ("#FEF2F2", "#FECACA", "#B91C1C", "#EF4444"),
                "errimagepull": ("#FEF2F2", "#FECACA", "#B91C1C", "#EF4444"),
                "oomkilled": ("#FEF2F2", "#FECACA", "#B91C1C", "#EF4444"),
                "notready": ("#FEF2F2", "#FECACA", "#B91C1C", "#EF4444"),
            }
            bg_hex, border_hex, text_hex, dot_hex = light_map.get(
                key, ("#F3F4F6", "#D1D5DB", "#4B5563", "#6B7280")
            )

        # Compute pill dimensions
        font = QFont(option.font)
        font.setPointSizeF(9.0)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        fm = QFontMetrics(font)
        text_w = fm.horizontalAdvance(text)
        pill_h = 22.0
        pill_w = min(float(option.rect.width()) - 14.0, text_w + 26.0)
        x = float(option.rect.x()) + 10.0
        y = float(option.rect.y()) + (float(option.rect.height()) - pill_h) / 2.0
        pill_rect = QRectF(x, y, pill_w, pill_h)

        painter.setBrush(QColor(bg_hex))
        painter.setPen(QColor(border_hex))
        painter.drawRoundedRect(pill_rect, pill_h / 2.0, pill_h / 2.0)

        # Indicator dot
        dot_d = 6.0
        dot_rect = QRectF(x + 9.0, y + (pill_h - dot_d) / 2.0, dot_d, dot_d)
        painter.setBrush(QColor(dot_hex))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(dot_rect)

        # Label text
        text_rect = QRectF(x + 19.0, y, pill_w - 24.0, pill_h)
        painter.setPen(QColor(text_hex))
        painter.drawText(
            text_rect,
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            fm.elidedText(text, Qt.TextElideMode.ElideRight, int(text_rect.width())),
        )
        painter.restore()


class ResourceTable(QTableWidget):
    row_selected = Signal(str, str)  # name, namespace (left-click)
    action_requested = Signal(str, str, str)  # action_key, name, namespace

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._spec_key: str = "pods"
        self._show_namespace_col: bool = False
        self._all_rows: List[Tuple[str, str, List[str]]] = []
        self._headers: List[str] = []
        self._pill_delegate = StatusPillDelegate(self)
        self._status_col_idx: int = -1
        self._theme: str = "dark"

        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setMouseTracking(True)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(38)
        self.horizontalHeader().setStretchLastSection(True)
        self.horizontalHeader().setHighlightSections(False)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.setSortingEnabled(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._open_context_menu)

    def set_theme(self, theme: str) -> None:
        self._theme = theme
        self._pill_delegate.theme = theme
        is_light = theme == "light"
        name_color = QColor("#111827" if is_light else "#F0F6FC")
        body_color = QColor("#4B5563" if is_light else "#9AA5B1")
        for r in range(self.rowCount()):
            for c in range(self.columnCount()):
                item = self.item(r, c)
                if item and c != self._status_col_idx:
                    item.setForeground(name_color if c == 0 else body_color)
        self.viewport().update()

    def set_data(
        self,
        spec_key: str,
        headers: List[str],
        rows: List[Tuple[str, str, List[str]]],
        show_namespace_col: bool = False,
        filter_text: str = "",
    ) -> None:
        self._spec_key = spec_key
        self._headers = list(headers)
        self._all_rows = list(rows)
        self._show_namespace_col = show_namespace_col
        self.apply_filter(filter_text)

    def apply_filter(self, filter_text: str) -> None:
        needle = filter_text.strip().lower()
        display_headers = list(self._headers)
        if self._show_namespace_col and "Namespace" not in display_headers:
            display_headers.insert(1, "Namespace")

        filtered = []
        for name, ns, cols in self._all_rows:
            if not needle:
                filtered.append((name, ns, cols))
            else:
                hay = f"{name} {ns} " + " ".join(cols)
                if needle in hay.lower():
                    filtered.append((name, ns, cols))

        prev_selected = self.selected_resource()

        # Reset previous delegate column
        if self._status_col_idx >= 0:
            self.setItemDelegateForColumn(self._status_col_idx, None)
            self._status_col_idx = -1

        self.setSortingEnabled(False)
        self.setColumnCount(len(display_headers))
        self.setHorizontalHeaderLabels(display_headers)
        self.setRowCount(len(filtered))

        for i, h in enumerate(display_headers):
            if h.lower() in ("status", "type"):
                self._status_col_idx = i
                self.setItemDelegateForColumn(i, self._pill_delegate)
                break

        bold_font = QFont()
        bold_font.setWeight(QFont.Weight.DemiBold)
        mono_font = QFont("Cascadia Code")
        mono_font.setStyleHint(QFont.StyleHint.Monospace)
        mono_font.setPointSizeF(9.2)

        mono_cols = {
            i for i, h in enumerate(display_headers)
            if h.lower() in ("ready", "restarts", "ip", "cluster ip", "external ip", "internal ip", "ports", "age", "version", "up-to-date", "available", "desired", "current", "count")
        }
        restarts_col = next((i for i, h in enumerate(display_headers) if h.lower() == "restarts"), -1)

        restore_row = -1
        for r_idx, (name, ns, cols) in enumerate(filtered):
            values = list(cols)
            if self._show_namespace_col and "Namespace" not in self._headers:
                values.insert(1, ns)
            for c_idx, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setData(Qt.ItemDataRole.UserRole, (name, ns))
                if c_idx == 0:
                    item.setFont(bold_font)
                    item.setForeground(QColor("#111827" if self._theme == "light" else "#F0F6FC"))
                    item.setToolTip(val)
                elif c_idx == restarts_col:
                    item.setFont(mono_font)
                    try:
                        cnt = int(val)
                    except ValueError:
                        cnt = 0
                    if cnt >= 5:
                        item.setForeground(QColor("#DC2626" if self._theme == "light" else "#F87171"))
                    elif cnt > 0:
                        item.setForeground(QColor("#B45309" if self._theme == "light" else "#FBBF24"))
                    else:
                        item.setForeground(QColor("#6B7280" if self._theme == "light" else "#6E7681"))
                elif c_idx in mono_cols:
                    item.setFont(mono_font)
                    item.setForeground(QColor("#4B5563" if self._theme == "light" else "#9AA5B1"))
                else:
                    item.setForeground(QColor("#4B5563" if self._theme == "light" else "#9AA5B1"))
                self.setItem(r_idx, c_idx, item)
            if prev_selected and prev_selected == (name, ns):
                restore_row = r_idx

        self.setSortingEnabled(True)
        self.resizeColumnsToContents()
        if self.columnCount() > 0:
            self.setColumnWidth(0, max(220, min(300, self.columnWidth(0) + 12)))
        if self._status_col_idx >= 0:
            self.setColumnWidth(
                self._status_col_idx,
                max(125, self.columnWidth(self._status_col_idx) + 20),
            )
        for col in range(self.columnCount()):
            if col != 0 and col != self._status_col_idx:
                self.setColumnWidth(col, min(260, max(72, self.columnWidth(col) + 10)))

        if restore_row >= 0:
            self.selectRow(restore_row)

    def selected_resource(self) -> Optional[Tuple[str, str]]:
        row = self.currentRow()
        if row < 0:
            return None
        item = self.item(row, 0)
        if not item:
            return None
        data = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(data, tuple) and len(data) == 2:
            return data[0], data[1]
        return None

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        if event.button() != Qt.MouseButton.LeftButton:
            return
        idx = self.indexAt(event.position().toPoint())
        if not idx.isValid():
            return
        item = self.item(idx.row(), 0)
        if not item:
            return
        data = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(data, tuple) and len(data) == 2:
            self.row_selected.emit(data[0], data[1])

    def _select_by_resource(self, name: str, ns: str) -> None:
        for r in range(self.rowCount()):
            item = self.item(r, 0)
            if item and item.data(Qt.ItemDataRole.UserRole) == (name, ns):
                self.selectRow(r)
                return

    def _open_context_menu(self, pos) -> None:
        sel = self.selected_resource()
        if not sel:
            return
        name, ns = sel
        menu = QMenu(self)

        act_describe = QAction("Describe", self)
        act_describe.triggered.connect(lambda: self.action_requested.emit("describe", name, ns))
        menu.addAction(act_describe)

        act_yaml = QAction("View / Edit YAML", self)
        act_yaml.triggered.connect(lambda: self.action_requested.emit("yaml", name, ns))
        menu.addAction(act_yaml)

        if self._spec_key == "pods":
            act_logs = QAction("View Logs", self)
            act_logs.triggered.connect(lambda: self.action_requested.emit("logs", name, ns))
            menu.addAction(act_logs)

            act_exec = QAction("Open Exec Shell", self)
            act_exec.triggered.connect(lambda: self.action_requested.emit("exec", name, ns))
            menu.addAction(act_exec)

        if self._spec_key == "deployments":
            menu.addSeparator()
            act_scale = QAction("Scale Replicas...", self)
            act_scale.triggered.connect(lambda: self.action_requested.emit("scale", name, ns))
            menu.addAction(act_scale)

        if self._spec_key in ("deployments", "statefulsets", "daemonsets"):
            act_restart = QAction("Rollout Restart", self)
            act_restart.triggered.connect(lambda: self.action_requested.emit("restart", name, ns))
            menu.addAction(act_restart)

        if self._spec_key != "events":
            menu.addSeparator()
            act_delete = QAction("Delete Resource...", self)
            act_delete.triggered.connect(lambda: self.action_requested.emit("delete", name, ns))
            menu.addAction(act_delete)

        menu.exec(self.viewport().mapToGlobal(pos))
