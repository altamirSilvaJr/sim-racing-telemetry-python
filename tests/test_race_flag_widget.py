from pathlib import Path
import unittest

from PySide6.QtWidgets import QApplication

from telemetry import RaceFlagData, TelemetryData
from widgets import RaceFlagWidget
from widgets.race_flag_widget import FLAG_STYLES


def telemetry(kind: str) -> TelemetryData:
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
        race_flag=RaceFlagData(kind),
    )


class RaceFlagWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_maps_supported_flags_to_existing_assets(self) -> None:
        asset_root = Path(__file__).resolve().parent.parent / "images" / "flags"

        self.assertEqual(
            set(FLAG_STYLES),
            {
                "green",
                "blue",
                "yellow",
                "red",
                "chequered",
                "safety_car",
                "virtual_safety_car",
            },
        )
        for filename, _, _ in FLAG_STYLES.values():
            self.assertTrue((asset_root / filename).is_file())

    def test_updates_current_flag(self) -> None:
        widget = RaceFlagWidget()
        self.addCleanup(widget.close)

        widget.update_data(telemetry("red"))

        self.assertTrue(widget.flag.active)
        self.assertEqual(widget.flag.kind, "red")
