"""Fuel telemetry widget."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QProgressBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from telemetry.models import TelemetryData
from widgets.base_widget import BaseWidget, background_css, border_css


DEFAULT_FUEL_CAPACITY = 35.0


class FuelWidget(BaseWidget):
    """Display remaining fuel, consumption, and estimated race range."""

    widget_id = "fuel_widget"

    def __init__(
        self,
        parent: QWidget | None = None,
        fuel_capacity: float = DEFAULT_FUEL_CAPACITY,
    ) -> None:
        super().__init__(parent)
        if fuel_capacity <= 0:
            raise ValueError("Fuel capacity must be greater than zero.")

        self.fuel_capacity = fuel_capacity
        self.setObjectName("fuelWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(6)
        root.addStretch(1)

        title = QLabel("FUEL", self)
        title.setStyleSheet("font-size: 12px; font-weight: 700;")
        root.addWidget(title)
        root.addWidget(self.create_separator())

        self.fuel_bar = QProgressBar(self)
        self.fuel_bar.setRange(0, 1000)
        self.fuel_bar.setValue(0)
        self.fuel_bar.setTextVisible(False)
        self.fuel_bar.setFixedHeight(14)
        root.addWidget(self.fuel_bar)

        metrics = QGridLayout()
        metrics.setHorizontalSpacing(18)
        metrics.setVerticalSpacing(3)

        self.remaining_value = self._add_metric(metrics, 0, "REMAINING")
        metrics.addWidget(self.create_separator(), 1, 0, 1, 2)
        self.consumption_value = self._add_metric(metrics, 2, "AVG / LAP")
        metrics.addWidget(self.create_separator(), 3, 0, 1, 2)
        self.laps_value = self._add_metric(metrics, 4, "LAPS LEFT")
        root.addLayout(metrics)
        root.addStretch(1)
        self.apply_customization({})

    def customization_defaults(self) -> dict[str, Any]:
        return {
            **super().customization_defaults(),
            "fuel_bar_color": "#d29922",
        }

    def _apply_customization(self) -> None:
        if not hasattr(self, "fuel_bar"):
            return
        background = background_css(
            self._customization["background_color"],
            self._customization["background_opacity"],
        )
        border = border_css(self._customization["show_border"])
        text_color = self._customization["text_color"]
        self.setStyleSheet(
            "QWidget#fuelWidget {"
            f"background: {background};"
            f"border: {border};"
            "}"
            "QLabel {"
            "border: none;"
            "background: transparent;"
            f"color: {text_color};"
            "}"
            + self.separator_css()
        )
        self.fuel_bar.setStyleSheet(
            "QProgressBar {"
            "background: #30363d;"
            "border: none;"
            "}"
            "QProgressBar::chunk {"
            f"background: {self._customization['fuel_bar_color']};"
            "}"
        )

    def update_data(self, telemetry: TelemetryData) -> None:
        fuel_remaining = max(0.0, telemetry.fuel_remaining)
        fuel_per_lap = max(0.0, telemetry.fuel_per_lap)

        estimated_laps = telemetry.estimated_laps
        if estimated_laps <= 0 and fuel_per_lap > 0:
            estimated_laps = fuel_remaining / fuel_per_lap
        estimated_laps = max(0.0, estimated_laps)

        fuel_capacity = max(0.0, telemetry.fuel_capacity)
        if fuel_capacity <= 0:
            fuel_capacity = self.fuel_capacity
        fuel_ratio = min(1.0, fuel_remaining / fuel_capacity)
        fuel_unit = telemetry.fuel_unit.strip() or "kg"
        self.fuel_bar.setValue(round(fuel_ratio * self.fuel_bar.maximum()))
        self.remaining_value.setText(f"{fuel_remaining:.1f} {fuel_unit}")
        self.consumption_value.setText(f"{fuel_per_lap:.2f} {fuel_unit}")
        self.laps_value.setText(f"{estimated_laps:.1f}")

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

    def _add_metric(
        self,
        layout: QGridLayout,
        row: int,
        label_text: str,
    ) -> QLabel:
        label = QLabel(label_text, self)
        label.setStyleSheet("font-size: 10px;")

        value = QLabel("--", self)
        value.setAlignment(Qt.AlignmentFlag.AlignRight)
        value.setStyleSheet("font-size: 14px; font-weight: 700;")

        layout.addWidget(label, row, 0)
        layout.addWidget(value, row, 1)
        return value
