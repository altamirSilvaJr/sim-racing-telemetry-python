from __future__ import annotations

import unittest

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication

from telemetry import TelemetryData
from widgets import TimingWidget
from widgets.timing_widget import _format_sector_time


def telemetry(
    *,
    current: float,
    previous: float,
    best: float,
    delta: float,
    sectors: tuple[float, float, float] = (0.0, 0.0, 0.0),
    completed: tuple[bool, bool, bool] = (False, False, False),
    personal: tuple[float, float, float] = (0.0, 0.0, 0.0),
    session: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> TelemetryData:
    return TelemetryData(
        timestamp=0.0,
        throttle=0.0,
        brake=0.0,
        fuel_remaining=0.0,
        fuel_remaining_laps=0.0,
        fuel_per_lap=0.0,
        estimated_laps=0.0,
        current_lap_time=current,
        best_lap_time=best,
        ideal_lap_time=0.0,
        delta_to_ideal=0.0,
        previous_lap_time=previous,
        previous_lap_delta_to_best=delta,
        current_sector_times=sectors,
        completed_sectors=completed,
        personal_best_sector_times=personal,
        session_best_sector_times=session,
    )


class TimingWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_displays_requested_lap_times_and_slower_delta(self) -> None:
        widget = TimingWidget()
        self.addCleanup(widget.close)

        widget.update_data(
            telemetry(
                current=12.345,
                previous=84.750,
                best=83.500,
                delta=1.250,
            )
        )

        self.assertEqual(widget.best_value.text(), "1:23.500")
        self.assertEqual(widget.previous_value.text(), "1:24.750")
        self.assertEqual(widget.delta_value.text(), "+1.250")
        self.assertIn("#f85149", widget.delta_value.styleSheet())
        self.assertEqual(widget.current_value.text(), "0:12.345")

    def test_new_best_lap_uses_green_negative_delta(self) -> None:
        widget = TimingWidget()
        self.addCleanup(widget.close)

        widget.update_data(
            telemetry(
                current=1.0,
                previous=82.900,
                best=82.900,
                delta=-0.600,
            )
        )

        self.assertEqual(widget.delta_value.text(), "-0.600")
        self.assertIn("#3fb950", widget.delta_value.styleSheet())

    def test_uses_horizontal_painted_layout_without_child_separators(self) -> None:
        widget = TimingWidget()
        self.addCleanup(widget.close)

        self.assertEqual(len(widget._separators), 0)
        self.assertTrue(widget.delta_value.isHidden())
        self.assertTrue(widget.current_value.isHidden())

    def test_resize_handle_follows_visible_band_corner(self) -> None:
        widget = TimingWidget()
        self.addCleanup(widget.close)
        widget.resize(760, 150)

        handle = widget.resize_handle_rect()

        self.assertTrue(handle.contains(QPoint(745, 105)))
        self.assertLess(handle.bottom(), widget.height())

    def test_sector_colors_prioritize_session_then_personal_best(self) -> None:
        widget = TimingWidget()
        self.addCleanup(widget.close)
        widget.update_data(
            telemetry(
                current=60.0,
                previous=84.0,
                best=83.0,
                delta=1.0,
                sectors=(24.8, 28.0, 31.4),
                completed=(True, True, True),
                personal=(25.0, 28.0, 31.0),
                session=(24.8, 27.8, 30.8),
            )
        )

        self.assertEqual(widget._sector_color(0).name(), "#a855f7")
        self.assertEqual(widget._sector_color(1).name(), "#238636")
        self.assertEqual(widget._sector_color(2).name(), "#da3633")
        self.assertEqual(_format_sector_time(25.421), "25.421")

    def test_sector_tabs_touch_band_and_overlap_in_priority_order(self) -> None:
        widget = TimingWidget()
        self.addCleanup(widget.close)
        widget.resize(760, 150)
        circle, band, scale = widget._layout_geometry()

        sector_one, sector_two, sector_three = widget._sector_rects(
            band,
            circle,
            scale,
        )

        self.assertEqual(sector_one.top(), band.bottom())
        self.assertGreater(sector_one.right(), sector_two.left())
        self.assertGreater(sector_two.right(), sector_three.left())

    def test_in_progress_sector_keeps_neutral_state_with_live_time(self) -> None:
        widget = TimingWidget()
        self.addCleanup(widget.close)
        widget.update_data(
            telemetry(
                current=30.0,
                previous=84.0,
                best=83.0,
                delta=1.0,
                sectors=(25.1, 4.9, 0.0),
                completed=(True, False, False),
                personal=(25.2, 28.0, 31.0),
                session=(25.0, 27.8, 30.8),
            )
        )

        self.assertEqual(_format_sector_time(widget._current_sector_times[1]), "4.900")
        self.assertFalse(widget._completed_sectors[1])


if __name__ == "__main__":
    unittest.main()
