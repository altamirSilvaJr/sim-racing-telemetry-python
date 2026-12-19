from __future__ import annotations

import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtWidgets import QApplication, QDialog

from layout import LayoutFile, LayoutManager, WidgetLayout
from telemetry import TelemetryData
from ui.main_window import MainWindow
from ui.widget_customization_dialog import WidgetCustomizationDialog
from widgets import (
    BrakeThrottleWidget,
    DrsWidget,
    ErsWidget,
    FuelWidget,
    GearRpmWidget,
    LapsComparisonWidget,
    RaceFlagWidget,
    RelativesWidget,
    StandingsWidget,
    SystemClockWidget,
    TimingWidget,
    TrackMapWidget,
    TyresDamageWidget,
    WeatherWidget,
)


def telemetry_with_delta(delta: float) -> TelemetryData:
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
        previous_lap_time=0.0,
        previous_lap_delta_to_best=delta,
    )


class WidgetCustomizationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_brake_widget_applies_common_and_line_settings(self) -> None:
        widget = BrakeThrottleWidget()
        self.addCleanup(widget.close)

        widget.apply_customization(
            {
                "background_color": "#123456",
                "background_opacity": 50,
                "text_color": "#abcdef",
                "throttle_line_color": "#112233",
                "brake_line_color": "#445566",
                "line_width": 4,
            }
        )

        self.assertIn("rgba(18, 52, 86, 128)", widget.styleSheet())
        self.assertIn("#abcdef", widget.styleSheet())
        self.assertIn("QFrame#widgetSeparator", widget.styleSheet())
        self.assertEqual(widget.throttle_curve.opts["pen"].color().name(), "#112233")
        self.assertEqual(widget.brake_curve.opts["pen"].color().name(), "#445566")
        self.assertEqual(widget.throttle_curve.opts["pen"].width(), 4)

    def test_brake_dialog_exposes_component_visibility_controls(self) -> None:
        widget = BrakeThrottleWidget()
        dialog = WidgetCustomizationDialog(widget, "Brake / Throttle")
        self.addCleanup(widget.close)
        self.addCleanup(dialog.close)

        self.assertTrue(
            {
                "show_title",
                "show_graph",
                "show_throttle",
                "show_brake",
                "show_gear",
                "show_rpm_leds",
                "show_steering",
                "show_speed",
            }.issubset(dialog.boolean_controls)
        )
        self.assertTrue(
            {
                "graph_width",
                "throttle_width",
                "throttle_bar_width",
                "brake_width",
                "brake_bar_width",
                "gear_size",
                "rpm_led_size",
                "rpm_led_spacing",
                "rpm_led_height",
                "rpm_led_margin",
                "steering_size",
                "speed_width",
                "speed_font_size",
            }.issubset(dialog.integer_controls)
        )
        self.assertLess(
            dialog.form_rows.index("Throttle"),
            dialog.form_rows.index("Throttle column width"),
        )
        self.assertLess(
            dialog.form_rows.index("Throttle column width"),
            dialog.form_rows.index("Throttle bar width"),
        )
        self.assertLess(
            dialog.form_rows.index("Throttle bar width"),
            dialog.form_rows.index("Throttle line"),
        )
        self.assertLess(
            dialog.form_rows.index("Brake"),
            dialog.form_rows.index("Brake column width"),
        )
        self.assertLess(
            dialog.form_rows.index("Brake column width"),
            dialog.form_rows.index("Brake bar width"),
        )
        self.assertLess(
            dialog.form_rows.index("Brake bar width"),
            dialog.form_rows.index("Brake line"),
        )
        self.assertLess(
            dialog.form_rows.index("Steering wheel"),
            dialog.form_rows.index("Steering wheel size"),
        )
        self.assertGreaterEqual(len(dialog.component_separators), 6)
        self.assertIn("-- Throttle --", dialog.form_rows)
        self.assertIn("-- Brake --", dialog.form_rows)
        self.assertIn("-- RPM LEDs --", dialog.form_rows)
        self.assertLess(
            dialog.form_rows.index("RPM LEDs"),
            dialog.form_rows.index("LED size"),
        )
        self.assertLess(
            dialog.form_rows.index("LED size"),
            dialog.form_rows.index("LED spacing"),
        )
        self.assertLess(
            dialog.form_rows.index("LED spacing"),
            dialog.form_rows.index("LED row height"),
        )

    def test_brake_widget_updates_rpm_leds_and_suggested_gear(self) -> None:
        widget = BrakeThrottleWidget()
        self.addCleanup(widget.close)
        widget.resize(640, 160)
        widget.show()
        widget.apply_customization(
            {
                "rpm_led_size": 14,
                "rpm_led_spacing": 5,
                "rpm_led_height": 26,
                "rpm_led_margin": 18,
            }
        )

        widget.update_data(
            TelemetryData(
                timestamp=0.0,
                throttle=0.5,
                brake=0.0,
                fuel_remaining=0.0,
                fuel_remaining_laps=0.0,
                fuel_per_lap=0.0,
                estimated_laps=0.0,
                current_lap_time=0.0,
                best_lap_time=0.0,
                ideal_lap_time=0.0,
                delta_to_ideal=0.0,
                gear=4,
                suggested_gear=5,
                rpm_warning_percent=80,
            )
        )
        self.app.processEvents()

        self.assertEqual(widget.gear_value.gear, 4)
        self.assertEqual(widget.gear_value.suggested_gear, 5)
        self.assertEqual(widget.rpm_leds.rpm_warning_percent, 80)
        self.assertFalse(widget.rpm_leds.isHidden())
        self.assertGreaterEqual(widget.rpm_leds.width(), widget.width() - 20)
        self.assertEqual(widget.rpm_leds.height(), 26)
        self.assertEqual(widget.customization()["rpm_led_size"], 14)
        self.assertEqual(widget.customization()["rpm_led_spacing"], 5)

    def test_fuel_and_timing_apply_specialized_colors(self) -> None:
        fuel = FuelWidget()
        timing = TimingWidget()
        self.addCleanup(fuel.close)
        self.addCleanup(timing.close)

        fuel.apply_customization({"fuel_bar_color": "#2468ac"})
        self.assertIn("#2468ac", fuel.fuel_bar.styleSheet())

        timing.apply_customization(
            {
                "positive_delta_color": "#aa1100",
                "negative_delta_color": "#00aa11",
            }
        )
        timing.update_data(telemetry_with_delta(0.5))
        self.assertIn("#aa1100", timing.delta_value.styleSheet())
        timing.update_data(telemetry_with_delta(-0.5))
        self.assertIn("#00aa11", timing.delta_value.styleSheet())
        timing.update_data(telemetry_with_delta(math.nan))
        self.assertIn(
            timing.customization()["text_color"],
            timing.delta_value.styleSheet(),
        )

    def test_gear_rpm_widget_exposes_three_rpm_colors(self) -> None:
        widget = GearRpmWidget()
        self.addCleanup(widget.close)

        widget.apply_customization(
            {
                "rpm_low_color": "#112233",
                "rpm_mid_color": "#445566",
                "rpm_high_color": "#778899",
            }
        )

        self.assertEqual(widget._rpm_color(0.5).name(), "#112233")
        self.assertEqual(widget._rpm_color(0.8).name(), "#445566")
        self.assertEqual(widget._rpm_color(0.95).name(), "#778899")

    def test_standings_dialog_exposes_columns_and_row_ranges(self) -> None:
        widget = StandingsWidget()
        self.addCleanup(widget.close)
        dialog = WidgetCustomizationDialog(widget, "Standings")

        self.assertEqual(
            set(dialog.boolean_controls),
            {
                "show_border",
                "show_driver",
                "show_tyre",
                "show_gap",
                "show_fastest_lap",
                "show_last_lap",
                "show_lap_deltas",
                "show_pit_stop",
            },
        )
        self.assertEqual(
            set(dialog.integer_controls),
            {
                "leader_rows",
                "player_rows",
                "other_class_rows",
                "row_height",
                *{
                    f"column_width_{column}"
                    for column in (
                        "position",
                        "driver",
                        "tyre",
                        "team",
                        "gap",
                        "fastest",
                        "last",
                        "lap_delta_0",
                        "lap_delta_1",
                        "lap_delta_2",
                        "pit_stop",
                        "penalty",
                    )
                },
                *{
                    f"item_scale_{column}"
                    for column in (
                        "position",
                        "driver",
                        "tyre",
                        "team",
                        "gap",
                        "fastest",
                        "last",
                        "lap_delta_0",
                        "lap_delta_1",
                        "lap_delta_2",
                        "pit_stop",
                        "penalty",
                    )
                },
            },
        )
        self.assertLess(
            dialog.form_rows.index("Driver"),
            dialog.form_rows.index("Driver column width"),
        )
        self.assertLess(
            dialog.form_rows.index("Driver column width"),
            dialog.form_rows.index("Driver item size"),
        )
        self.assertLess(
            dialog.form_rows.index("Gap"),
            dialog.form_rows.index("Gap column width"),
        )
        self.assertIn("-- Driver --", dialog.form_rows)
        self.assertIn("-- Gap --", dialog.form_rows)
        dialog.boolean_controls["show_gap"].setChecked(False)
        dialog.integer_controls["leader_rows"].setValue(8)
        dialog.integer_controls["column_width_driver"].setValue(140)
        dialog.integer_controls["item_scale_driver"].setValue(125)
        dialog.accept()

        self.assertFalse(widget.customization()["show_gap"])
        self.assertEqual(widget.customization()["leader_rows"], 8)
        self.assertEqual(widget.customization()["column_width_driver"], 140)
        self.assertEqual(widget.customization()["item_scale_driver"], 125)

    def test_relatives_dialog_exposes_colors_and_row_ranges(self) -> None:
        widget = RelativesWidget()
        self.addCleanup(widget.close)
        dialog = WidgetCustomizationDialog(widget, "Relatives")

        self.assertIn("lap_behind_color", dialog.color_buttons)
        self.assertIn("lap_ahead_color", dialog.color_buttons)
        self.assertIn("driver_text_color", dialog.color_buttons)
        self.assertIn("gap_text_color", dialog.color_buttons)
        self.assertIn("position_background_color", dialog.color_buttons)
        self.assertEqual(
            set(dialog.integer_controls),
            {
                "relative_rows_ahead",
                "relative_rows_behind",
                "relative_row_height",
                "relative_position_width",
                "relative_header_font_size",
                "relative_position_font_size",
                "relative_driver_font_size",
                "relative_gap_font_size",
                "relative_gap_width",
                "relative_gap_decimals",
            },
        )
        self.assertIn("-- Relative rows --", dialog.form_rows)
        self.assertIn("-- Relative position --", dialog.form_rows)
        self.assertIn("-- Relative driver --", dialog.form_rows)
        self.assertIn("-- Relative gap --", dialog.form_rows)
        self.assertEqual(
            dialog.integer_controls["relative_rows_ahead"].minimum(),
            1,
        )
        self.assertEqual(
            dialog.integer_controls["relative_rows_ahead"].maximum(),
            5,
        )

    def test_tyres_damage_dialog_exposes_temperature_unit(self) -> None:
        widget = TyresDamageWidget()
        self.addCleanup(widget.close)
        dialog = WidgetCustomizationDialog(widget, "Tyres / Damage")

        self.assertEqual(
            set(dialog.boolean_controls),
            {"show_border", "temperature_fahrenheit"},
        )

    def test_track_map_dialog_exposes_update_toggle(self) -> None:
        widget = TrackMapWidget()
        self.addCleanup(widget.close)
        dialog = WidgetCustomizationDialog(widget, "Track Map")
        self.addCleanup(dialog.close)

        self.assertIn("keep_updating_map", dialog.boolean_controls)
        self.assertIn("map_color", dialog.color_buttons)
        self.assertIn("map_outline_color", dialog.color_buttons)
        self.assertIn("player_color", dialog.color_buttons)
        self.assertIn("lap_behind_color", dialog.color_buttons)
        self.assertIn("lap_ahead_color", dialog.color_buttons)
        self.assertIn("marker_size", dialog.integer_controls)
        self.assertIn("show_track_name", dialog.boolean_controls)
        self.assertIn(
            "update_map_only_with_faster_lap",
            dialog.boolean_controls,
        )
        self.assertIn("-- Track map --", dialog.form_rows)

    def test_laps_comparison_dialog_exposes_visible_laps_range(self) -> None:
        widget = LapsComparisonWidget()
        self.addCleanup(widget.close)
        dialog = WidgetCustomizationDialog(widget, "Laps Comparison")
        self.addCleanup(dialog.close)

        self.assertIn("visible_laps", dialog.integer_controls)
        self.assertIn("best_value_color", dialog.color_buttons)
        self.assertIn("-- Laps comparison --", dialog.form_rows)
        self.assertEqual(dialog.integer_controls["visible_laps"].minimum(), 3)
        self.assertEqual(dialog.integer_controls["visible_laps"].maximum(), 10)

    def test_weather_dialog_exposes_forecast_toggle_and_accent(self) -> None:
        widget = WeatherWidget()
        self.addCleanup(widget.close)
        dialog = WidgetCustomizationDialog(widget, "Weather")
        self.addCleanup(dialog.close)

        self.assertIn("weather_accent_color", dialog.color_buttons)
        self.assertIn("show_weather_forecast", dialog.boolean_controls)
        self.assertIn("-- Weather --", dialog.form_rows)

    def test_all_widgets_can_remove_their_border(self) -> None:
        widget_types = (
            BrakeThrottleWidget,
            DrsWidget,
            ErsWidget,
            FuelWidget,
            TimingWidget,
            LapsComparisonWidget,
            GearRpmWidget,
            RaceFlagWidget,
            StandingsWidget,
            SystemClockWidget,
            RelativesWidget,
            TrackMapWidget,
            TyresDamageWidget,
            WeatherWidget,
        )
        for widget_type in widget_types:
            with self.subTest(widget=widget_type.__name__):
                widget = widget_type()
                self.addCleanup(widget.close)
                widget.apply_customization({"show_border": False})
                self.assertFalse(widget.customization()["show_border"])
                self.assertIn("border: none", widget.styleSheet())

    def test_dialog_previews_changes_and_cancel_restores_original(self) -> None:
        widget = FuelWidget()
        self.addCleanup(widget.close)
        original = widget.customization()
        dialog = WidgetCustomizationDialog(widget, "Fuel")

        dialog.set_color("background_color", "#334455")
        dialog.set_color("fuel_bar_color", "#abcdef")
        dialog.opacity_slider.setValue(35)
        self.assertEqual(widget.customization()["background_opacity"], 35)
        self.assertEqual(widget.customization()["fuel_bar_color"], "#abcdef")

        dialog.reject()
        self.assertEqual(dialog.result(), QDialog.DialogCode.Rejected)
        self.assertEqual(widget.customization(), original)

    def test_customization_loads_from_layout(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            customization = {
                "background_color": "#102030",
                "background_opacity": 65,
                "text_color": "#eeeeee",
                "show_border": True,
                "fuel_bar_color": "#fedcba",
            }
            manager.save(
                LayoutFile(
                    widgets=[
                        WidgetLayout(
                            widget_id=FuelWidget.widget_id,
                            x=10,
                            y=10,
                            width=300,
                            height=140,
                            customization=customization,
                        )
                    ]
                )
            )

            window = MainWindow(manager, start_udp_listener=False)
            self.addCleanup(window.close)
            fuel = window.widget_manager.get("fuel_preview")

            self.assertEqual(fuel.customization(), customization)
            self.assertEqual(window.fuel_edit_button.text(), "Edit")


if __name__ == "__main__":
    unittest.main()
