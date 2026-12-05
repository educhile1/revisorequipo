"""Punto de entrada de la aplicacion Revisor de Equipo."""

from __future__ import annotations

import os
import sys


def _ensure_src_on_path() -> None:
    if not getattr(sys, "frozen", False):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        src_dir = os.path.join(base_dir, "src")
        if src_dir not in sys.path:
            sys.path.insert(0, src_dir)


def main() -> int:
    _ensure_src_on_path()

    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from revisorequipo.ui.main_window import MainWindow

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
