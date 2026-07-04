"""Race-control flag overlay widget."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from telemetry.models import RaceFlagData, TelemetryData
from widgets.base_widget import BaseWidget


ASSET_ROOT = Path(__file__).resolve().parent.parent / "images" / "flags"
FLAG_STYLES = {
    "green": ("green.png", "GREEN FLAG", "#3fb950"),
    "blue": ("azul.png", "BLUE FLAG", "#3b82f6"),
    "yellow": ("amarela.png", "YELLOW FLAG", "#f2c94c"),
    "red": ("vermelha.png", "RED FLAG", "#ff4d57"),
    "chequered": ("quadriculada.png", "CHEQUERED FLAG", "#f5f7fa"),
    "safety_car": ("safetycar.png", "SAFETY CAR", "#f2c94c"),
    "virtual_safety_car": (
        "virtualsafetycar.png",
        "VIRTUAL SAFETY CAR",
        "#f2c94c",
    ),
}


class RaceFlagWidget(BaseWidget):
    """Display the current race-control flag or safety-car state."""

    widget_id = "race_flag_widget"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.flag = RaceFlagData()
        self._pixmaps = {
            kind: QPixmap(str(ASSET_ROOT / filename))
            for kind, (filename, _, _) in FLAG_STYLES.items()
        }
        self.setObjectName("raceFlagWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.apply_customization({})

    def _apply_customization(self) -> None:
        self.setStyleSheet(
            "QWidget#raceFlagWidget { background: transparent; border: none; }"
        )
        self.update()

    def update_data(self, telemetry: TelemetryData) -> None:
        self.flag = telemetry.race_flag
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        style = FLAG_STYLES.get(self.flag.kind)
        if style is None:
            return

        _, label, color_value = style
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        scale = min(self.width() / 430.0, self.height() / 110.0)
        margin = max(3.0, 6.0 * scale)
        image_size = self.height() - margin * 2
        image_rect = QRectF(margin, margin, image_size, image_size)
        pixmap = self._pixmaps[self.flag.kind]
        if not pixmap.isNull():
            painter.drawPixmap(
                image_rect.toRect(),
                pixmap,
                pixmap.rect(),
            )

        gap = max(5.0, 9.0 * scale)
        label_rect = QRectF(
            image_rect.right() + gap,
            margin + image_size * 0.17,
            self.width() - image_rect.right() - gap - margin,
            image_size * 0.66,
        )
        color = QColor(color_value)
        pen_width = max(2.0, 3.0 * scale)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(color, pen_width))
        painter.drawRect(label_rect)

        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(12, round(label_rect.height() * 0.38)))
        painter.setFont(font)
        painter.setPen(color)
        painter.drawText(
            label_rect.adjusted(8 * scale, 0, -8 * scale, 0),
            Qt.AlignmentFlag.AlignCenter,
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
