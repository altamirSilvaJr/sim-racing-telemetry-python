"""Lap comparison telemetry widget."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from telemetry.models import TelemetryData
from widgets.base_widget import BaseWidget
from widgets.timing_widget import format_lap_time


DEFAULT_WIDTH = 520
DEFAULT_HEIGHT = 240
HEADER_BACKGROUND = "#20252c"
ROW_EVEN_BACKGROUND = "#10151c"
ROW_ODD_BACKGROUND = "#151b23"
FOOTER_BACKGROUND = "#20252c"
PLAYER_BEST_COLOR = "#c05cff"
ROW_SEPARATOR_COLOR = "#303844"
MUTED_TEXT_COLOR = "#a8b3c2"
LAP_COLUMNS = ("lap", "sector_1", "sector_2", "sector_3", "lap_time")


@dataclass(frozen=True, slots=True)
class LapComparisonEntry:
    lap: int
    sector_1: float
    sector_2: float
    sector_3: float
    lap_time: float

    @property
    def sectors(self) -> tuple[float, float, float]:
        return (self.sector_1, self.sector_2, self.sector_3)


class LapsComparisonWidget(BaseWidget):
    """Display completed player laps and the player's ideal lap."""

    widget_id = "laps_comparison_widget"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._entries: list[LapComparisonEntry] = []
        self._recorded_laps: set[int] = set()
        self._session_key: tuple[str, str, int, str] | None = None
        self.setObjectName("lapsComparisonWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.apply_customization({})

    def customization_defaults(self) -> dict[str, Any]:
        return {
            **super().customization_defaults(),
            "best_value_color": PLAYER_BEST_COLOR,
            "visible_laps": 5,
        }

    def apply_customization(self, customization: dict[str, Any]) -> None:
        super().apply_customization(customization)
        self._customization["visible_laps"] = min(
            10,
            max(3, int(self._customization["visible_laps"])),
        )
        self._sync_dynamic_height()
        self.update()

    def _apply_customization(self) -> None:
        self.setStyleSheet(
            "QWidget#lapsComparisonWidget {"
            "background: transparent;"
            "border: none;"
            "}"
        )
        self.update()

    def update_data(self, telemetry: TelemetryData) -> None:
        session_key = self._telemetry_session_key(telemetry)
        if session_key != self._session_key:
            self._session_key = session_key
            self._entries.clear()
            self._recorded_laps.clear()

        self._capture_completed_lap(telemetry)
        self._sync_dynamic_height()
        self.update()

    def _capture_completed_lap(self, telemetry: TelemetryData) -> None:
        lap_number = self._completed_lap_number(telemetry)
        if lap_number <= 0 or lap_number in self._recorded_laps:
            return
        if telemetry.previous_lap_time <= 0:
            return
        if not all(telemetry.completed_sectors):
            return
        lap_time = telemetry.previous_lap_time
        sectors = self._sectors_for_completed_lap(
            telemetry.current_sector_times,
            lap_time,
        )
        if sectors is None:
            return
        self._recorded_laps.add(lap_number)
        self._entries.append(
            LapComparisonEntry(
                lap=lap_number,
                sector_1=sectors[0],
                sector_2=sectors[1],
                sector_3=sectors[2],
                lap_time=lap_time,
            )
        )

    def _completed_lap_number(self, telemetry: TelemetryData) -> int:
        if telemetry.previous_lap_number > 0:
            return telemetry.previous_lap_number
        current_lap = (
            telemetry.standings.current_lap
            or telemetry.track_map.lap_number
        )
        return max(0, current_lap - 1)

    @staticmethod
    def _sectors_for_completed_lap(
        sectors: tuple[float, float, float],
        lap_time: float,
    ) -> tuple[float, float, float] | None:
        if any(value <= 0 or not math.isfinite(value) for value in sectors):
            return None
        values = [float(value) for value in sectors]
        if lap_time <= 0 or not math.isfinite(lap_time):
            return tuple(values)

        # iRacing can expose extra split points; keep the official lap time as
        # the source of truth and reconcile the displayed three-sector view.
        first_two = values[0] + values[1]
        if 0 < first_two < lap_time:
            values[2] = lap_time - first_two
            return tuple(values)

        sector_sum = sum(values)
        if sector_sum <= 0:
            return None
        scale = lap_time / sector_sum
        return tuple(value * scale for value in values)

    @staticmethod
    def _telemetry_session_key(
        telemetry: TelemetryData,
    ) -> tuple[str, str, int, str]:
        return (
            telemetry.track_map.game,
            telemetry.track_map.track_name,
            telemetry.track_map.session_id,
            telemetry.standings.session_name,
        )

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        scale = self._ui_scale()
        margin = 10.0 * scale
        columns_height = 24.0 * scale
        row_height = self._row_height()
        visible_entries = self._visible_entries()
        footer_height = row_height
        table_width = self.width() - margin * 2
        total_height = (
            margin * 2
            + columns_height
            + row_height * len(visible_entries)
            + footer_height
        )
        self._draw_background(painter, total_height)

        table_rect = QRectF(margin, margin, table_width, columns_height)
        columns = self._column_layout(table_width)
        self._draw_column_headers(painter, table_rect, columns)

        row_top = table_rect.bottom()
        for index, entry in enumerate(visible_entries):
            rect = QRectF(
                margin,
                row_top + index * row_height,
                table_width,
                row_height,
            )
            self._draw_lap_row(painter, rect, columns, entry, index)

        footer = QRectF(
            margin,
            row_top + len(visible_entries) * row_height,
            table_width,
            footer_height,
        )
        self._draw_ideal_row(painter, footer, columns)

    def _draw_background(self, painter: QPainter, height: float) -> None:
        background = QColor(self._customization["background_color"])
        background.setAlpha(
            round(255 * self._customization["background_opacity"] / 100)
        )
        painter.setPen(
            QPen(QColor(ROW_SEPARATOR_COLOR), 1.0)
            if self._customization["show_border"]
            else Qt.PenStyle.NoPen
        )
        painter.setBrush(background)
        painter.drawRoundedRect(
            QRectF(0, 0, self.width(), max(1.0, height)),
            7.0,
            7.0,
        )

    def _draw_column_headers(
        self,
        painter: QPainter,
        rect: QRectF,
        columns: dict[str, QRectF],
    ) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(HEADER_BACKGROUND))
        painter.drawRect(rect)
        font = self._font(0.34, bold=True)
        painter.setFont(font)
        painter.setPen(QColor(self._customization["text_color"]))
        headers = {
            "lap": "LAP",
            "sector_1": "S1",
            "sector_2": "S2",
            "sector_3": "S3",
            "lap_time": "LAP TIME",
        }
        for column, title in headers.items():
            painter.drawText(
                columns[column].translated(rect.left(), rect.top()),
                Qt.AlignmentFlag.AlignCenter,
                title,
            )

    def _draw_lap_row(
        self,
        painter: QPainter,
        rect: QRectF,
        columns: dict[str, QRectF],
        entry: LapComparisonEntry,
        row_index: int,
    ) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(
            QColor(ROW_EVEN_BACKGROUND if row_index % 2 == 0 else ROW_ODD_BACKGROUND)
        )
        painter.drawRect(rect)
        self._draw_separator(painter, rect)

        best_sectors = self._best_sectors()
        best_lap = self._best_lap_time()
        self._draw_cell(
            painter,
            columns["lap"].translated(rect.left(), rect.top()),
            str(entry.lap),
            bold=True,
        )
        for index, key in enumerate(("sector_1", "sector_2", "sector_3")):
            value = entry.sectors[index]
            color = (
                QColor(self._customization["best_value_color"])
                if self._is_best(value, best_sectors[index])
                else QColor(self._customization["text_color"])
            )
            self._draw_cell(
                painter,
                columns[key].translated(rect.left(), rect.top()),
                self._format_sector(value),
                color=color,
                bold=self._is_best(value, best_sectors[index]),
            )
        lap_color = (
            QColor(self._customization["best_value_color"])
            if self._is_best(entry.lap_time, best_lap)
            else QColor(self._customization["text_color"])
        )
        self._draw_cell(
            painter,
            columns["lap_time"].translated(rect.left(), rect.top()),
            format_lap_time(entry.lap_time),
            color=lap_color,
            bold=self._is_best(entry.lap_time, best_lap),
        )

    def _draw_ideal_row(
        self,
        painter: QPainter,
        rect: QRectF,
        columns: dict[str, QRectF],
    ) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(FOOTER_BACKGROUND))
        painter.drawRect(rect)
        self._draw_separator(painter, rect)
        best_sectors = self._best_sectors()
        ideal = sum(value for value in best_sectors if value > 0)
        best_color = QColor(self._customization["best_value_color"])
        self._draw_cell(
            painter,
            columns["lap"].translated(rect.left(), rect.top()),
            "IDEAL LAP",
            bold=True,
        )
        for index, key in enumerate(("sector_1", "sector_2", "sector_3")):
            self._draw_cell(
                painter,
                columns[key].translated(rect.left(), rect.top()),
                self._format_sector(best_sectors[index]),
                color=best_color if best_sectors[index] > 0 else QColor(MUTED_TEXT_COLOR),
                bold=best_sectors[index] > 0,
            )
        self._draw_cell(
            painter,
            columns["lap_time"].translated(rect.left(), rect.top()),
            format_lap_time(ideal),
            color=best_color if ideal > 0 else QColor(MUTED_TEXT_COLOR),
            bold=ideal > 0,
        )

    def _draw_cell(
        self,
        painter: QPainter,
        rect: QRectF,
        text: str,
        *,
        color: QColor | None = None,
        bold: bool = False,
    ) -> None:
        painter.setFont(self._font(0.42, bold=bold))
        painter.setPen(color or QColor(self._customization["text_color"]))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    def _draw_separator(self, painter: QPainter, rect: QRectF) -> None:
        painter.setPen(QPen(QColor(ROW_SEPARATOR_COLOR), 1.0))
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())

    def _column_layout(self, width: float) -> dict[str, QRectF]:
        weights = {
            "lap": 1.2,
            "sector_1": 1.0,
            "sector_2": 1.0,
            "sector_3": 1.0,
            "lap_time": 1.45,
        }
        total = sum(weights.values())
        row_height = self._row_height()
        left = 10.0 * self._ui_scale()
        available = max(1.0, width - left * 2)
        columns: dict[str, QRectF] = {}
        x = left
        for column in LAP_COLUMNS:
            column_width = available * weights[column] / total
            columns[column] = QRectF(x, 0.0, column_width, row_height)
            x += column_width
        return columns

    def _font(self, ratio: float, *, bold: bool = False) -> QFont:
        font = QFont(self.font())
        font.setBold(bold)
        font.setPixelSize(max(9, round(self._row_height() * ratio)))
        return font

    def _visible_entries(self) -> tuple[LapComparisonEntry, ...]:
        count = int(self._customization["visible_laps"])
        return tuple(self._entries[-count:])

    def _best_sectors(self) -> tuple[float, float, float]:
        return tuple(
            min(
                (entry.sectors[index] for entry in self._entries if entry.sectors[index] > 0),
                default=0.0,
            )
            for index in range(3)
        )

    def _best_lap_time(self) -> float:
        return min(
            (entry.lap_time for entry in self._entries if entry.lap_time > 0),
            default=0.0,
        )

    @staticmethod
    def _is_best(value: float, best: float) -> bool:
        return value > 0 and best > 0 and abs(value - best) < 0.0005

    @staticmethod
    def _format_sector(seconds: float) -> str:
        if not math.isfinite(seconds) or seconds <= 0:
            return "--.---"
        return f"{seconds:.3f}"

    def _row_height(self) -> float:
        return max(28.0, 34.0 * self._ui_scale())

    def _ui_scale(self) -> float:
        return max(0.75, min(self.width() / DEFAULT_WIDTH, 1.5))

    def _desired_height(self, visible_rows: int | None = None) -> int:
        scale = self._ui_scale()
        margin = 10.0 * scale
        columns_height = 24.0 * scale
        row_height = max(28.0, 34.0 * scale)
        rows = len(self._visible_entries()) if visible_rows is None else visible_rows
        return math.ceil(
            margin * 2
            + columns_height
            + row_height * max(0, rows)
            + row_height
        )

    def _sync_dynamic_height(self) -> None:
        desired_height = max(1, self._desired_height())
        self.setMinimumSize(320, desired_height)
        parent = self.parentWidget()
        if parent is not None and parent.isWindow():
            if parent.height() == desired_height:
                return
            screen_geometry = getattr(parent, "screen_geometry", None)
            set_screen_geometry = getattr(parent, "set_screen_geometry", None)
            if callable(screen_geometry) and callable(set_screen_geometry):
                geometry = screen_geometry()
                geometry.setHeight(desired_height)
                set_screen_geometry(geometry)
            else:
                parent.resize(parent.width(), desired_height)
            return
        if self.height() != desired_height:
            self.resize(self.width(), desired_height)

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
