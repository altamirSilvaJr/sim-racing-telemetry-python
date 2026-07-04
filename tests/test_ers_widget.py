from __future__ import annotations

import unittest

from PySide6.QtWidgets import QApplication

from telemetry import TelemetryData
from widgets import ErsWidget


def telemetry(charge: float, mode: str = "OFF") -> TelemetryData:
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
        ers_charge_percent=charge,
        ers_mode=mode,
    )


class ErsWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_maps_charge_to_three_colored_levels(self) -> None:
        widget = ErsWidget()
        self.addCleanup(widget.close)

        widget.update_data(telemetry(20.0))
        self.assertEqual(widget._active_bar_count(), 1)
        self.assertEqual(widget._charge_color(1).name(), "#ff4d57")

        widget.update_data(telemetry(50.0))
        self.assertEqual(widget._active_bar_count(), 2)
        self.assertEqual(widget._charge_color(2).name(), "#f2c94c")

        widget.update_data(telemetry(90.0))
        self.assertEqual(widget._active_bar_count(), 3)
        self.assertEqual(widget._charge_color(3).name(), "#20d98b")

    def test_battery_outline_uses_the_same_charge_state_color(self) -> None:
        widget = ErsWidget()
        self.addCleanup(widget.close)

        for charge, expected in (
            (15.0, "#ff4d57"),
            (50.0, "#f2c94c"),
            (90.0, "#20d98b"),
        ):
            with self.subTest(charge=charge):
                widget.update_data(telemetry(charge))
                color = widget._charge_color(widget._active_bar_count())
                self.assertEqual(color.name(), expected)

    def test_zero_charge_blinks_until_energy_returns(self) -> None:
        widget = ErsWidget()
        self.addCleanup(widget.close)

        widget.update_data(telemetry(0.0))
        self.assertTrue(widget._blink_timer.isActive())

        widget.update_data(telemetry(1.0, "RECOVERING"))
        self.assertFalse(widget._blink_timer.isActive())
        self.assertTrue(widget._blink_visible)
        self.assertEqual(widget.mode, "RECOVERING")
