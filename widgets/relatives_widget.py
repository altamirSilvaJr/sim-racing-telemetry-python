"""Track-relative driver widget."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

from telemetry.models import RelativeEntry, RelativesData, TelemetryData
from widgets.base_widget import BaseWidget, background_css, border_css
from widgets.standings_widget import _abbreviate_driver_name


DEFAULT_WIDTH = 260.0
DEFAULT_HEIGHT = 260.0
DEFAULT_TABLE_FONT_SIZE = 17


class RelativesWidget(BaseWidget):
    """Display the nearest cars ahead of and behind the player."""

    widget_id = "relatives_widget"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.relatives = RelativesData()
        self.session_name = ""
        self.setObjectName("relativesWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.apply_customization({})

    def customization_defaults(self) -> dict[str, Any]:
        return {
            **super().customization_defaults(),
            "lap_behind_color": "#287ea8",
            "lap_ahead_color": "#a83d48",
            "row_even_color": "#1b2027",
            "row_odd_color": "#202733",
            "player_row_color": "#19586e",
            "row_separator_color": "#3e454f",
            "position_background_color": "#f5f7fa",
            "position_text_color": "#111318",
            "driver_text_color": "#e6edf3",
            "gap_text_color": "#e6edf3",
            "header_text_color": "#e6edf3",
            "relative_rows_ahead": 3,
            "relative_rows_behind": 3,
            "relative_row_height": 34,
            "relative_position_width": 44,
            "relative_header_font_size": 19,
            "relative_position_font_size": 17,
            "relative_driver_font_size": 17,
            "relative_gap_font_size": 17,
            "relative_gap_width": 56,
        }

    def apply_customization(self, customization: dict[str, Any]) -> None:
        super().apply_customization(customization)
        for key in ("relative_rows_ahead", "relative_rows_behind"):
            self._customization[key] = min(
                5,
                max(1, int(self._customization[key])),
            )
        for key, minimum, maximum in (
            ("relative_row_height", 18, 80),
            ("relative_position_width", 24, 120),
            ("relative_header_font_size", 8, 48),
            ("relative_position_font_size", 8, 48),
            ("relative_driver_font_size", 8, 48),
            ("relative_gap_font_size", 8, 48),
            ("relative_gap_width", 36, 160),
        ):
            self._customization[key] = min(
                maximum,
                max(minimum, int(self._customization[key])),
            )
        self.update()

    def _apply_customization(self) -> None:
        background = background_css(
            self._customization["background_color"],
            self._customization["background_opacity"],
        )
        border = border_css(self._customization["show_border"])
        self.setStyleSheet(
            "QWidget#relativesWidget {"
            f"background: {background};"
            f"border: {border};"
            "}"
        )
        self.update()

    def update_data(self, telemetry: TelemetryData) -> None:
        self.relatives = telemetry.relatives
        self.session_name = telemetry.standings.session_name
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        scale = self._ui_scale()
        margin = 10.0 * scale
        header_height = 38.0 * scale
        header_rect = QRectF(
            margin,
            margin,
            self.width() - margin * 2,
            header_height,
        )
        self._draw_header(painter, header_rect)

        entries = self._visible_entries()
        table_top = header_rect.bottom() + 4.0 * scale
        available_height = self.height() - table_top - margin
        row_height = min(
            max(1.0, available_height / max(1, len(entries))),
            max(1.0, self._customization["relative_row_height"] * scale),
        )
        for row_index, entry in enumerate(entries):
            self._draw_entry(
                painter,
                QRectF(
                    margin,
                    table_top + row_index * row_height,
                    self.width() - margin * 2,
                    row_height,
                ),
                entry,
                row_index,
            )

    def _draw_header(self, painter: QPainter, rect: QRectF) -> None:
        font = self._table_font("header", bold=True)
        painter.setFont(font)
        painter.setPen(QColor(self._customization["header_text_color"]))
        painter.drawText(
            rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "RELATIVES",
        )
        header_font = QFont(font)
        header_font.setPixelSize(max(8, round(font.pixelSize() * 0.8)))
        painter.setFont(header_font)
        painter.drawText(
            rect,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            "GAP",
        )

    def _draw_entry(
        self,
        painter: QPainter,
        rect: QRectF,
        entry: RelativeEntry,
        row_index: int,
    ) -> None:
        background = self._entry_background(entry, row_index)
        painter.fillRect(rect, background)
        painter.setPen(QColor(self._customization["row_separator_color"]))
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())

        scale = self._ui_scale()
        position_width = max(
            self._customization["relative_position_width"] * scale,
            rect.height(),
        )
        self._draw_position_marker(
            painter,
            QRectF(rect.left(), rect.top(), position_width, rect.height()),
            entry.position,
        )

        driver_font = self._table_font("driver", bold=True)
        gap_font = self._table_font("gap", bold=True)
        metrics = QFontMetrics(gap_font)
        distance_text = _format_relative_time(entry.time_to_player)
        distance_width = max(
            self._customization["relative_gap_width"] * scale,
            float(metrics.horizontalAdvance(distance_text) + 8.0 * scale),
        )
        name_rect = QRectF(
            rect.left() + position_width + 5.0 * scale,
            rect.top(),
            rect.width() - position_width - distance_width - 10.0 * scale,
            rect.height(),
        )
        name_metrics = QFontMetrics(driver_font)
        name = name_metrics.elidedText(
            _abbreviate_driver_name(entry.driver_name),
            Qt.TextElideMode.ElideRight,
            max(1, round(name_rect.width())),
        )
        painter.setFont(driver_font)
        painter.setPen(QColor(self._customization["driver_text_color"]))
        painter.drawText(
            name_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            name,
        )
        painter.setFont(gap_font)
        painter.setPen(QColor(self._customization["gap_text_color"]))
        painter.drawText(
            QRectF(
                rect.right() - distance_width - 5.0 * scale,
                rect.top(),
                distance_width,
                rect.height(),
            ),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            distance_text,
        )

    def _draw_position_marker(
        self,
        painter: QPainter,
        rect: QRectF,
        position: int,
    ) -> None:
        scale = self._ui_scale()
        inset = 3.0 * scale
        marker = rect.adjusted(inset, inset, -inset, -inset)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self._customization["position_background_color"]))
        painter.drawRect(marker)
        painter.setFont(self._table_font("position", bold=True))
        painter.setPen(QColor(self._customization["position_text_color"]))
        painter.drawText(
            marker,
            Qt.AlignmentFlag.AlignCenter,
            str(position),
        )

    def _table_font(self, role: str = "driver", *, bold: bool = False) -> QFont:
        size_key = {
            "header": "relative_header_font_size",
            "position": "relative_position_font_size",
            "driver": "relative_driver_font_size",
            "gap": "relative_gap_font_size",
        }.get(role, "relative_driver_font_size")
        font = QFont(self.font())
        font.setPixelSize(
            max(8, round(self._customization[size_key] * self._ui_scale()))
        )
        font.setBold(bold)
        return font

    def _entry_background(self, entry: RelativeEntry, row_index: int) -> QColor:
        if entry.is_player:
            return QColor(self._customization["player_row_color"])
        if self._is_race_session():
            if entry.lap_difference < 0:
                return QColor(self._customization["lap_behind_color"])
            if entry.lap_difference > 0:
                return QColor(self._customization["lap_ahead_color"])
        return QColor(
            self._customization[
                "row_even_color" if row_index % 2 == 0 else "row_odd_color"
            ]
        )

    def _is_race_session(self) -> bool:
        return self.session_name.upper() == "RACE"

    def _ui_scale(self) -> float:
        return max(
            0.45,
            min(
                self.width() / DEFAULT_WIDTH,
                self.height() / DEFAULT_HEIGHT,
            ),
        )

    def _visible_entries(self) -> list[RelativeEntry]:
        entries = list(self.relatives.entries)
        player = next((entry for entry in entries if entry.is_player), None)
        if player is None:
            return []

        ahead = sorted(
            (
                entry
                for entry in entries
                if not entry.is_player and entry.distance_to_player > 0
            ),
            key=lambda entry: entry.distance_to_player,
        )[: self._customization["relative_rows_ahead"]]
        behind = sorted(
            (
                entry
                for entry in entries
                if not entry.is_player and entry.distance_to_player < 0
            ),
            key=lambda entry: entry.distance_to_player,
            reverse=True,
        )[: self._customization["relative_rows_behind"]]
        return [
            *sorted(ahead, key=lambda entry: entry.distance_to_player, reverse=True),
            player,
            *behind,
        ]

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


def _format_relative_time(seconds: float) -> str:
    if abs(seconds) < 0.0005:
        return "0.000"
    sign = "+" if seconds > 0 else "-"
    absolute = abs(seconds)
    if absolute < 60:
        return f"{seconds:+.3f}"
    minutes, remainder = divmod(absolute, 60)
    return f"{sign}{int(minutes)}:{remainder:06.3f}"
