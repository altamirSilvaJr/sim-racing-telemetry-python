"""Energy recovery system overlay widget."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from telemetry.models import TelemetryData
from widgets.base_widget import BaseWidget, background_css, border_css


class ErsWidget(BaseWidget):
    """Display ERS charge level and deployment mode."""

    widget_id = "ers_widget"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.charge_percent = 0.0
        self.mode = "OFF"
        self._blink_visible = True

        self.setObjectName("ersWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self._blink_timer = QTimer(self)
        self._blink_timer.setInterval(350)
        self._blink_timer.timeout.connect(self._toggle_blink)
        self.apply_customization({})

    def _apply_customization(self) -> None:
        background = background_css(
            self._customization["background_color"],
            self._customization["background_opacity"],
        )
        border = border_css(self._customization["show_border"])
        self.setStyleSheet(
            "QWidget#ersWidget {"
            f"background: {background};"
            f"border: {border};"
            "border-radius: 8px;"
            "}"
        )
        self.update()

    def update_data(self, telemetry: TelemetryData) -> None:
        self.charge_percent = min(
            100.0,
            max(0.0, float(telemetry.ers_charge_percent)),
        )
        self.mode = telemetry.ers_mode or "OFF"
        if self.charge_percent <= 0:
            if not self._blink_timer.isActive():
                self._blink_visible = True
                self._blink_timer.start()
        elif self._blink_timer.isActive():
            self._blink_timer.stop()
            self._blink_visible = True
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        scale = min(self.width() / 150.0, self.height() / 300.0)
        margin = max(8.0, 14.0 * scale)
        mode_height = max(24.0, 42.0 * scale)
        battery_area = QRectF(
            margin,
            margin,
            self.width() - margin * 2,
            self.height() - margin * 2 - mode_height,
        )
        battery_width = min(battery_area.width() * 0.72, 92.0 * scale)
        battery_height = battery_area.height() * 0.84
        battery = QRectF(
            battery_area.center().x() - battery_width / 2,
            battery_area.center().y() - battery_height / 2 + 4.0 * scale,
            battery_width,
            battery_height,
        )
        self._draw_battery(painter, battery, scale)
        self._draw_mode(
            painter,
            QRectF(
                margin,
                self.height() - margin - mode_height,
                self.width() - margin * 2,
                mode_height,
            ),
            scale,
        )

    def _draw_battery(
        self,
        painter: QPainter,
        battery: QRectF,
        scale: float,
    ) -> None:
        bar_count = self._active_bar_count()
        state_color = self._charge_color(bar_count)
        outline = QColor(state_color)
        if self.charge_percent <= 0 and not self._blink_visible:
            outline.setAlpha(45)
        line_width = max(4.0, 7.0 * scale)
        terminal_width = battery.width() * 0.42
        terminal_height = max(6.0, 10.0 * scale)
        terminal = QRectF(
            battery.center().x() - terminal_width / 2,
            battery.top() - terminal_height,
            terminal_width,
            terminal_height + line_width / 2,
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(
                outline,
                line_width,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.drawRoundedRect(
            battery,
            max(5.0, 9.0 * scale),
            max(5.0, 9.0 * scale),
        )
        painter.drawRoundedRect(
            terminal,
            max(2.0, 4.0 * scale),
            max(2.0, 4.0 * scale),
        )

        inner = battery.adjusted(
            line_width * 1.35,
            line_width * 1.65,
            -line_width * 1.35,
            -line_width * 1.65,
        )
        text_height = inner.height() * 0.28
        bars_area = QRectF(
            inner.left(),
            inner.top(),
            inner.width(),
            inner.height() - text_height,
        )
        gap = max(5.0, 8.0 * scale)
        bar_height = (bars_area.height() - gap * 2) / 3
        for index in range(3):
            rect = QRectF(
                bars_area.left(),
                bars_area.bottom() - (index + 1) * bar_height - index * gap,
                bars_area.width(),
                bar_height,
            )
            color = state_color if index < bar_count else QColor("#30363d")
            if self.charge_percent <= 0 and not self._blink_visible:
                color.setAlpha(35)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(rect, 3.0 * scale, 3.0 * scale)

        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(13, round(text_height * 0.55)))
        painter.setFont(font)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(
            QRectF(
                inner.left(),
                inner.bottom() - text_height,
                inner.width(),
                text_height,
            ),
            Qt.AlignmentFlag.AlignCenter,
            f"{round(self.charge_percent)}%",
        )

    def _draw_mode(
        self,
        painter: QPainter,
        rect: QRectF,
        scale: float,
    ) -> None:
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(9, round(rect.height() * 0.32)))
        painter.setFont(font)
        painter.setPen(QColor(self._customization["text_color"]))
        painter.drawText(
            rect,
            Qt.AlignmentFlag.AlignCenter,
            self.mode,
        )

    def _active_bar_count(self) -> int:
        if self.charge_percent <= 0:
            return 0
        if self.charge_percent <= 33.333:
            return 1
        if self.charge_percent <= 66.666:
            return 2
        return 3

    @staticmethod
    def _charge_color(bar_count: int) -> QColor:
        if bar_count <= 1:
            return QColor("#ff4d57")
        if bar_count == 2:
            return QColor("#f2c94c")
        return QColor("#20d98b")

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
