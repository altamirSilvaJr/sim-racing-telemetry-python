from __future__ import annotations

import unittest

from PySide6.QtWidgets import QApplication

from telemetry import DrsData, TelemetryData
from widgets.drs_widget import DRS_STATE_COLORS, DrsWidget


def telemetry_with_drs(state: str) -> TelemetryData:
    return TelemetryData(
        timestamp=0.0,
        throttle=0.0,
        brake=0.0,
        fuel_remaining=0.0,
        fuel_remaining_laps=0.0,
        fuel_per_lap=0.0,
        estimated_laps=0.0,
        current_lap_time=0.0,
        best_lap_time=0.0,
        ideal_lap_time=0.0,
        delta_to_ideal=0.0,
        drs=DrsData(state),
    )


class DrsWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_widget_tracks_drs_state(self) -> None:
        widget = DrsWidget()
        self.addCleanup(widget.close)

        widget.update_data(telemetry_with_drs("available"))
        self.assertEqual(widget.state, "available")
        self.assertEqual(DRS_STATE_COLORS[widget.state].name(), "#20d98b")

        widget.update_data(telemetry_with_drs("active"))
        self.assertEqual(widget.state, "active")
        self.assertEqual(DRS_STATE_COLORS[widget.state].name(), "#f2c94c")

        widget.update_data(telemetry_with_drs("unknown"))
        self.assertEqual(widget.state, "unavailable")

    def test_widget_applies_common_customization(self) -> None:
        widget = DrsWidget()
        self.addCleanup(widget.close)

        widget.apply_customization(
            {
                "background_color": "#102030",
                "background_opacity": 50,
                "text_color": "#eeeeee",
                "show_border": False,
            }
        )

        self.assertIn("background: transparent", widget.styleSheet())
        self.assertIn("border: none", widget.styleSheet())


if __name__ == "__main__":
    unittest.main()
