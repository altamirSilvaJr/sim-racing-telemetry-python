from __future__ import annotations

import unittest

from PySide6.QtWidgets import QApplication

from telemetry import CarConditionData, TelemetryData, TyreCondition
from widgets import TyresDamageWidget
from widgets.tyres_damage_widget import (
    DAMAGE_LIGHT,
    DAMAGE_MEDIUM,
    DAMAGE_SEVERE,
    TYRE_BLUE,
    TYRE_GREEN,
    TYRE_ORANGE,
    _damage_color,
    _interpolate_color,
    _tyre_temperature_color,
)


def telemetry(condition: CarConditionData) -> TelemetryData:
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
        car_condition=condition,
    )


class TyresDamageWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_uses_processed_outline_and_masks(self) -> None:
        widget = TyresDamageWidget()
        self.addCleanup(widget.close)

        self.assertFalse(widget._outline.isNull())
        self.assertTrue(all(not image.isNull() for image in widget._masks.values()))

    def test_temperature_and_damage_thresholds(self) -> None:
        self.assertEqual(_tyre_temperature_color(69), TYRE_BLUE)
        self.assertEqual(_tyre_temperature_color(70), TYRE_BLUE)
        self.assertEqual(
            _tyre_temperature_color(77.5),
            _interpolate_color(TYRE_BLUE, TYRE_GREEN, 0.5),
        )
        self.assertEqual(_tyre_temperature_color(85), TYRE_GREEN)
        self.assertEqual(_tyre_temperature_color(90), TYRE_GREEN)
        self.assertEqual(_tyre_temperature_color(105), TYRE_GREEN)
        self.assertEqual(
            _tyre_temperature_color(110),
            _interpolate_color(TYRE_GREEN, TYRE_ORANGE, 0.5),
        )
        self.assertEqual(_tyre_temperature_color(115), TYRE_ORANGE)
        self.assertEqual(_tyre_temperature_color(120), TYRE_ORANGE)
        self.assertEqual(_tyre_temperature_color(59, 60), TYRE_GREEN)
        self.assertEqual(_tyre_temperature_color(40, 60), TYRE_BLUE)
        self.assertEqual(_tyre_temperature_color(80, 60), TYRE_ORANGE)
        self.assertIsNone(_damage_color(0))
        self.assertEqual(_damage_color(12), DAMAGE_LIGHT)
        self.assertEqual(_damage_color(35), DAMAGE_MEDIUM)
        self.assertEqual(_damage_color(70), DAMAGE_SEVERE)

    def test_formats_celsius_and_fahrenheit_with_wear(self) -> None:
        widget = TyresDamageWidget()
        self.addCleanup(widget.close)
        tyre = TyreCondition(100, 27.4)

        self.assertEqual(widget._tyre_text(tyre), "100.0°C\n27%")
        self.assertEqual(
            widget._tyre_text(tyre, wear_first=True),
            "27%\n100.0°C",
        )
        widget.apply_customization({"temperature_fahrenheit": True})
        self.assertEqual(widget._tyre_text(tyre), "212.0°F\n27%")

    def test_value_font_scales_with_widget_size(self) -> None:
        widget = TyresDamageWidget()
        self.addCleanup(widget.close)

        widget.resize(500, 420)
        self.assertEqual(widget._value_font_size(), 36)
        widget.resize(250, 210)
        self.assertEqual(widget._value_font_size(), 18)
        widget.resize(750, 630)
        self.assertEqual(widget._value_font_size(), 54)

    def test_updates_normalized_condition(self) -> None:
        widget = TyresDamageWidget()
        self.addCleanup(widget.close)
        condition = CarConditionData(
            tyres=(TyreCondition(90, 10),) * 4,
            front_left_wing_damage=15,
        )

        widget.update_data(telemetry(condition))

        self.assertEqual(widget.condition, condition)

    def test_touring_style_uses_body_damage_and_damaged_tyres(self) -> None:
        widget = TyresDamageWidget()
        self.addCleanup(widget.close)
        condition = CarConditionData(
            tyres=(
                TyreCondition(90, 10, is_flat=True),
                TyreCondition(90, 10),
                TyreCondition(90, 10),
                TyreCondition(90, 10, is_detached=True),
            ),
            vehicle_style="touring",
            body_damage_zones=(0, 35, 75, 0, 0, 0, 0, 0),
        )

        widget.update_data(telemetry(condition))

        self.assertEqual(widget._vehicle_style(), "touring")
        self.assertEqual(widget.condition.body_damage_zones[1:3], (35, 75))


if __name__ == "__main__":
    unittest.main()
