from datetime import datetime
import unittest

from PySide6.QtWidgets import QApplication

from widgets import SystemClockWidget


class SystemClockWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_displays_local_time_with_seconds(self) -> None:
        widget = SystemClockWidget(
            now_provider=lambda: datetime(2026, 6, 14, 21, 7, 5)
        )
        self.addCleanup(widget.close)

        self.assertEqual(widget.time_text, "21:07:05")
        self.assertEqual(widget._timer.interval(), 1_000)

    def test_supports_common_customization(self) -> None:
        widget = SystemClockWidget()
        self.addCleanup(widget.close)
        widget.apply_customization(
            {
                "background_color": "#112233",
                "background_opacity": 45,
                "text_color": "#abcdef",
                "show_border": False,
            }
        )

        self.assertEqual(widget.customization()["background_color"], "#112233")
        self.assertEqual(widget.customization()["background_opacity"], 45)
        self.assertFalse(widget.customization()["show_border"])
