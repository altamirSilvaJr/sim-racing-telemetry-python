"""DRS state overlay widget."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from telemetry.models import TelemetryData
from widgets.base_widget import BaseWidget


DRS_STATE_COLORS = {
    "unavailable": QColor("#5f6772"),
    "available": QColor("#20d98b"),
    "active": QColor("#f2c94c"),
}


class DrsWidget(BaseWidget):
    """Display whether DRS is unavailable, available, or active."""

    widget_id = "drs_widget"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = "unavailable"
        self.setObjectName("drsWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.apply_customization({})

    def _apply_customization(self) -> None:
        self.setStyleSheet(
            "QWidget#drsWidget {"
            "background: transparent;"
            "border: none;"
            "}"
        )
        self.update()

    def update_data(self, telemetry: TelemetryData) -> None:
        state = telemetry.drs.state
        self.state = state if state in DRS_STATE_COLORS else "unavailable"
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        margin = max(8.0, min(self.width(), self.height()) * 0.11)
        diameter = max(0.0, min(self.width(), self.height()) - margin * 2)
        circle = QRectF(
            (self.width() - diameter) / 2,
            (self.height() - diameter) / 2,
            diameter,
            diameter,
        )
        color = QColor(DRS_STATE_COLORS[self.state])

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(
                color,
                max(4.0, diameter * 0.07),
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        painter.drawEllipse(circle)

        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(16, round(diameter * 0.32)))
        painter.setFont(font)
        painter.setPen(color)
        painter.drawText(circle, Qt.AlignmentFlag.AlignCenter, "DRS")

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
