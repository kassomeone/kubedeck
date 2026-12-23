"""Entry point for KubeDeck PySide6 desktop Kubernetes client."""

from __future__ import annotations

import ctypes
import sys

from PySide6.QtWidgets import QApplication

from app.ui import icons
from app.ui.main_window import MainWindow, _apply_theme_qss, load_ui_theme


def _set_windows_app_id() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "kubedeck.desktop.client"
            )
        except Exception:
            pass


def main() -> int:
    _set_windows_app_id()
    app = QApplication(sys.argv)
    app.setApplicationName("KubeDeck")

    app_icon = icons.build_app_icon()
    app.setWindowIcon(app_icon)

    _apply_theme_qss(app, load_ui_theme())

    window = MainWindow()
    window.setWindowIcon(app_icon)
    window.showMaximized()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
