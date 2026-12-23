"""Direct-typing interactive terminal widget (no separate input box).

Users click right inside the terminal pane, type directly after the live prompt,
use Up/Down history, Ctrl+L clear, Ctrl+U kill-line, Ctrl+C copy/cancel, and
Home/Backspace protection so scrollback history cannot be corrupted.
"""

from __future__ import annotations

from typing import List

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QPlainTextEdit


class TerminalWidget(QPlainTextEdit):
    command_entered = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._pod_name = ""
        self._cwd = "/"
        self._input_start = 0
        self._history: List[str] = []
        self._hist_idx = 0
        self._busy = False
        self._prompt_active = False

        self.setStyleSheet(
            'background-color: #06080B; color: #D8DEE9; border: none; padding: 10px 12px; '
            'font-family: "Cascadia Code", "JetBrains Mono", "Consolas", monospace; font-size: 12px;'
        )
        self.setCursorWidth(8)
        self.setUndoRedoEnabled(False)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setPlaceholderText(
            "Select a Pod to start typing commands directly in the console..."
        )

    def _prompt_text(self) -> str:
        short = self._cwd if len(self._cwd) <= 28 else "…" + self._cwd[-26:]
        prefix = f"{self._pod_name[:18]}:" if self._pod_name else ""
        return f"{prefix}{short} $ "

    def _append_text(self, text: str, color_hex: str, bold: bool = False) -> None:
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color_hex))
        fmt.setFontWeight(700 if bold else 400)
        cursor.insertText(text, fmt)
        self.setTextCursor(cursor)
        self.ensureCursorVisible()

    def reset_for_pod(self, pod_name: str, cwd: str = "/") -> None:
        self._pod_name = pod_name
        self._cwd = cwd or "/"
        self._busy = False
        self._prompt_active = False
        self.clear()
        if pod_name:
            self._append_text(f"Connected to {pod_name}  (type commands directly; Up/Down history, Ctrl+L clear)\n", "#6E7681")
            self.write_prompt()

    def set_target(self, pod_name: str, cwd: str = "/") -> None:
        if pod_name != self._pod_name:
            self.reset_for_pod(pod_name, cwd)
        else:
            self._cwd = cwd or "/"

    def set_cwd(self, cwd: str) -> None:
        self._cwd = cwd or "/"

    def get_cwd(self) -> str:
        return self._cwd or "/"

    def write_prompt(self) -> None:
        self._busy = False
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if cursor.position() > 0:
            cursor.movePosition(QTextCursor.MoveOperation.PreviousCharacter, QTextCursor.MoveMode.KeepAnchor)
            if cursor.selectedText() != "\n":
                self._append_text("\n", "#D8DEE9")
        self._append_text(self._prompt_text(), "#4ADE80", bold=True)
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self._input_start = cursor.position()
        self._prompt_active = True
        self.setTextCursor(cursor)
        self.ensureCursorVisible()

    def current_command(self) -> str:
        if not self._prompt_active:
            return ""
        cursor = self.textCursor()
        cursor.setPosition(self._input_start)
        cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
        return cursor.selectedText()

    def _replace_current_command(self, text: str) -> None:
        cursor = self.textCursor()
        cursor.setPosition(self._input_start)
        cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
        fmt = QTextCharFormat()
        fmt.setForeground(QColor("#F0F6FC"))
        fmt.setFontWeight(400)
        cursor.insertText(text, fmt)
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.setTextCursor(cursor)

    def _ensure_editable_cursor(self) -> None:
        cursor = self.textCursor()
        if cursor.position() < self._input_start or cursor.anchor() < self._input_start:
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self.setTextCursor(cursor)

    def finish_command(self, output: str, new_cwd: str, exit_code: int = 0) -> None:
        self._cwd = new_cwd or self._cwd
        if output:
            out_color = "#F87171" if exit_code != 0 else "#D8DEE9"
            self._append_text(output.rstrip() + "\n", out_color)
        if exit_code != 0:
            self._append_text(f"[exit {exit_code}]\n", "#FBBF24")
        self.write_prompt()

    def append_notice(self, tag: str, message: str, is_error: bool = False) -> None:
        saved_cmd = self.current_command() if self._prompt_active else ""
        had_prompt = self._prompt_active
        if had_prompt:
            # Erase active prompt line so notice inserts cleanly above it
            cursor = self.textCursor()
            cursor.setPosition(self._input_start - len(self._prompt_text()))
            cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
            cursor.removeSelectedText()
            self._prompt_active = False

        color = "#F87171" if is_error else "#79C0FF"
        self._append_text(f"[{tag}] ", color, bold=True)
        self._append_text(message.rstrip() + "\n", "#FCA5A5" if is_error else "#E6EDF3")

        if had_prompt and not self._busy:
            self.write_prompt()
            if saved_cmd:
                self._replace_current_command(saved_cmd)

    def clear_screen(self) -> None:
        self.clear()
        self._input_start = 0
        self._prompt_active = False
        if self._pod_name and not self._busy:
            self.write_prompt()

    def insertFromMimeData(self, source) -> None:
        if self._busy or not self._prompt_active:
            return
        if source.hasText():
            text = source.text().replace("\r\n", " ").replace("\n", " ")
            self._ensure_editable_cursor()
            fmt = QTextCharFormat()
            fmt.setForeground(QColor("#F0F6FC"))
            cursor = self.textCursor()
            cursor.insertText(text, fmt)
            self.setTextCursor(cursor)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        mods = event.modifiers()
        ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)

        # Ctrl+C: copy if selection exists, otherwise cancel current line
        if ctrl and key == Qt.Key.Key_C:
            if self.textCursor().hasSelection():
                self.copy()
                return
            if self._prompt_active and not self._busy:
                cursor = self.textCursor()
                cursor.movePosition(QTextCursor.MoveOperation.End)
                self.setTextCursor(cursor)
                self._append_text("^C\n", "#6E7681")
                self.write_prompt()
            return

        if ctrl and key == Qt.Key.Key_L:
            self.clear_screen()
            return

        if ctrl and key == Qt.Key.Key_V:
            self.paste()
            return

        if not self._pod_name or self._busy or not self._prompt_active:
            return

        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            cmd = self.current_command().strip()
            cursor = self.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self.setTextCursor(cursor)
            self._append_text("\n", "#D8DEE9")
            self._prompt_active = False
            if not cmd:
                self.write_prompt()
                return
            if not self._history or self._history[-1] != cmd:
                self._history.append(cmd)
            self._hist_idx = len(self._history)
            if cmd in ("clear", "cls"):
                self.clear_screen()
                return
            self._busy = True
            self.command_entered.emit(cmd)
            return

        if key == Qt.Key.Key_Up:
            if self._history and self._hist_idx > 0:
                self._hist_idx -= 1
                self._replace_current_command(self._history[self._hist_idx])
            return

        if key == Qt.Key.Key_Down:
            if self._hist_idx < len(self._history) - 1:
                self._hist_idx += 1
                self._replace_current_command(self._history[self._hist_idx])
            else:
                self._hist_idx = len(self._history)
                self._replace_current_command("")
            return

        if key == Qt.Key.Key_Backspace:
            cursor = self.textCursor()
            if cursor.hasSelection():
                if cursor.selectionStart() >= self._input_start:
                    super().keyPressEvent(event)
                return
            if cursor.position() <= self._input_start:
                return
            super().keyPressEvent(event)
            return

        if key == Qt.Key.Key_Left:
            cursor = self.textCursor()
            if cursor.position() <= self._input_start:
                return
            super().keyPressEvent(event)
            return

        if key == Qt.Key.Key_Home or (ctrl and key == Qt.Key.Key_A):
            cursor = self.textCursor()
            cursor.setPosition(self._input_start)
            self.setTextCursor(cursor)
            return

        if ctrl and key == Qt.Key.Key_U:
            self._replace_current_command("")
            return

        if key == Qt.Key.Key_Delete:
            cursor = self.textCursor()
            if cursor.position() < self._input_start:
                return
            super().keyPressEvent(event)
            return

        # Ignore navigation keys that would jump cursor into scrollback history
        if key in (Qt.Key.Key_PageUp, Qt.Key.Key_PageDown):
            super().keyPressEvent(event)
            return

        # Regular typing: snap back to active input area if needed
        if event.text():
            self._ensure_editable_cursor()
            fmt = QTextCharFormat()
            fmt.setForeground(QColor("#F0F6FC"))
            fmt.setFontWeight(400)
            self.setCurrentCharFormat(fmt)
            super().keyPressEvent(event)
