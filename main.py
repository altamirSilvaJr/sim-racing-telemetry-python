"""Application entry point for Racing Game Telemetry HUB."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from config.logging_config import configure_logging
from ui.main_window import MainWindow


def main() -> int:
    configure_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("Racing Game Telemetry HUB")

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
