from __future__ import annotations

import unittest

from PySide6.QtCore import QRectF
from PySide6.QtWidgets import QApplication

from telemetry import TelemetryData
from widgets import GearRpmWidget
from widgets.gear_rpm_widget import (
    ARC_START_ANGLE,
    LED_COUNT,
    SHIFT_WARNING_THRESHOLD,
)


def telemetry(percent: int, suggested_gear: int = 0) -> TelemetryData:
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
        speed_kph=284,
        gear=7,
        suggested_gear=suggested_gear,
        engine_rpm=12_100,
        rpm_warning_percent=percent,
    )


class GearRpmWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_updates_dashboard_values_and_shift_blink(self) -> None:
        widget = GearRpmWidget()
        self.addCleanup(widget.close)

        widget.update_data(telemetry(SHIFT_WARNING_THRESHOLD - 1))
        self.assertEqual(widget.speed_kph, 284)
        self.assertEqual(widget.gear, 7)
        self.assertEqual(widget.engine_rpm, 12_100)
        self.assertFalse(widget._blink_timer.isActive())

        widget.update_data(telemetry(SHIFT_WARNING_THRESHOLD))
        self.assertTrue(widget._blink_timer.isActive())
        widget.update_data(telemetry(40))
        self.assertFalse(widget._blink_timer.isActive())
        self.assertTrue(widget._blink_visible)

    def test_updates_suggested_gear_for_upshift_and_downshift(self) -> None:
        widget = GearRpmWidget()
        self.addCleanup(widget.close)

        widget.update_data(telemetry(80, suggested_gear=8))
        self.assertEqual(widget.suggested_gear, 8)

        widget.update_data(telemetry(40, suggested_gear=5))
        self.assertEqual(widget.suggested_gear, 5)

    def test_led_pairs_activate_simultaneously_from_both_edges(self) -> None:
        widget = GearRpmWidget()
        self.addCleanup(widget.close)

        widget.update_data(telemetry(17))
        self.assertEqual(widget._lit_led_indices(), {0, 11})

        widget.update_data(telemetry(50))
        self.assertEqual(
            widget._lit_led_indices(),
            {0, 1, 2, 9, 10, 11},
        )

        widget.update_data(telemetry(100))
        self.assertEqual(
            widget._lit_led_indices(),
            set(range(LED_COUNT)),
        )

    def test_gear_arc_starts_near_five_oclock(self) -> None:
        self.assertEqual(ARC_START_ANGLE, -60)

    def test_panel_has_rounded_corners(self) -> None:
        widget = GearRpmWidget()
        self.addCleanup(widget.close)

        self.assertIn("border-radius: 16px", widget.styleSheet())

    def test_suggested_gear_is_shifted_twenty_pixels_up(self) -> None:
        widget = GearRpmWidget()
        self.addCleanup(widget.close)
        circle = QRectF(10, 10, 130, 130)

        badge = widget._suggested_gear_badge_rect(circle)

        self.assertEqual(badge.bottom(), circle.bottom() - 20)


if __name__ == "__main__":
    unittest.main()
