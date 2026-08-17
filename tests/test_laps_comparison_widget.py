from __future__ import annotations

import unittest

from PySide6.QtWidgets import QApplication

from telemetry import StandingsData, TelemetryData, TrackMapData
from widgets.laps_comparison_widget import LapsComparisonWidget


def telemetry_lap(
    *,
    current_lap: int,
    previous_lap: float,
    sectors: tuple[float, float, float],
    session_id: int = 1,
    previous_lap_number: int = 0,
) -> TelemetryData:
    return TelemetryData(
        timestamp=0.0,
        throttle=0.0,
        brake=0.0,
        fuel_remaining=0.0,
        fuel_remaining_laps=0.0,
        fuel_per_lap=0.0,
        estimated_laps=0.0,
        current_lap_time=0.0,
        best_lap_time=previous_lap,
        ideal_lap_time=previous_lap,
        delta_to_ideal=0.0,
        previous_lap_time=previous_lap,
        previous_lap_number=previous_lap_number,
        current_sector_times=sectors,
        completed_sectors=(True, True, True),
        standings=StandingsData(
            session_name="RACE",
            current_lap=current_lap,
        ),
        track_map=TrackMapData(
            game="iracing",
            track_name="Oulton Park",
            session_id=session_id,
            lap_number=current_lap,
        ),
    )


class LapsComparisonWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_records_completed_laps_and_ideal_lap(self) -> None:
        widget = LapsComparisonWidget()
        self.addCleanup(widget.close)

        widget.update_data(
            telemetry_lap(
                current_lap=2,
                previous_lap=90.0,
                sectors=(30.0, 31.0, 29.0),
            )
        )
        widget.update_data(
            telemetry_lap(
                current_lap=3,
                previous_lap=89.5,
                sectors=(29.7, 31.2, 28.6),
            )
        )

        self.assertEqual([entry.lap for entry in widget._entries], [1, 2])
        self.assertEqual(widget._best_sectors(), (29.7, 31.0, 28.6))
        self.assertEqual(widget._best_lap_time(), 89.5)

    def test_does_not_duplicate_held_completed_lap(self) -> None:
        widget = LapsComparisonWidget()
        self.addCleanup(widget.close)
        snapshot = telemetry_lap(
            current_lap=2,
            previous_lap=90.0,
            sectors=(30.0, 31.0, 29.0),
        )

        widget.update_data(snapshot)
        widget.update_data(snapshot)

        self.assertEqual(len(widget._entries), 1)

    def test_completed_lap_uses_explicit_previous_lap_number(self) -> None:
        widget = LapsComparisonWidget()
        self.addCleanup(widget.close)

        widget.update_data(
            telemetry_lap(
                current_lap=1,
                previous_lap=92.0,
                previous_lap_number=1,
                sectors=(30.0, 31.0, 31.0),
            )
        )

        self.assertEqual([entry.lap for entry in widget._entries], [1])

    def test_sector_sum_is_reconciled_with_official_lap_time(self) -> None:
        widget = LapsComparisonWidget()
        self.addCleanup(widget.close)

        widget.update_data(
            telemetry_lap(
                current_lap=3,
                previous_lap=115.107,
                sectors=(39.492, 37.800, 38.563),
            )
        )

        entry = widget._entries[0]
        self.assertAlmostEqual(sum(entry.sectors), entry.lap_time)
        self.assertAlmostEqual(entry.sector_3, 37.815)

    def test_session_change_clears_history(self) -> None:
        widget = LapsComparisonWidget()
        self.addCleanup(widget.close)
        widget.update_data(
            telemetry_lap(
                current_lap=2,
                previous_lap=90.0,
                sectors=(30.0, 31.0, 29.0),
            )
        )

        widget.update_data(
            telemetry_lap(
                current_lap=2,
                previous_lap=91.0,
                sectors=(30.2, 31.1, 29.7),
                session_id=2,
            )
        )

        self.assertEqual(len(widget._entries), 1)
        self.assertEqual(widget._entries[0].lap, 1)
        self.assertEqual(widget._entries[0].lap_time, 91.0)

    def test_visible_laps_is_clamped_to_supported_range(self) -> None:
        widget = LapsComparisonWidget()
        self.addCleanup(widget.close)

        widget.apply_customization({"visible_laps": 2})
        self.assertEqual(widget.customization()["visible_laps"], 3)

        widget.apply_customization({"visible_laps": 12})
        self.assertEqual(widget.customization()["visible_laps"], 10)

    def test_height_expands_to_fit_visible_laps_and_ideal_footer(self) -> None:
        widget = LapsComparisonWidget()
        self.addCleanup(widget.close)
        widget.resize(520, 120)
        widget.apply_customization({"visible_laps": 5})

        for lap in range(1, 7):
            widget.update_data(
                telemetry_lap(
                    current_lap=lap + 1,
                    previous_lap=90.0 - lap * 0.2,
                    sectors=(30.0 - lap * 0.05, 31.0, 29.0),
                )
            )

        self.assertEqual(len(widget._visible_entries()), 5)
        self.assertGreaterEqual(widget.height(), widget._desired_height())


if __name__ == "__main__":
    unittest.main()
