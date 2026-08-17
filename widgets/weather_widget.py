"""Weather telemetry widget."""

from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from telemetry.models import TelemetryData, WeatherData
from widgets.base_widget import BaseWidget, background_css, border_css


CONDITION_LABELS = {
    "clear": "CLEAR",
    "light_cloud": "LIGHT CLOUD",
    "overcast": "OVERCAST",
    "light_rain": "LIGHT RAIN",
    "heavy_rain": "HEAVY RAIN",
    "storm": "STORM",
    "wet": "WET TRACK",
    "unknown": "WEATHER",
}
CONDITION_COLORS = {
    "clear": "#f2c94c",
    "light_cloud": "#a8b3c2",
    "overcast": "#7d8590",
    "light_rain": "#38bdf8",
    "heavy_rain": "#3b82f6",
    "storm": "#c05cff",
    "wet": "#2dd4bf",
    "unknown": "#e6edf3",
}
MUTED_TEXT_COLOR = "#a8b3c2"


class WeatherWidget(BaseWidget):
    """Display current weather, surface state, wind, and short forecast."""

    widget_id = "weather_widget"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.weather = WeatherData()
        self.setObjectName("weatherWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.apply_customization({})

    def customization_defaults(self) -> dict[str, Any]:
        return {
            **super().customization_defaults(),
            "weather_accent_color": "#38bdf8",
            "show_weather_forecast": True,
        }

    def _apply_customization(self) -> None:
        background = background_css(
            self._customization["background_color"],
            self._customization["background_opacity"],
        )
        border = border_css(self._customization["show_border"])
        self.setStyleSheet(
            "QWidget#weatherWidget {"
            f"background: {background};"
            f"border: {border};"
            "border-radius: 8px;"
            "}"
        )
        self.update()

    def update_data(self, telemetry: TelemetryData) -> None:
        self.weather = telemetry.weather
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        scale = self._ui_scale()
        margin = 10.0 * scale
        content = QRectF(
            margin,
            margin,
            max(1.0, self.width() - margin * 2),
            max(1.0, self.height() - margin * 2),
        )
        accent = self._condition_color()
        self._draw_header(painter, content, accent, scale)
        forecast_rect = self._forecast_rect(content, scale)
        values_bottom = (
            forecast_rect.top() - 6 * scale
            if forecast_rect is not None
            else content.bottom()
        )
        values_rect = QRectF(
            content.left(),
            content.top(),
            content.width(),
            max(1.0, values_bottom - content.top()),
        )
        self._draw_values(painter, values_rect, scale)
        if self._customization["show_weather_forecast"]:
            self._draw_forecast(painter, content, scale)

    def _draw_header(
        self,
        painter: QPainter,
        content: QRectF,
        accent: QColor,
        scale: float,
    ) -> None:
        icon = QRectF(content.left(), content.top(), 54 * scale, 54 * scale)
        self._draw_weather_icon(painter, icon, accent)
        title_rect = QRectF(
            icon.right() + 10 * scale,
            content.top(),
            content.width() - icon.width() - 10 * scale,
            icon.height(),
        )
        painter.setPen(QColor(self._customization["text_color"]))
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(14, round(18 * scale)))
        painter.setFont(font)
        painter.drawText(
            title_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            CONDITION_LABELS.get(self.weather.condition, "WEATHER"),
        )

    def _draw_values(
        self,
        painter: QPainter,
        content: QRectF,
        scale: float,
    ) -> None:
        metrics = (
            (
                ("AIR", self._format_temp(self.weather.air_temp_c)),
                ("TRACK", self._format_temp(self.weather.track_temp_c)),
            ),
            (
                ("RAIN", self._format_percent(self._rain_value())),
                ("WET", self._format_percent(self.weather.track_wetness_percent)),
            ),
        )
        row_height = min(24 * scale, max(16.0, (content.height() - 66 * scale) / 3.2))
        top = min(
            content.top() + 66 * scale,
            max(content.top(), content.bottom() - row_height * 3.15),
        )
        for row, pair in enumerate(metrics):
            y = top + row * row_height
            self._draw_metric_pair(painter, content, y, row_height, pair, scale)
        wind = self._format_wind()
        if wind:
            y = min(top + row_height * 2.0, content.bottom() - row_height)
            self._draw_wind_metric(painter, content, y, row_height, wind, scale)
        if self.weather.declared_wet:
            badge_top = min(
                top + row_height * 3.0,
                content.bottom() - row_height,
            )
            rect = QRectF(content.left(), badge_top, content.width(), row_height)
            self._draw_badge(painter, rect, "DECLARED WET", scale)

    def _draw_forecast(
        self,
        painter: QPainter,
        content: QRectF,
        scale: float,
    ) -> None:
        samples = self.weather.forecast[:4]
        if not samples:
            return
        forecast_rect = self._forecast_rect(content, scale)
        if forecast_rect is None:
            return
        gap = 5 * scale
        width = (forecast_rect.width() - gap * (len(samples) - 1)) / len(samples)
        for index, sample in enumerate(samples):
            rect = QRectF(
                forecast_rect.left() + index * (width + gap),
                forecast_rect.top(),
                width,
                forecast_rect.height(),
            )
            color = QColor(CONDITION_COLORS.get(sample.condition, "#e6edf3"))
            color.setAlpha(42)
            painter.setPen(QPen(QColor(CONDITION_COLORS.get(sample.condition, "#e6edf3")), 1.0))
            painter.setBrush(color)
            painter.drawRoundedRect(rect, 5 * scale, 5 * scale)
            font = QFont(self.font())
            font.setBold(True)
            font.setPixelSize(max(8, round(10 * scale)))
            painter.setFont(font)
            painter.setPen(QColor(self._customization["text_color"]))
            rain = self._format_percent(sample.rain_chance_percent)
            painter.drawText(
                rect.adjusted(3 * scale, 0, -3 * scale, 0),
                Qt.AlignmentFlag.AlignCenter,
                f"+{sample.offset_minutes}m  {rain}",
            )

    def _forecast_rect(self, content: QRectF, scale: float) -> QRectF | None:
        if (
            not self._customization["show_weather_forecast"]
            or not self.weather.forecast
            or content.height() < 120 * scale
        ):
            return None
        height = min(36 * scale, content.height() * 0.24)
        return QRectF(
            content.left(),
            content.bottom() - height,
            content.width(),
            height,
        )

    def _draw_metric_pair(
        self,
        painter: QPainter,
        content: QRectF,
        y: float,
        height: float,
        pair: tuple[tuple[str, str], tuple[str, str] | None],
        scale: float,
    ) -> None:
        left = QRectF(content.left(), y, content.width() * 0.48, height)
        right = QRectF(
            content.left() + content.width() * 0.50,
            y,
            content.width() * 0.50,
            height,
        )
        self._draw_metric_cell(painter, left, pair[0][0], pair[0][1], scale)
        if pair[1] is not None:
            self._draw_metric_cell(painter, right, pair[1][0], pair[1][1], scale)

    def _draw_metric_cell(
        self,
        painter: QPainter,
        rect: QRectF,
        label: str,
        value: str,
        scale: float,
    ) -> None:
        label_width = min(rect.width() * 0.45, 50 * scale)
        label_rect = QRectF(rect.left(), rect.top(), label_width, rect.height())
        value_rect = QRectF(
            label_rect.right(),
            rect.top(),
            rect.right() - label_rect.right(),
            rect.height(),
        )
        label_font = QFont(self.font())
        label_font.setBold(True)
        label_font.setPixelSize(max(7, round(10 * scale)))
        value_font = QFont(self.font())
        value_font.setBold(True)
        value_font.setPixelSize(max(11, round(18 * scale)))
        while (
            value_font.pixelSize() > max(9, round(12 * scale))
            and QFontMetrics(value_font).horizontalAdvance(value) > value_rect.width()
        ):
            value_font.setPixelSize(value_font.pixelSize() - 1)
        painter.setFont(label_font)
        painter.setPen(QColor(MUTED_TEXT_COLOR))
        painter.drawText(
            label_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            label,
        )
        painter.setFont(value_font)
        painter.setPen(QColor(self._customization["text_color"]))
        painter.drawText(
            value_rect,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            value,
        )

    def _draw_wind_metric(
        self,
        painter: QPainter,
        content: QRectF,
        y: float,
        height: float,
        value: str,
        scale: float,
    ) -> None:
        label_width = min(content.width() * 0.22, 64 * scale)
        label_rect = QRectF(content.left(), y, label_width, height)
        value_rect = QRectF(
            label_rect.right() + 6 * scale,
            y,
            content.right() - label_rect.right() - 6 * scale,
            height,
        )
        label_font = QFont(self.font())
        label_font.setBold(True)
        label_font.setPixelSize(max(7, round(10 * scale)))
        value_font = QFont(self.font())
        value_font.setBold(True)
        value_font.setPixelSize(max(11, round(18 * scale)))
        painter.setFont(label_font)
        painter.setPen(QColor(MUTED_TEXT_COLOR))
        painter.drawText(
            label_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "WIND",
        )
        painter.setFont(value_font)
        painter.setPen(QColor(self._customization["text_color"]))
        painter.drawText(
            value_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            value,
        )

    def _draw_badge(
        self,
        painter: QPainter,
        rect: QRectF,
        text: str,
        scale: float,
    ) -> None:
        color = QColor("#38bdf8")
        color.setAlpha(55)
        painter.setPen(QPen(QColor("#38bdf8"), 1.0))
        painter.setBrush(color)
        painter.drawRoundedRect(rect.adjusted(0, 2 * scale, 0, -2 * scale), 5 * scale, 5 * scale)
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(9, round(11 * scale)))
        painter.setFont(font)
        painter.setPen(QColor(self._customization["text_color"]))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    def _draw_weather_icon(
        self,
        painter: QPainter,
        rect: QRectF,
        accent: QColor,
    ) -> None:
        painter.setPen(QPen(accent, max(2.0, rect.width() * 0.06), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        condition = self.weather.condition
        if condition == "clear":
            painter.drawEllipse(rect.adjusted(rect.width() * 0.22, rect.height() * 0.22, -rect.width() * 0.22, -rect.height() * 0.22))
            center = rect.center()
            radius = rect.width() * 0.42
            for index in range(8):
                angle = math.tau * index / 8
                inner = QPointF(center.x() + math.cos(angle) * radius * 0.72, center.y() + math.sin(angle) * radius * 0.72)
                outer = QPointF(center.x() + math.cos(angle) * radius, center.y() + math.sin(angle) * radius)
                painter.drawLine(inner, outer)
            return

        cloud = QPainterPath()
        cloud.moveTo(rect.left() + rect.width() * 0.20, rect.center().y())
        cloud.cubicTo(rect.left() + rect.width() * 0.24, rect.top() + rect.height() * 0.24, rect.left() + rect.width() * 0.50, rect.top() + rect.height() * 0.28, rect.left() + rect.width() * 0.56, rect.center().y())
        cloud.cubicTo(rect.left() + rect.width() * 0.72, rect.top() + rect.height() * 0.32, rect.left() + rect.width() * 0.86, rect.top() + rect.height() * 0.48, rect.left() + rect.width() * 0.82, rect.top() + rect.height() * 0.65)
        cloud.lineTo(rect.left() + rect.width() * 0.24, rect.top() + rect.height() * 0.65)
        painter.drawPath(cloud)
        if condition in {"light_rain", "heavy_rain", "storm", "wet"}:
            for index in range(3):
                x = rect.left() + rect.width() * (0.34 + index * 0.16)
                painter.drawLine(
                    QPointF(x, rect.top() + rect.height() * 0.74),
                    QPointF(x - rect.width() * 0.07, rect.top() + rect.height() * 0.92),
                )

    def _condition_color(self) -> QColor:
        return QColor(
            CONDITION_COLORS.get(
                self.weather.condition,
                self._customization["weather_accent_color"],
            )
        )

    def _rain_value(self) -> float:
        if math.isfinite(self.weather.precipitation_percent):
            return self.weather.precipitation_percent
        return self.weather.rain_intensity_percent

    @staticmethod
    def _format_temp(value: float) -> str:
        if not math.isfinite(value):
            return "--"
        return f"{round(value):.0f}C"

    @staticmethod
    def _format_percent(value: float) -> str:
        if not math.isfinite(value):
            return "--"
        return f"{round(value):.0f}%"

    def _format_wind(self) -> str:
        speed = self.weather.wind_speed_mps
        if not math.isfinite(speed):
            return ""
        text = f"{speed * 3.6:.0f} km/h"
        if math.isfinite(self.weather.wind_direction_degrees):
            text = f"{self.weather.wind_direction_degrees:.0f}deg {text}"
        return text

    def _ui_scale(self) -> float:
        return max(0.72, min(self.width() / 300.0, self.height() / 190.0))

    def serialize(self) -> dict[str, Any]:
        geometry = self.geometry()
        return {
            "widget_id": self.widget_id,
            "x": geometry.x(),
            "y": geometry.y(),
            "width": geometry.width(),
            "height": geometry.height(),
        }

    def deserialize(self, state: dict[str, Any]) -> None:
        self.setGeometry(
            int(state.get("x", self.x())),
            int(state.get("y", self.y())),
            int(state.get("width", self.width())),
            int(state.get("height", self.height())),
        )
