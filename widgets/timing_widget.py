"""Lap timing telemetry widget."""

from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

from telemetry.models import TelemetryData
from widgets.base_widget import BaseWidget


def format_lap_time(seconds: float) -> str:
    """Format seconds as M:SS.mmm for display."""
    if not math.isfinite(seconds) or seconds <= 0:
        return "--:--.---"

    total_milliseconds = round(seconds * 1000)
    minutes, remainder = divmod(total_milliseconds, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1000)
    return f"{minutes}:{whole_seconds:02d}.{milliseconds:03d}"


class TimingWidget(BaseWidget):
    """Display delta, current, previous, and best lap in a horizontal strip."""

    widget_id = "time_widget"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("timingWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        # Retained as value holders and for compatibility with UI bindings.
        self.delta_value = QLabel("--.---", self)
        self.current_value = QLabel("--:--.---", self)
        self.previous_value = QLabel("--:--.---", self)
        self.best_value = QLabel("--:--.---", self)
        for label in (
            self.delta_value,
            self.current_value,
            self.previous_value,
            self.best_value,
        ):
            label.hide()

        self._last_delta = math.nan
        self._current_sector_times = (0.0, 0.0, 0.0)
        self._completed_sectors = (False, False, False)
        self._personal_best_sector_times = (0.0, 0.0, 0.0)
        self._session_best_sector_times = (0.0, 0.0, 0.0)
        self.apply_customization({})

    def customization_defaults(self) -> dict[str, Any]:
        return {
            **super().customization_defaults(),
            "positive_delta_color": "#f85149",
            "negative_delta_color": "#3fb950",
        }

    def _apply_customization(self) -> None:
        if not hasattr(self, "delta_value"):
            return
        self.setStyleSheet(
            "QWidget#timingWidget {"
            "background: transparent;"
            "border: none;"
            "}"
        )
        self._apply_delta_style(self._last_delta)
        self.update()

    def update_data(self, telemetry: TelemetryData) -> None:
        self.best_value.setText(format_lap_time(telemetry.best_lap_time))
        self.previous_value.setText(format_lap_time(telemetry.previous_lap_time))
        self.current_value.setText(format_lap_time(telemetry.current_lap_time))

        delta = telemetry.previous_lap_delta_to_best
        self._last_delta = delta
        self._current_sector_times = telemetry.current_sector_times
        self._completed_sectors = telemetry.completed_sectors
        self._personal_best_sector_times = telemetry.personal_best_sector_times
        self._session_best_sector_times = telemetry.session_best_sector_times
        self.delta_value.setText(
            "--.---" if not math.isfinite(delta) else f"{delta:+.3f}"
        )
        self._apply_delta_style(delta)
        self.update()

    def _apply_delta_style(self, delta: float) -> None:
        color = self._delta_color(delta)
        self.delta_value.setStyleSheet(
            f"font-size: 14px; font-weight: 700; color: {color.name()};"
        )

    def _delta_color(self, delta: float) -> QColor:
        if not math.isfinite(delta) or abs(delta) < 0.0005:
            return QColor(self._customization["text_color"])
        if delta < 0:
            return QColor(self._customization["negative_delta_color"])
        return QColor(self._customization["positive_delta_color"])

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        circle, band, scale = self._layout_geometry()

        background = QColor(self._customization["background_color"])
        background.setAlpha(
            round(255 * self._customization["background_opacity"] / 100)
        )
        border = QColor("#30363d")
        painter.setPen(
            QPen(border, max(1.0, scale))
            if self._customization["show_border"]
            else Qt.PenStyle.NoPen
        )
        painter.setBrush(background)

        band_path = QPainterPath()
        band_path.addRoundedRect(band, 8 * scale, 8 * scale)
        circle_path = QPainterPath()
        circle_path.addEllipse(circle)
        painter.drawPath(band_path.united(circle_path))

        self._draw_delta_gauge(painter, circle, scale)
        self._draw_lap_values(painter, band, circle, scale)
        self._draw_sectors(painter, band, circle, scale, background)

    def _layout_geometry(self) -> tuple[QRectF, QRectF, float]:
        scale = min(self.width() / 760.0, self.height() / 150.0)
        margin = max(4.0, 8.0 * scale)
        circle_size = min(
            self.height() - margin * 2,
            self.width() * 0.23,
        )
        circle = QRectF(margin, margin, circle_size, circle_size)
        band_height = circle_size * 0.55
        band = QRectF(
            circle.left() + circle_size * 0.77,
            circle.center().y() - band_height / 2,
            self.width() - margin - circle.left() - circle_size * 0.77,
            band_height,
        )
        return circle, band, scale

    def resize_handle_rect(self) -> QRectF:
        circle, band, scale = self._layout_geometry()
        sector_rects = self._sector_rects(band, circle, scale)
        visible_bottom = (
            sector_rects[-1].bottom() if sector_rects else band.bottom()
        )
        handle_size = max(14.0, 20.0 * scale)
        handle_top = band.bottom() - handle_size
        return QRectF(
            band.right() - handle_size,
            handle_top,
            handle_size,
            visible_bottom - handle_top,
        )

    def _sector_rects(
        self,
        band: QRectF,
        circle: QRectF,
        scale: float,
    ) -> tuple[QRectF, QRectF, QRectF]:
        overlap = max(7.0, 10.0 * scale)
        top = band.bottom()
        bottom = self.height() - max(4.0, 8.0 * scale)
        left = circle.right() + max(12.0, 18.0 * scale)
        available_width = max(3.0, band.right() - left)
        width = (available_width + overlap * 2) / 3
        height = max(1.0, bottom - top)
        return tuple(
            QRectF(left + index * (width - overlap), top, width, height)
            for index in range(3)
        )

    def _draw_sectors(
        self,
        painter: QPainter,
        band: QRectF,
        circle: QRectF,
        scale: float,
        neutral_background: QColor,
    ) -> None:
        text_color = QColor(self._customization["text_color"])
        font = QFont(self.font())
        font.setBold(True)
        rects = self._sector_rects(band, circle, scale)
        font.setPixelSize(max(7, round(rects[0].height() * 0.43)))

        for index in reversed(range(3)):
            rect = rects[index]
            slant = min(rect.width() * 0.12, 10.0 * scale)
            polygon = QPolygonF(
                [
                    rect.topLeft(),
                    QPointF(rect.right() - slant, rect.top()),
                    rect.bottomRight(),
                    rect.bottomLeft(),
                ]
            )
            color = neutral_background
            if self._completed_sectors[index]:
                color = self._sector_color(index)
            painter.setPen(
                QPen(QColor("#30363d"), max(1.0, scale))
                if self._customization["show_border"]
                else Qt.PenStyle.NoPen
            )
            painter.setBrush(color)
            painter.drawPolygon(polygon)
            painter.setFont(font)
            painter.setPen(text_color)
            value = (
                _format_sector_time(self._current_sector_times[index])
                if self._current_sector_times[index] > 0
                else "--.---"
            )
            painter.drawText(
                rect.adjusted(5 * scale, 0, -slant - 2 * scale, 0),
                Qt.AlignmentFlag.AlignCenter,
                f"S{index + 1} - {value}",
            )

    def _sector_color(self, index: int) -> QColor:
        value = self._current_sector_times[index]
        session_best = self._session_best_sector_times[index]
        personal_best = self._personal_best_sector_times[index]
        if session_best > 0 and value <= session_best + 0.0005:
            return QColor("#a855f7")
        if personal_best > 0 and value <= personal_best + 0.0005:
            return QColor("#238636")
        return QColor("#da3633")

    def _draw_delta_gauge(
        self,
        painter: QPainter,
        circle: QRectF,
        scale: float,
    ) -> None:
        inset = circle.width() * 0.12
        arc = circle.adjusted(inset, inset, -inset, -inset)
        arc_width = max(3.0, 5.0 * scale)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(
                QColor("#454b45"),
                arc_width,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        painter.drawArc(arc, 35 * 16, 290 * 16)

        if math.isfinite(self._last_delta):
            progress = min(1.0, abs(self._last_delta) / 2.0)
            painter.setPen(
                QPen(
                    self._delta_color(self._last_delta),
                    arc_width,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            painter.drawArc(arc, 35 * 16, round(290 * progress * 16))

        text_color = QColor(self._customization["text_color"])
        muted = QColor(text_color)
        muted.setAlpha(145)
        label_font = QFont(self.font())
        label_font.setBold(True)
        label_font.setPixelSize(max(7, round(circle.height() * 0.075)))
        value_font = QFont(self.font())
        value_font.setBold(True)
        value_font.setPixelSize(max(14, round(circle.height() * 0.22)))

        painter.setFont(label_font)
        painter.setPen(muted)
        painter.drawText(
            circle.adjusted(0, circle.height() * 0.25, 0, 0),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
            "VS BEST",
        )
        painter.setFont(value_font)
        painter.setPen(self._delta_color(self._last_delta))
        painter.drawText(
            circle.adjusted(
                circle.width() * 0.12,
                circle.height() * 0.39,
                -circle.width() * 0.12,
                -circle.height() * 0.23,
            ),
            Qt.AlignmentFlag.AlignCenter,
            self.delta_value.text(),
        )

    def _draw_lap_values(
        self,
        painter: QPainter,
        band: QRectF,
        circle: QRectF,
        scale: float,
    ) -> None:
        left = circle.right() + max(12.0, 18.0 * scale)
        area = QRectF(
            left,
            band.top(),
            max(1.0, band.right() - left),
            band.height(),
        )
        column_width = area.width() / 3
        text_color = QColor(self._customization["text_color"])
        muted = QColor(text_color)
        muted.setAlpha(170)

        value_font = QFont(self.font())
        value_font.setBold(True)
        value_font.setPixelSize(max(12, round(band.height() * 0.31)))
        label_font = QFont(self.font())
        label_font.setBold(True)
        label_font.setPixelSize(max(7, round(band.height() * 0.13)))

        values = (
            ("CURRENT LAP", self.current_value.text()),
            ("PREVIOUS LAP", self.previous_value.text()),
            ("BEST LAP", self.best_value.text()),
        )
        for index, (label, value) in enumerate(values):
            rect = QRectF(
                area.left() + index * column_width,
                area.top(),
                column_width,
                area.height(),
            )
            if index > 0:
                painter.setPen(QPen(QColor(65, 72, 82, 180), max(1.0, scale)))
                painter.drawLine(rect.topLeft(), rect.bottomLeft())
            painter.setFont(value_font)
            painter.setPen(text_color)
            painter.drawText(
                rect.adjusted(8 * scale, 2 * scale, -8 * scale, -band.height() * 0.23),
                Qt.AlignmentFlag.AlignCenter,
                value,
            )
            painter.setFont(label_font)
            painter.setPen(muted)
            painter.drawText(
                rect.adjusted(4 * scale, band.height() * 0.61, -4 * scale, 0),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                label,
            )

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


def _format_sector_time(seconds: float) -> str:
    if not math.isfinite(seconds) or seconds <= 0:
        return "--.---"
    if seconds < 60:
        return f"{seconds:.3f}"
    return format_lap_time(seconds)
