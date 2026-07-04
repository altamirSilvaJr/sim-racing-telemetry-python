from __future__ import annotations

import unittest

from PySide6.QtWidgets import QApplication

from telemetry import TelemetryData
from widgets import FuelWidget


class FuelWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_uses_telemetry_capacity_and_unit(self) -> None:
        widget = FuelWidget()
        self.addCleanup(widget.close)
        widget.update_data(
            TelemetryData(
                timestamp=0.0,
                throttle=0.0,
                brake=0.0,
                fuel_remaining=60.0,
                fuel_remaining_laps=20.0,
                fuel_per_lap=3.0,
                estimated_laps=20.0,
                current_lap_time=0.0,
                best_lap_time=0.0,
                ideal_lap_time=0.0,
                delta_to_ideal=0.0,
                fuel_capacity=120.0,
                fuel_unit="L",
            )
        )

        self.assertEqual(widget.fuel_bar.value(), 500)
        self.assertEqual(widget.remaining_value.text(), "60.0 L")
        self.assertEqual(widget.consumption_value.text(), "3.00 L")
        self.assertEqual(widget.laps_value.text(), "20.0")


if __name__ == "__main__":
    unittest.main()
