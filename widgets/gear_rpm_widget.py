"""Gear, RPM, speed, and shift-warning telemetry widget."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from telemetry.models import TelemetryData
from widgets.base_widget import BaseWidget, background_css, border_css


LED_COUNT = 12
SHIFT_WARNING_THRESHOLD = 95
ARC_START_ANGLE = -60
ARC_SPAN_ANGLE = -300


class GearRpmWidget(BaseWidget):
    """Display gear, speed, RPM, and the game's rev-light warning."""

    widget_id = "gear_rpm_widget"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.speed_kph = 0
        self.gear = 0
        self.suggested_gear = 0
        self.engine_rpm = 0
        self.rpm_warning_percent = 0
        self._blink_visible = True

        self.setObjectName("gearRpmWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self._blink_timer = QTimer(self)
        self._blink_timer.setInterval(180)
        self._blink_timer.timeout.connect(self._toggle_blink)
        self.apply_customization({})

    def customization_defaults(self) -> dict[str, Any]:
        return {
            **super().customization_defaults(),
            "rpm_low_color": "#20d98b",
            "rpm_mid_color": "#f2c94c",
            "rpm_high_color": "#ff4d57",
        }

    def _apply_customization(self) -> None:
        background = background_css(
            self._customization["background_color"],
            self._customization["background_opacity"],
        )
        border = border_css(self._customization["show_border"])
        self.setStyleSheet(
            "QWidget#gearRpmWidget {"
            f"background: {background};"
            f"border: {border};"
            "border-radius: 16px;"
            "}"
        )
        self.update()

    def update_data(self, telemetry: TelemetryData) -> None:
        self.speed_kph = max(0, int(telemetry.speed_kph))
        self.gear = int(telemetry.gear)
        self.suggested_gear = min(8, max(0, int(telemetry.suggested_gear)))
        self.engine_rpm = max(0, int(telemetry.engine_rpm))
        self.rpm_warning_percent = min(
            100,
            max(0, int(telemetry.rpm_warning_percent)),
        )

        warning_active = self.rpm_warning_percent >= SHIFT_WARNING_THRESHOLD
        if warning_active and not self._blink_timer.isActive():
            self._blink_visible = True
            self._blink_timer.start()
        elif not warning_active and self._blink_timer.isActive():
            self._blink_timer.stop()
            self._blink_visible = True
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        width = self.width()
        height = self.height()
        margin = max(8.0, height * 0.07)
        circle_size = min(height - 2 * margin, width * 0.31)
        circle = QRectF(margin, margin, circle_size, circle_size)
        arc_width = max(4.0, circle_size * 0.065)

        self._draw_gear_arc(painter, circle, arc_width)
        self._draw_gear(painter, circle)
        self._draw_suggested_gear(painter, circle, arc_width)

        content_left = circle.right() + max(12.0, width * 0.025)
        content_right = width - margin
        self._draw_leds(
            painter,
            QRectF(
                content_left,
                margin,
                max(1.0, content_right - content_left),
                max(8.0, height * 0.19),
            ),
        )
        self._draw_values(
            painter,
            QRectF(
                content_left,
                margin + height * 0.22,
                max(1.0, content_right - content_left),
                max(1.0, height - margin * 2 - height * 0.22),
            ),
        )

    def _draw_gear_arc(
        self,
        painter: QPainter,
        circle: QRectF,
        arc_width: float,
    ) -> None:
        arc_rect = circle.adjusted(
            arc_width / 2,
            arc_width / 2,
            -arc_width / 2,
            -arc_width / 2,
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(
                QColor("#30363d"),
                arc_width,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        painter.drawArc(
            arc_rect,
            ARC_START_ANGLE * 16,
            ARC_SPAN_ANGLE * 16,
        )

        progress = self.rpm_warning_percent / 100.0
        if progress <= 0:
            return
        color = self._rpm_color(progress)
        if (
            self.rpm_warning_percent >= SHIFT_WARNING_THRESHOLD
            and not self._blink_visible
        ):
            color.setAlpha(45)
        span = round(ARC_SPAN_ANGLE * progress * 16)
        self._draw_neon_arc(
            painter,
            arc_rect,
            color,
            arc_width,
            span,
        )

    def _draw_gear(self, painter: QPainter, circle: QRectF) -> None:
        text = "R" if self.gear < 0 else "N" if self.gear == 0 else str(self.gear)
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(20, round(circle.height() * 0.48)))
        painter.setFont(font)
        painter.setPen(QColor(self._customization["text_color"]))
        painter.drawText(circle, Qt.AlignmentFlag.AlignCenter, text)

    def _draw_suggested_gear(
        self,
        painter: QPainter,
        circle: QRectF,
        arc_width: float,
    ) -> None:
        if not 1 <= self.suggested_gear <= 8:
            return
        if self.suggested_gear == self.gear:
            return

        increasing = self.suggested_gear > self.gear
        color = QColor("#20d98b" if increasing else "#ff4d57")
        badge = self._suggested_gear_badge_rect(circle)
        diameter = badge.width()

        glow = QColor(color)
        glow.setAlpha(70)
        expansion = max(3.0, arc_width * 0.8)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(
            badge.adjusted(-expansion, -expansion, expansion, expansion)
        )
        painter.setBrush(color)
        painter.drawEllipse(badge)

        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(10, round(diameter * 0.55)))
        painter.setFont(font)
        painter.setPen(QColor("#111318"))
        painter.drawText(
            badge,
            Qt.AlignmentFlag.AlignCenter,
            str(self.suggested_gear),
        )

    def _suggested_gear_badge_rect(self, circle: QRectF) -> QRectF:
        diameter = max(18.0, circle.width() * 0.23)
        vertical_offset = 20.0 * (circle.width() / 130.0)
        return QRectF(
            circle.right() - diameter * 0.92,
            circle.bottom() - diameter - vertical_offset,
            diameter,
            diameter,
        )

    def _draw_leds(self, painter: QPainter, area: QRectF) -> None:
        diameter = min(area.height() * 0.58, area.width() / (LED_COUNT * 1.45))
        gap = (area.width() - diameter * LED_COUNT) / max(1, LED_COUNT - 1)
        lit_indices = self._lit_led_indices()
        warning_hidden = (
            self.rpm_warning_percent >= SHIFT_WARNING_THRESHOLD
            and not self._blink_visible
        )

        y = area.center().y() - diameter / 2
        for index in range(LED_COUNT):
            x = area.left() + index * (diameter + gap)
            if index in lit_indices and not warning_hidden:
                color = self._led_color(index)
                self._draw_neon_led(
                    painter,
                    QRectF(x, y, diameter, diameter),
                    color,
                )
            else:
                color = QColor("#30363d")
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(color)
                painter.drawEllipse(QRectF(x, y, diameter, diameter))

    def _draw_neon_arc(
        self,
        painter: QPainter,
        rect: QRectF,
        color: QColor,
        arc_width: float,
        span: int,
    ) -> None:
        for width_factor, alpha in ((3.1, 24), (2.0, 58), (1.35, 105)):
            glow = QColor(color)
            glow.setAlpha(min(color.alpha(), alpha))
            painter.setPen(
                QPen(
                    glow,
                    arc_width * width_factor,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            painter.drawArc(rect, ARC_START_ANGLE * 16, span)

        painter.setPen(
            QPen(
                color,
                arc_width,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        painter.drawArc(rect, ARC_START_ANGLE * 16, span)

    def _draw_neon_led(
        self,
        painter: QPainter,
        rect: QRectF,
        color: QColor,
    ) -> None:
        for expansion, alpha in (
            (rect.width() * 0.65, 28),
            (rect.width() * 0.38, 62),
            (rect.width() * 0.18, 115),
        ):
            glow = QColor(color)
            glow.setAlpha(alpha)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(
                rect.adjusted(
                    -expansion,
                    -expansion,
                    expansion,
                    expansion,
                )
            )

        painter.setBrush(color)
        painter.drawEllipse(rect)
        core = QColor(color).lighter(145)
        core.setAlpha(220)
        core_size = rect.width() * 0.34
        painter.setBrush(core)
        painter.drawEllipse(
            QRectF(
                rect.center().x() - core_size / 2,
                rect.center().y() - core_size / 2,
                core_size,
                core_size,
            )
        )

    def _lit_led_indices(self) -> set[int]:
        pair_count = LED_COUNT // 2
        lit_pair_count = round(
            self.rpm_warning_percent / 100 * pair_count
        )
        lit_indices: set[int] = set()
        for index in range(lit_pair_count):
            lit_indices.add(index)
            lit_indices.add(LED_COUNT - 1 - index)
        return lit_indices

    def _draw_values(self, painter: QPainter, area: QRectF) -> None:
        column_width = area.width() / 2
        label_height = area.height() * 0.34
        value_height = area.height() - label_height
        text_color = QColor(self._customization["text_color"])
        muted = QColor(text_color)
        muted.setAlpha(155)

        label_font = QFont(self.font())
        label_font.setBold(True)
        label_font.setPixelSize(max(9, round(area.height() * 0.17)))
        value_font = QFont(self.font())
        value_font.setBold(True)
        value_font.setPixelSize(max(18, round(area.height() * 0.38)))

        for index, (label, value) in enumerate(
            (("KM/H", str(self.speed_kph)), ("RPM", str(self.engine_rpm)))
        ):
            left = area.left() + index * column_width
            label_rect = QRectF(left, area.top(), column_width, label_height)
            value_rect = QRectF(
                left,
                area.top() + label_height,
                column_width,
                value_height,
            )
            painter.setFont(label_font)
            painter.setPen(muted)
            painter.drawText(
                label_rect,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom,
                label,
            )
            painter.setFont(value_font)
            painter.setPen(text_color)
            painter.drawText(
                value_rect,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                value,
            )

    def _rpm_color(self, progress: float) -> QColor:
        if progress < 0.7:
            return QColor(self._customization["rpm_low_color"])
        if progress < 0.9:
            return QColor(self._customization["rpm_mid_color"])
        return QColor(self._customization["rpm_high_color"])

    def _led_color(self, index: int) -> QColor:
        distance_from_edge = min(index, LED_COUNT - 1 - index)
        if distance_from_edge < 2:
            key = "rpm_low_color"
        elif distance_from_edge < 4:
            key = "rpm_mid_color"
        else:
            key = "rpm_high_color"
        return QColor(self._customization[key])

    def _toggle_blink(self) -> None:
        self._blink_visible = not self._blink_visible
        self.update()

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
