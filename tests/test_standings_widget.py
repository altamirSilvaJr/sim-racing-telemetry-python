from __future__ import annotations

import unittest

from PySide6.QtWidgets import QApplication

from telemetry import StandingEntry, StandingsData, TelemetryData
from widgets import StandingsWidget
from widgets.standings_widget import (
    _abbreviate_driver_name,
    _fit_font_to_width,
    _format_lap_delta,
    _format_pit_stop,
    _penalty_badge,
)
from PySide6.QtGui import QFont, QFontMetrics


def make_entries(count: int = 12) -> tuple[StandingEntry, ...]:
    return tuple(
        StandingEntry(
            position=index + 1,
            driver_name=f"Driver {index + 1}",
            team_id=index if index < 10 else 250,
            team_name="Team",
            gap_to_ahead=0.0 if index == 0 else 0.5 + index / 10,
            fastest_lap_time=80.0 + index / 10,
            last_lap_time=80.0 + index / 10,
            tyre_compound=("H", "M", "S", "I", "W")[index % 5],
            lap_deltas_to_player=(index * 0.1, -index * 0.05, None),
            last_pit_stop_lap=10 + index,
            last_pit_stop_duration=2.0 + index / 10,
            is_player=index == 8,
            has_session_fastest_lap=index == 0,
            last_lap_is_personal_best=index in (0, 4),
        )
        for index in range(count)
    )


def make_multiclass_entries() -> tuple[StandingEntry, ...]:
    return (
        StandingEntry(1, "GT Leader", 255, "GT3", 0.0, 91.0, 92.0, "GT3"),
        StandingEntry(
            2,
            "GT Player",
            255,
            "GT3",
            1.2,
            90.5,
            90.5,
            "GT3",
            is_player=True,
        ),
        StandingEntry(3, "GT Third", 255, "GT3", 2.4, 93.0, 94.0, "GT3"),
        StandingEntry(
            1,
            "Hyper Leader",
            255,
            "Hypercar",
            0.0,
            80.0,
            81.0,
            "Hypercar",
        ),
        StandingEntry(
            2,
            "Hyper Second",
            255,
            "Hypercar",
            1.0,
            81.0,
            82.0,
            "Hypercar",
        ),
    )


def telemetry(standings: StandingsData) -> TelemetryData:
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
        standings=standings,
    )


class StandingsWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_combines_leader_and_player_neighbourhood_rows(self) -> None:
        widget = StandingsWidget()
        self.addCleanup(widget.close)
        widget.apply_customization({"leader_rows": 2, "player_rows": 1})
        widget.update_data(
            telemetry(
                StandingsData(
                    car_count=12,
                    current_lap=18,
                    total_laps=57,
                    entries=make_entries(),
                )
            )
        )

        self.assertEqual(
            [entry.position for entry in widget._visible_entries()],
            [1, 2, 3, 8, 9, 10],
        )
        columns = [name for name, _, _ in widget._column_layout(640)]
        self.assertIn("position", columns)
        self.assertIn("team", columns)

    def test_multiclass_entries_are_split_by_class_and_limit_other_classes(
        self,
    ) -> None:
        widget = StandingsWidget()
        self.addCleanup(widget.close)
        widget.apply_customization(
            {
                "leader_rows": 1,
                "player_rows": 0,
                "other_class_rows": 1,
            }
        )
        widget.update_data(
            telemetry(
                StandingsData(
                    category="MULTICLASS",
                    entries=make_multiclass_entries(),
                )
            )
        )

        sections = widget._visible_sections()

        self.assertEqual([name for name, _ in sections], ["GT3", "Hypercar"])
        self.assertEqual(
            [entry.driver_name for entry in sections[0][1]],
            ["GT Leader", "GT Player"],
        )
        self.assertEqual(
            [entry.driver_name for entry in sections[1][1]],
            ["Hyper Leader"],
        )

    def test_optional_columns_can_be_hidden_but_required_columns_remain(self) -> None:
        widget = StandingsWidget()
        self.addCleanup(widget.close)
        widget.apply_customization(
            {
                "show_driver": False,
                "show_tyre": False,
                "show_gap": False,
                "show_fastest_lap": False,
                "show_last_lap": False,
                "show_lap_deltas": False,
                "show_pit_stop": False,
            }
        )

        self.assertEqual(
            [name for name, _, _ in widget._column_layout(640)],
            ["position", "team", "penalty"],
        )

    def test_tyre_column_follows_driver_and_uses_compound_colors(self) -> None:
        widget = StandingsWidget()
        self.addCleanup(widget.close)
        widget.update_data(
            telemetry(StandingsData(entries=make_entries(5)))
        )

        columns = [name for name, _, _ in widget._column_layout(640)]
        self.assertEqual(columns[:4], ["position", "driver", "tyre", "team"])
        self.assertEqual(widget._customization["show_tyre"], True)

    def test_lap_comparison_and_pit_columns_follow_lap_times(self) -> None:
        widget = StandingsWidget()
        self.addCleanup(widget.close)
        entries = make_entries(2)
        widget.update_data(telemetry(StandingsData(entries=entries)))

        columns = [name for name, _, _ in widget._column_layout(900)]
        self.assertEqual(
            columns[-5:],
            [
                "lap_delta_0",
                "lap_delta_1",
                "lap_delta_2",
                "pit_stop",
                "penalty",
            ],
        )
        self.assertEqual(_format_lap_delta(0.425), "0.4")
        self.assertEqual(_format_lap_delta(-0.125), "0.1")
        self.assertEqual(_format_lap_delta(None), "-")
        self.assertEqual(_format_pit_stop(entries[0]), "L10 2.0")

    def test_penalty_badge_prioritizes_pending_race_penalties(self) -> None:
        time_penalty = StandingEntry(
            1, "Driver", 0, "Team", 0.0, 80.0, 81.0,
            time_penalty_seconds=10,
        )
        drive_through = StandingEntry(
            1, "Driver", 0, "Team", 0.0, 80.0, 81.0,
            time_penalty_seconds=10,
            unserved_drive_through_penalties=1,
        )
        stop_go = StandingEntry(
            1, "Driver", 0, "Team", 0.0, 80.0, 81.0,
            time_penalty_seconds=10,
            unserved_drive_through_penalties=1,
            unserved_stop_go_penalties=1,
        )

        self.assertEqual(_penalty_badge(time_penalty)[0], "+10s")
        self.assertEqual(_penalty_badge(drive_through)[0], "DT")
        self.assertEqual(_penalty_badge(stop_go)[0], "SG")

    def test_abbreviates_first_name_and_uses_content_widths(self) -> None:
        widget = StandingsWidget()
        self.addCleanup(widget.close)
        widget.update_data(
            telemetry(
                StandingsData(
                    entries=(
                        StandingEntry(
                            position=1,
                            driver_name="Oscar Piastri",
                            team_id=8,
                            team_name="McLaren",
                            gap_to_ahead=0.0,
                            fastest_lap_time=81.842,
                            last_lap_time=82.120,
                        ),
                        StandingEntry(
                            position=2,
                            driver_name="Max Verstappen",
                            team_id=2,
                            team_name="Red Bull Racing",
                            gap_to_ahead=1.25,
                            fastest_lap_time=82.011,
                            last_lap_time=82.450,
                        ),
                    )
                )
            )
        )

        self.assertEqual(_abbreviate_driver_name("Oscar Piastri"), "O. Piastri")
        self.assertEqual(_abbreviate_driver_name("Piastri"), "O. Piastri")
        self.assertEqual(_abbreviate_driver_name("VERSTAPPEN"), "M. Verstappen")
        self.assertEqual(_abbreviate_driver_name("Madonna"), "Madonna")
        columns = widget._column_layout(640)
        self.assertAlmostEqual(
            sum(width for _, _, width in columns),
            640,
        )

    def test_table_font_and_columns_scale_with_widget(self) -> None:
        widget = StandingsWidget()
        self.addCleanup(widget.close)
        widget.resize(590, 360)

        self.assertEqual(widget._table_font().pixelSize(), 17)

        widget.resize(1180, 720)
        self.assertEqual(widget._table_font().pixelSize(), 34)
        self.assertAlmostEqual(
            sum(width for _, _, width in widget._column_layout(1160)),
            1160,
        )

    def test_row_height_uses_configured_capacity_not_visible_entry_count(self) -> None:
        widget = StandingsWidget()
        self.addCleanup(widget.close)
        widget.resize(590, 360)
        widget.apply_customization({"leader_rows": 4, "player_rows": 2})

        one_entry_height = widget._row_height()
        widget.standings = StandingsData(entries=make_entries(10))
        many_entries_height = widget._row_height()

        self.assertEqual(one_entry_height, many_entries_height)
        self.assertLessEqual(one_entry_height, 40)

        height_one = widget._desired_content_height(1)
        height_two = widget._desired_content_height(2)
        height_ten = widget._desired_content_height(10)
        self.assertAlmostEqual(height_two - height_one, one_entry_height)
        self.assertAlmostEqual(
            height_ten - height_one,
            one_entry_height * 9,
        )

    def test_numeric_font_fits_narrow_time_columns(self) -> None:
        font = QFont()
        font.setPixelSize(17)

        fitted = _fit_font_to_width(font, "1:23.456", 55)

        self.assertLessEqual(
            QFontMetrics(fitted).horizontalAdvance("1:23.456"),
            55,
        )

    def test_custom_row_column_and_item_sizes_are_applied(self) -> None:
        widget = StandingsWidget()
        self.addCleanup(widget.close)
        widget.resize(590, 360)
        widget.apply_customization(
            {
                "row_height": 52,
                "column_width_driver": 140,
                "item_scale_driver": 150,
            }
        )

        self.assertEqual(widget._row_height(), 52)
        self.assertEqual(widget._column_width("driver", []), 140)
        self.assertEqual(widget._column_font("driver").pixelSize(), 26)

    def test_configured_column_width_expands_widget_without_squeezing_others(self) -> None:
        widget = StandingsWidget()
        self.addCleanup(widget.close)
        widget.resize(590, 360)
        widget.standings = StandingsData(entries=make_entries(5))
        before = {
            name: width
            for name, _, width in widget._column_layout(widget.width() - 20)
        }

        widget.apply_customization({"column_width_driver": 300})

        after = {
            name: width
            for name, _, width in widget._column_layout(widget.width() - 20)
        }
        self.assertGreater(widget.width(), 590)
        self.assertAlmostEqual(after["driver"], 300)
        for name, width in before.items():
            if name != "driver":
                self.assertAlmostEqual(after[name], width, delta=0.1)

    def test_supports_lap_and_timed_session_headers(self) -> None:
        widget = StandingsWidget()
        self.addCleanup(widget.close)

        widget.standings = StandingsData(current_lap=8, total_laps=44)
        self.assertEqual(widget._session_progress_text(), "LAP 8 / 44")

        widget.standings = StandingsData(
            timed_race=True,
            current_lap=8,
            elapsed_seconds=1_205,
            total_seconds=2_700,
            estimated_laps_remaining=1,
        )
        self.assertEqual(
            widget._session_progress_text(),
            "00:24:55 / 8/~9",
        )

        widget.standings = StandingsData(
            timed_race=True,
            current_lap=8,
            remaining_seconds=842,
        )
        self.assertEqual(widget._session_progress_text(), "00:14:02 / 8/~?")

        widget.standings = StandingsData(
            session_name="PRACTICE",
            category="GT3",
        )
        self.assertEqual(widget._header_title(), "PRACTICE | GT3")

    def test_team_logo_uses_real_asset_and_unknown_team_fallback(self) -> None:
        widget = StandingsWidget()
        self.addCleanup(widget.close)

        self.assertFalse(widget._helmet_pixmap.isNull())
        self.assertFalse(widget._team_pixmap(1).isNull())
        self.assertFalse(widget._team_pixmap(250).isNull())


if __name__ == "__main__":
    unittest.main()
