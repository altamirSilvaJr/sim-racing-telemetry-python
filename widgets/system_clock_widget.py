"""System clock overlay widget."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from telemetry.models import TelemetryData
from widgets.base_widget import BaseWidget


class SystemClockWidget(BaseWidget):
    """Display the local system time in a capsule-shaped panel."""

    widget_id = "system_clock_widget"

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        now_provider: Callable[[], datetime] | None = None,
    ) -> None:
        super().__init__(parent)
        self._now_provider = now_provider or datetime.now
        self.time_text = ""

        self.setObjectName("systemClockWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        self._timer = QTimer(self)
        self._timer.setInterval(1_000)
        self._timer.timeout.connect(self._refresh_time)
        self._refresh_time()
        self._timer.start()
        self.apply_customization({})

    def _apply_customization(self) -> None:
        self.setStyleSheet(
            "QWidget#systemClockWidget {"
            "background: transparent;"
            "border: none;"
            "}"
        )
        self.update()

    def _refresh_time(self) -> None:
        self.time_text = self._now_provider().strftime("%H:%M:%S")
        self.update()

    def update_data(self, telemetry: TelemetryData) -> None:
        pass

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        scale = min(self.width() / 240.0, self.height() / 72.0)
        border_width = max(1.0, 1.5 * scale)
        margin = border_width / 2 + 1.0
        capsule = QRectF(
            margin,
            margin,
            max(1.0, self.width() - margin * 2),
            max(1.0, self.height() - margin * 2),
        )

        background = QColor(self._customization["background_color"])
        background.setAlpha(
            round(255 * self._customization["background_opacity"] / 100)
        )
        painter.setBrush(background)
        painter.setPen(
            QPen(QColor("#30363d"), border_width)
            if self._customization["show_border"]
            else Qt.PenStyle.NoPen
        )
        radius = capsule.height() / 2
        painter.drawRoundedRect(capsule, radius, radius)

        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(14, round(capsule.height() * 0.46)))
        painter.setFont(font)
        painter.setPen(QColor(self._customization["text_color"]))
        painter.drawText(
            capsule.adjusted(radius * 0.35, 0, -radius * 0.35, 0),
            Qt.AlignmentFlag.AlignCenter,
            self.time_text,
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
