from __future__ import annotations

import unittest

from PySide6.QtWidgets import QApplication

from telemetry import TelemetryData, WeatherData, WeatherForecastSample
from widgets.weather_widget import WeatherWidget


def telemetry_with_weather(weather: WeatherData) -> TelemetryData:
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
        weather=weather,
    )


class WeatherWidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_widget_tracks_weather_snapshot(self) -> None:
        widget = WeatherWidget()
        self.addCleanup(widget.close)
        weather = WeatherData(
            condition="light_rain",
            air_temp_c=22.0,
            track_temp_c=31.0,
            rain_intensity_percent=35.0,
            forecast=(WeatherForecastSample(10, "heavy_rain", 20.0, 28.0, 70.0),),
        )

        widget.update_data(telemetry_with_weather(weather))

        self.assertEqual(widget.weather, weather)
        self.assertEqual(widget._format_temp(widget.weather.air_temp_c), "22C")
        self.assertEqual(widget._format_percent(widget._rain_value()), "35%")
        widget.resize(300, 190)
        widget.show()
        self.app.processEvents()
        self.assertFalse(widget.grab().isNull())

    def test_can_hide_forecast_and_remove_border(self) -> None:
        widget = WeatherWidget()
        self.addCleanup(widget.close)

        widget.apply_customization(
            {
                "show_weather_forecast": False,
                "show_border": False,
            }
        )

        self.assertFalse(widget.customization()["show_weather_forecast"])
        self.assertFalse(widget.customization()["show_border"])
        self.assertIn("border: none", widget.styleSheet())

    def test_forecast_area_is_reserved_below_weather_values(self) -> None:
        widget = WeatherWidget()
        self.addCleanup(widget.close)
        widget.resize(300, 190)
        widget.update_data(
            telemetry_with_weather(
                WeatherData(
                    condition="light_rain",
                    air_temp_c=22.0,
                    track_temp_c=31.0,
                    rain_intensity_percent=30.0,
                    wind_speed_mps=5.0,
                    forecast=(
                        WeatherForecastSample(10, "overcast", 22.0, 30.0, 40.0),
                        WeatherForecastSample(20, "light_rain", 21.0, 28.0, 60.0),
                        WeatherForecastSample(30, "heavy_rain", 20.0, 26.0, 80.0),
                    ),
                )
            )
        )
        content = widget.rect().adjusted(10, 10, -10, -10)
        forecast = widget._forecast_rect(content, widget._ui_scale())

        self.assertIsNotNone(forecast)
        self.assertGreater(forecast.top(), content.top() + 120)


if __name__ == "__main__":
    unittest.main()
