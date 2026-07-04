from __future__ import annotations

import unittest

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QSizePolicy

from telemetry import TelemetryData
from widgets import BrakeThrottleWidget
from widgets.brake_widget import GRID_LEVELS, PLOT_BACKGROUND_COLOR


class BrakeThrottleWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_pedal_bars_are_vertical_and_keep_percentage_values(self) -> None:
        widget = BrakeThrottleWidget()
        self.addCleanup(widget.close)
        neutral_icon = widget.steering_icon.pixmap().toImage()

        self.assertEqual(
            widget.throttle_bar.orientation(),
            Qt.Orientation.Vertical,
        )
        self.assertEqual(widget.brake_bar.orientation(), Qt.Orientation.Vertical)
        self.assertEqual(
            widget.throttle_bar.sizePolicy().verticalPolicy(),
            QSizePolicy.Policy.Expanding,
        )

        widget.update_data(
            TelemetryData(
                timestamp=0.0,
                throttle=0.73,
                brake=0.28,
                fuel_remaining=0.0,
                fuel_remaining_laps=0.0,
                fuel_per_lap=0.0,
                estimated_laps=0.0,
                current_lap_time=0.0,
                best_lap_time=0.0,
                ideal_lap_time=0.0,
                delta_to_ideal=0.0,
                gear=4,
                steering=0.5,
                speed_kph=247,
            )
        )

        self.assertEqual(widget.throttle_bar.value(), 73)
        self.assertEqual(widget.brake_bar.value(), 28)
        self.assertEqual(widget.throttle_value.text(), "73%")
        self.assertEqual(widget.brake_value.text(), "28%")
        self.assertEqual(widget.gear_value.text(), "4")
        self.assertFalse(widget.steering_icon.pixmap().isNull())

        widget.resize(430, 150)
        widget.show()
        self.app.processEvents()
        self.assertGreaterEqual(widget.gear_value.height(), 80)
        self.assertGreaterEqual(widget.steering_icon.height(), 80)
        self.assertEqual(widget.speed_value.text(), "247 KM/H")
        self.assertEqual(widget._steering_angle_degrees, 90.0)
        self.assertEqual(widget._steering_rotation_degrees, -90.0)
        speed_item = widget.driving_state.layout().itemAt(1)
        self.assertTrue(speed_item.alignment() & Qt.AlignmentFlag.AlignHCenter)
        self.assertNotEqual(
            neutral_icon,
            widget.steering_icon.pixmap().toImage(),
        )

        icon = widget.steering_icon.pixmap().toImage()
        visible_colors = {
            icon.pixelColor(x, y).name()
            for y in range(icon.height())
            for x in range(icon.width())
            if icon.pixelColor(x, y).alpha() > 0
        }
        self.assertIn("#ffffff", visible_colors)
        self.assertIn("#f85149", visible_colors)

    def test_gear_formats_reverse_and_neutral(self) -> None:
        self.assertEqual(BrakeThrottleWidget._format_gear(-1), "R")
        self.assertEqual(BrakeThrottleWidget._format_gear(0), "N")
        self.assertEqual(BrakeThrottleWidget._format_gear(7), "7")

    def test_each_widget_part_can_be_hidden_independently(self) -> None:
        widget = BrakeThrottleWidget()
        self.addCleanup(widget.close)
        widget.resize(500, 150)
        widget.apply_customization(
            {
                "show_title": False,
                "show_graph": False,
                "show_throttle": False,
                "show_brake": True,
                "show_gear": False,
                "show_steering": True,
                "show_speed": False,
            }
        )

        self.assertTrue(widget.title_label.isHidden())
        self.assertTrue(widget.title_separator.isHidden())
        self.assertTrue(widget.plot.isHidden())
        self.assertTrue(widget.throttle_column.isHidden())
        self.assertFalse(widget.brake_column.isHidden())
        self.assertTrue(widget.gear_value.isHidden())
        self.assertFalse(widget.steering_icon.isHidden())
        self.assertTrue(widget.speed_value.isHidden())
        self.assertEqual(widget.driving_state.width(), 88)

    def test_component_sizes_can_be_adjusted_independently(self) -> None:
        widget = BrakeThrottleWidget()
        self.addCleanup(widget.close)

        widget.apply_customization(
            {
                "graph_width": 340,
                "throttle_width": 70,
                "throttle_bar_width": 24,
                "brake_width": 65,
                "brake_bar_width": 16,
                "gear_size": 96,
                "steering_size": 104,
                "speed_width": 120,
                "speed_font_size": 18,
            }
        )

        self.assertEqual(widget.plot.minimumWidth(), 340)
        self.assertEqual(widget.plot.maximumWidth(), 340)
        self.assertEqual(widget.throttle_column.width(), 70)
        self.assertEqual(widget.brake_column.width(), 65)
        self.assertEqual(widget.throttle_bar.width(), 24)
        self.assertEqual(widget.brake_bar.width(), 16)
        self.assertEqual(widget.gear_value.width(), 96)
        self.assertEqual(widget.steering_icon.width(), 104)
        self.assertEqual(widget.speed_value.width(), 120)
        self.assertIn("font-size: 18px", widget.speed_value.styleSheet())
        self.assertGreaterEqual(widget.width(), 340 + 70 + 65 + 96 + 104)

    def test_widget_width_tracks_enabled_component_groups(self) -> None:
        widget = BrakeThrottleWidget()
        self.addCleanup(widget.close)
        widget.resize(570, 150)

        widget.apply_customization(
            {
                "show_gear": False,
                "show_steering": False,
                "show_speed": False,
            }
        )
        compact_width = widget.width()

        widget.apply_customization(
            {
                "show_gear": True,
                "show_steering": True,
                "show_speed": True,
            }
        )

        self.assertLess(compact_width, 570)
        self.assertGreaterEqual(widget.width(), 568)

    def test_plot_keeps_fixed_background_and_percentage_guides(self) -> None:
        widget = BrakeThrottleWidget()
        self.addCleanup(widget.close)

        widget.apply_customization(
            {
                "background_color": "#ffffff",
                "background_opacity": 10,
            }
        )

        self.assertEqual(
            widget.plot.backgroundBrush().color().name(),
            PLOT_BACKGROUND_COLOR,
        )
        self.assertEqual(len(widget.grid_lines), 5)
        self.assertEqual(
            tuple(line.value() for line in widget.grid_lines),
            GRID_LEVELS,
        )
        self.assertEqual(len(widget._separators), 1)
        self.assertTrue(
            all(separator.height() == 1 for separator in widget._separators)
        )


if __name__ == "__main__":
    unittest.main()
