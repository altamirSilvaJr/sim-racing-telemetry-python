"""Base class for all telemetry widgets."""

from __future__ import annotations

from typing import Any

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFrame, QWidget

from telemetry.models import TelemetryData


class BaseWidget(QWidget):
    """Simulator-agnostic contract implemented by every telemetry widget."""

    widget_id: str = ""
    common_customization_defaults = {
        "background_color": "#161b22",
        "background_opacity": 100,
        "text_color": "#f0f6fc",
        "show_border": True,
    }

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._customization = self.customization_defaults()
        self._separators: list[QFrame] = []

    def customization_defaults(self) -> dict[str, Any]:
        return dict(self.common_customization_defaults)

    def customization(self) -> dict[str, Any]:
        return dict(self._customization)

    def apply_customization(self, customization: dict[str, Any]) -> None:
        values = self.customization_defaults()
        values.update(
            {
                key: value
                for key, value in customization.items()
                if key in values
            }
        )
        values["background_opacity"] = min(
            100,
            max(0, int(values["background_opacity"])),
        )
        values["show_border"] = bool(values["show_border"])
        defaults = self.customization_defaults()
        for key, value in tuple(values.items()):
            if key.endswith("_color") and not QColor(str(value)).isValid():
                values[key] = defaults[key]
        self._customization = values
        self._apply_customization()

    def _apply_customization(self) -> None:
        raise NotImplementedError

    def create_separator(self) -> QFrame:
        separator = QFrame(self)
        separator.setObjectName("widgetSeparator")
        separator.setFrameShape(QFrame.Shape.NoFrame)
        separator.setFixedHeight(1)
        self._separators.append(separator)
        return separator

    def separator_css(self) -> str:
        background = QColor(self._customization["background_color"])
        separator = background.lighter(135)
        return (
            "QFrame#widgetSeparator {"
            f"background: rgba({separator.red()}, {separator.green()}, "
            f"{separator.blue()}, 150);"
            "border: none;"
            "}"
        )

    def update_data(self, telemetry: TelemetryData) -> None:
        """Update the widget with a normalized telemetry snapshot."""
        raise NotImplementedError

    def serialize(self) -> dict[str, Any]:
        """Return the widget state needed for layout persistence."""
        raise NotImplementedError

    def deserialize(self, state: dict[str, Any]) -> None:
        """Restore the widget state from persisted layout data."""
        raise NotImplementedError


def background_css(color_value: str, opacity: int) -> str:
    color = QColor(color_value)
    alpha = round(255 * opacity / 100)
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {alpha})"


def border_css(show_border: bool) -> str:
    return "1px solid #30363d" if show_border else "none"
