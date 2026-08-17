from __future__ import annotations

import inspect
import unittest

from PySide6.QtWidgets import QApplication

from telemetry import RelativeEntry, RelativesData, StandingsData, TelemetryData
from widgets import RelativesWidget
from widgets.relatives_widget import _format_relative_time


def telemetry(
    entries: tuple[RelativeEntry, ...],
    *,
    session_name: str = "",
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
        best_lap_time=0.0,
        ideal_lap_time=0.0,
        delta_to_ideal=0.0,
        relatives=RelativesData(entries=entries),
        standings=StandingsData(session_name=session_name),
    )


class RelativesWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_selects_nearest_cars_by_distance_not_position(self) -> None:
        widget = RelativesWidget()
        self.addCleanup(widget.close)
        widget.apply_customization(
            {"relative_rows_ahead": 1, "relative_rows_behind": 1}
        )
        widget.update_data(
            telemetry(
                (
                    RelativeEntry(1, "Leader", 420.0, 7.0, 1),
                    RelativeEntry(12, "Nearest Ahead", 35.0),
                    RelativeEntry(8, "Player", 0.0, is_player=True),
                    RelativeEntry(4, "Nearest Behind", -20.0),
                    RelativeEntry(15, "Far Behind", -300.0, -5.0, -1),
                )
            )
        )

        self.assertEqual(
            [entry.driver_name for entry in widget._visible_entries()],
            ["Nearest Ahead", "Player", "Nearest Behind"],
        )

    def test_row_limits_are_clamped_between_one_and_five(self) -> None:
        widget = RelativesWidget()
        self.addCleanup(widget.close)

        widget.apply_customization(
            {"relative_rows_ahead": 0, "relative_rows_behind": 12}
        )

        self.assertEqual(widget.customization()["relative_rows_ahead"], 1)
        self.assertEqual(widget.customization()["relative_rows_behind"], 5)

    def test_exposes_custom_lap_difference_colors(self) -> None:
        widget = RelativesWidget()
        self.addCleanup(widget.close)
        widget.apply_customization(
            {
                "lap_behind_color": "#55aadd",
                "lap_ahead_color": "#dd5566",
                "row_even_color": "#101820",
                "row_odd_color": "#202830",
                "player_row_color": "#304050",
                "position_background_color": "#eeeeee",
                "position_text_color": "#111111",
                "driver_text_color": "#abcdef",
                "gap_text_color": "#fedcba",
                "header_text_color": "#123abc",
                "relative_row_height": 42,
                "relative_position_width": 58,
                "relative_header_font_size": 21,
                "relative_position_font_size": 18,
                "relative_driver_font_size": 19,
                "relative_gap_font_size": 20,
                "relative_gap_width": 80,
                "relative_gap_decimals": 1,
            }
        )

        self.assertEqual(widget.customization()["lap_behind_color"], "#55aadd")
        self.assertEqual(widget.customization()["lap_ahead_color"], "#dd5566")
        self.assertEqual(widget.customization()["driver_text_color"], "#abcdef")
        self.assertEqual(widget.customization()["relative_row_height"], 42)
        self.assertEqual(widget.customization()["relative_gap_width"], 80)
        self.assertEqual(widget.customization()["relative_gap_decimals"], 1)

    def test_lap_difference_colors_are_only_used_during_race(self) -> None:
        widget = RelativesWidget()
        self.addCleanup(widget.close)
        ahead_by_lap = RelativeEntry(1, "Leader", 40.0, 1.0, 1)

        widget.update_data(telemetry((ahead_by_lap,), session_name="PRACTICE"))
        self.assertEqual(
            widget._entry_background(ahead_by_lap, 0).name(),
            widget.customization()["row_even_color"],
        )

        widget.update_data(telemetry((ahead_by_lap,), session_name="RACE"))
        self.assertEqual(
            widget._entry_background(ahead_by_lap, 0).name(),
            widget.customization()["lap_ahead_color"],
        )

    def test_relative_item_fonts_use_independent_sizes(self) -> None:
        widget = RelativesWidget()
        self.addCleanup(widget.close)
        widget.resize(260, 260)
        widget.apply_customization(
            {
                "relative_header_font_size": 22,
                "relative_position_font_size": 18,
                "relative_driver_font_size": 20,
                "relative_gap_font_size": 16,
            }
        )

        self.assertEqual(widget._table_font("header").pixelSize(), 22)
        self.assertEqual(widget._table_font("position").pixelSize(), 18)
        self.assertEqual(widget._table_font("driver").pixelSize(), 20)
        self.assertEqual(widget._table_font("gap").pixelSize(), 16)

    def test_position_marker_uses_straight_rectangle(self) -> None:
        source = inspect.getsource(RelativesWidget._draw_position_marker)

        self.assertIn("drawRect", source)
        self.assertNotIn("drawPolygon", source)

    def test_rows_use_standings_like_rounded_background(self) -> None:
        source = inspect.getsource(RelativesWidget._draw_entry)

        self.assertIn("drawRoundedRect", source)
        self.assertIn("vertical_padding", source)
        self.assertIn("row_gap", source)

    def test_formats_signed_time_gap(self) -> None:
        self.assertEqual(_format_relative_time(0.842), "+0.842")
        self.assertEqual(_format_relative_time(-12.3456), "-12.346")
        self.assertEqual(_format_relative_time(65.25), "+1:05.250")
        self.assertEqual(_format_relative_time(0.0), "0.000")
        self.assertEqual(_format_relative_time(0.842, 1), "+0.8")
        self.assertEqual(_format_relative_time(-12.3456, 2), "-12.35")
        self.assertEqual(_format_relative_time(65.25, 1), "+1:05.2")
        self.assertEqual(_format_relative_time(12.3456, 0), "+12")

    def test_table_font_scales_with_widget(self) -> None:
        widget = RelativesWidget()
        self.addCleanup(widget.close)
        widget.resize(260, 260)

        self.assertEqual(widget._table_font().pixelSize(), 17)

        widget.resize(520, 520)
        self.assertEqual(widget._table_font().pixelSize(), 34)


if __name__ == "__main__":
    unittest.main()
