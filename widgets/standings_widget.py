"""Race standings telemetry widget."""

from __future__ import annotations

from pathlib import Path
import math
from typing import Any

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QSizePolicy, QWidget
from PIL import Image
import pillow_avif

from telemetry.models import StandingEntry, StandingsData, TelemetryData
from widgets.base_widget import BaseWidget
from widgets.timing_widget import format_lap_time


ASSET_ROOT = Path(__file__).resolve().parent.parent / "images"
TEAM_ASSETS = {
    0: "2025mercedeslogowhite.avif",
    1: "2026ferrarilogowhite.avif",
    2: "2026redbullracinglogowhite.avif",
    3: "2026williamslogowhite.avif",
    4: "2026astonmartinlogowhite.avif",
    5: "2026alpinelogowhite.avif",
    6: "2026racingbullslogowhite.avif",
    7: "2026haasf1teamlogowhite.avif",
    8: "2026mclarenlogowhite.avif",
    9: "2025kicksauberlogowhite.avif",
}
FALLBACK_TEAM_ASSET = "formula-1-logo-0.png"
HELMET_ASSET = ASSET_ROOT / "icons" / "racing-helmet-svgrepo-com.svg"
TYRE_COLORS = {
    "H": "#f5f7fa",
    "M": "#f2c94c",
    "S": "#ff4d57",
    "I": "#3fb950",
    "W": "#3b82f6",
}
SLOWER_THAN_RIVAL_COLOR = "#ff4d57"
DEFAULT_WIDTH = 590.0
DEFAULT_HEIGHT = 360.0
DEFAULT_TABLE_FONT_SIZE = 17
TABLE_BOTTOM_PADDING = 5.0
PANEL_RADIUS = 7.0
HEADER_BACKGROUND = "#05070a"
COLUMN_BACKGROUND = "#20252c"
ROW_EVEN_BACKGROUND = "#10151c"
ROW_ODD_BACKGROUND = "#151b23"
PLAYER_ROW_BACKGROUND = "#145c70"
ROW_SEPARATOR_COLOR = "#303844"
MUTED_TEXT_COLOR = "#a8b3c2"
STANDINGS_COLUMNS = (
    "position",
    "driver",
    "tyre",
    "team",
    "gap",
    "fastest",
    "last",
    "lap_delta_0",
    "lap_delta_1",
    "lap_delta_2",
    "pit_stop",
    "penalty",
)
F1_25_DRIVER_INITIALS = {
    "albon": "A.",
    "alonso": "F.",
    "antonelli": "K.",
    "bearman": "O.",
    "bortoleto": "G.",
    "colapinto": "F.",
    "gasly": "P.",
    "hadjar": "I.",
    "hamilton": "L.",
    "hulkenberg": "N.",
    "hülkenberg": "N.",
    "lawson": "L.",
    "leclerc": "C.",
    "norris": "L.",
    "ocon": "E.",
    "piastri": "O.",
    "russell": "G.",
    "sainz": "C.",
    "stroll": "L.",
    "tsunoda": "Y.",
    "verstappen": "M.",
}


class StandingsWidget(BaseWidget):
    """Display a configurable race classification table."""

    widget_id = "standings_widget"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.standings = StandingsData()
        self._team_pixmaps: dict[int, QPixmap] = {}
        self._helmet_pixmap = _load_svg_pixmap(HELMET_ASSET, 64)
        self._customization_initialized = False
        self._preferred_width_base = DEFAULT_WIDTH

        self.setObjectName("standingsWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.apply_customization({})

    def customization_defaults(self) -> dict[str, Any]:
        defaults = {
            **super().customization_defaults(),
            "fastest_lap_color": "#c05cff",
            "personal_best_color": "#3fb950",
            "show_driver": True,
            "show_tyre": True,
            "show_gap": True,
            "show_fastest_lap": True,
            "show_last_lap": True,
            "show_lap_deltas": True,
            "show_pit_stop": True,
            "leader_rows": 4,
            "player_rows": 2,
            "other_class_rows": 3,
            "row_height": 40,
        }
        for column in STANDINGS_COLUMNS:
            defaults[f"column_width_{column}"] = 0
            defaults[f"item_scale_{column}"] = 100
        return defaults

    def apply_customization(self, customization: dict[str, Any]) -> None:
        previous_preferred_width = (
            self._preferred_widget_width()
            if self._customization_initialized
            else DEFAULT_WIDTH
        )
        previous_scale = (
            self.width() / previous_preferred_width
            if self._customization_initialized and previous_preferred_width > 0
            else 1.0
        )
        super().apply_customization(customization)
        for key in (
            "show_driver",
            "show_tyre",
            "show_gap",
            "show_fastest_lap",
            "show_last_lap",
            "show_lap_deltas",
            "show_pit_stop",
        ):
            self._customization[key] = bool(self._customization[key])
        self._customization["leader_rows"] = min(
            20,
            max(0, int(self._customization["leader_rows"])),
        )
        self._customization["player_rows"] = min(
            10,
            max(0, int(self._customization["player_rows"])),
        )
        self._customization["other_class_rows"] = min(
            20,
            max(0, int(self._customization["other_class_rows"])),
        )
        self._customization["row_height"] = min(
            80,
            max(24, int(self._customization["row_height"])),
        )
        for column in STANDINGS_COLUMNS:
            width_key = f"column_width_{column}"
            scale_key = f"item_scale_{column}"
            self._customization[width_key] = min(
                300,
                max(0, int(self._customization[width_key])),
            )
            self._customization[scale_key] = min(
                200,
                max(50, int(self._customization[scale_key])),
            )
        self._preferred_width_base = self._calculate_preferred_widget_width()
        self._customization_initialized = True
        self._sync_dynamic_size(
            desired_width=round(
                self._preferred_widget_width() * previous_scale
            )
        )
        self.update()

    def _apply_customization(self) -> None:
        self.setStyleSheet(
            "QWidget#standingsWidget {"
            "background: transparent;"
            "border: none;"
            "}"
        )
        self.update()

    def update_data(self, telemetry: TelemetryData) -> None:
        self.standings = telemetry.standings
        self._sync_dynamic_height()
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        scale = self._ui_scale()
        margin = 10.0 * scale
        header_height = 34.0 * scale
        columns_height = 22.0 * scale
        sections = self._visible_sections()
        show_section_headers = len(sections) > 1
        table_top = margin + header_height + 5.0 * scale
        row_height = self._row_height()
        content_height = min(
            float(self.height()),
            self._desired_content_height(len(self._visible_entries())),
        )
        self._draw_background(painter, content_height)

        self._draw_header(
            painter,
            QRectF(
                margin,
                margin,
                self.width() - margin * 2,
                header_height,
            ),
        )

        table_width = self.width() - margin * 2
        y = table_top
        section_gap = 5.0 * scale
        section_header_height = 24.0 * scale
        global_row_index = 0
        for section_index, (section_name, entries) in enumerate(sections):
            if section_index > 0:
                y += section_gap
            if show_section_headers:
                self._draw_section_header(
                    painter,
                    QRectF(margin, y, table_width, section_header_height),
                    section_name,
                    len(entries),
                )
                y += section_header_height
            columns = self._column_layout(table_width, entries)
            self._draw_column_headers(
                painter,
                QRectF(margin, y, table_width, columns_height),
                columns,
            )
            y += columns_height
            for entry in entries:
                rect = QRectF(
                    margin,
                    y,
                    table_width,
                    row_height,
                )
                self._draw_entry(
                    painter,
                    rect,
                    entry,
                    columns,
                    global_row_index,
                )
                y += row_height
                global_row_index += 1

    def _draw_background(self, painter: QPainter, height: float) -> None:
        background = QColor(self._customization["background_color"])
        background.setAlpha(
            round(255 * self._customization["background_opacity"] / 100)
        )
        bounds = QRectF(0, 0, self.width(), max(1.0, height))
        radius = PANEL_RADIUS * self._ui_scale()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(background)
        painter.drawRoundedRect(bounds, radius, radius)
        if self._customization["show_border"]:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            border = QColor("#3a414b")
            border.setAlpha(190)
            painter.setPen(border)
            painter.drawRoundedRect(
                bounds.adjusted(0.5, 0.5, -0.5, -0.5),
                radius,
                radius,
            )

    def _row_height(
        self,
        available_height: float | None = None,
        visible_rows: int = 0,
    ) -> float:
        return self._customization["row_height"] * self._ui_scale()

    def _desired_content_height(self, visible_rows: int) -> float:
        return self._desired_content_height_at_scale(
            visible_rows,
            self._ui_scale(),
        )

    def _desired_content_height_at_scale(
        self,
        visible_rows: int,
        scale: float,
    ) -> float:
        margin = 10.0 * scale
        header_height = 34.0 * scale
        columns_height = 22.0 * scale
        table_top = margin + header_height + 5.0 * scale
        sections = self._visible_sections()
        section_count = len(sections)
        if section_count <= 1:
            row_count = visible_rows
        else:
            row_count = sum(len(entries) for _, entries in sections)
        section_header_count = section_count if section_count > 1 else 0
        section_gap_count = max(0, section_count - 1)
        return (
            table_top
            + columns_height * max(1, section_count)
            + 24.0 * scale * section_header_count
            + 5.0 * scale * section_gap_count
            + max(0, row_count)
            * self._customization["row_height"]
            * scale
            + TABLE_BOTTOM_PADDING
        )

    def _sync_dynamic_height(self) -> None:
        self._sync_dynamic_size()

    def _sync_dynamic_size(self, desired_width: int | None = None) -> None:
        if not hasattr(self, "standings"):
            return
        effective_width = self.width() if desired_width is None else desired_width
        effective_scale = self._scale_for_width(
            effective_width,
            self._preferred_widget_width(),
        )
        desired_height = max(1, math.ceil(
            self._desired_content_height_at_scale(
                len(self._visible_entries()),
                effective_scale,
            )
        ))
        parent = self.parentWidget()
        if parent is not None and parent.isWindow():
            width = parent.width() if desired_width is None else desired_width
            if parent.width() == width and parent.height() == desired_height:
                return
            screen_geometry = getattr(parent, "screen_geometry", None)
            set_screen_geometry = getattr(parent, "set_screen_geometry", None)
            if callable(screen_geometry) and callable(set_screen_geometry):
                geometry = screen_geometry()
                geometry.setWidth(width)
                geometry.setHeight(desired_height)
                set_screen_geometry(geometry)
            else:
                parent.resize(width, desired_height)
            return
        width = self.width() if desired_width is None else desired_width
        if self.width() != width or self.height() != desired_height:
            self.resize(width, desired_height)

    def _draw_header(self, painter: QPainter, rect: QRectF) -> None:
        text_color = QColor(self._customization["text_color"])
        radius = PANEL_RADIUS * self._ui_scale()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(HEADER_BACKGROUND))
        painter.drawRoundedRect(rect, radius, radius)

        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(12, round(rect.height() * 0.45)))
        painter.setFont(font)
        painter.setPen(text_color)

        title = self._header_title()
        category_width = painter.fontMetrics().horizontalAdvance(title)
        painter.drawText(
            rect.adjusted(10 * self._ui_scale(), 0, 0, 0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            title,
        )
        separator_x = rect.left() + category_width + 22 * self._ui_scale()
        separator = QColor("#3a414b")
        separator.setAlpha(180)
        painter.setPen(separator)
        painter.drawLine(
            round(separator_x),
            round(rect.top() + 6),
            round(separator_x),
            round(rect.bottom() - 6),
        )

        icon_size = min(19.0, rect.height() * 0.55)
        icon_rect = QRectF(
            separator_x + 10 * self._ui_scale(),
            rect.center().y() - icon_size / 2,
            icon_size,
            icon_size,
        )
        if not self._helmet_pixmap.isNull():
            painter.drawPixmap(icon_rect.toRect(), self._helmet_pixmap)
        painter.setPen(text_color)
        painter.drawText(
            QRectF(
                icon_rect.right() + 6 * self._ui_scale(),
                rect.top(),
                45,
                rect.height(),
            ),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            str(self.standings.car_count),
        )

        session_text = self._session_progress_text()
        painter.drawText(
            rect.adjusted(0, 0, -10 * self._ui_scale(), 0),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            session_text,
        )

    def _header_title(self) -> str:
        if self.standings.session_name:
            return f"{self.standings.session_name} | {self.standings.category}"
        return self.standings.category

    def _draw_section_header(
        self,
        painter: QPainter,
        rect: QRectF,
        title: str,
        car_count: int,
    ) -> None:
        radius = max(3.0, 4.0 * self._ui_scale())
        background = QColor("#111821")
        background.setAlpha(225)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(background)
        painter.drawRoundedRect(rect, radius, radius)
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(9, round(rect.height() * 0.48)))
        painter.setFont(font)
        painter.setPen(QColor(self._customization["text_color"]))
        painter.drawText(
            rect.adjusted(8 * self._ui_scale(), 0, -8 * self._ui_scale(), 0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"{title}  ({car_count})",
        )

    def _session_progress_text(self) -> str:
        if self.standings.timed_race:
            remaining = self.standings.remaining_seconds
            if remaining <= 0 and self.standings.total_seconds > 0:
                remaining = max(
                    0,
                    self.standings.total_seconds
                    - self.standings.elapsed_seconds,
                )
            laps = self.standings.estimated_laps_remaining
            if laps > 0:
                predicted_lap = max(
                    self.standings.current_lap,
                    self.standings.current_lap + laps,
                )
                lap_text = f"{self.standings.current_lap}/~{predicted_lap}"
            elif self.standings.current_lap > 0:
                lap_text = f"{self.standings.current_lap}/~?"
            else:
                lap_text = ""
            if lap_text:
                return f"{_format_duration(remaining)} / {lap_text}"
            return _format_duration(remaining)
        return (
            f"LAP {self.standings.current_lap} / "
            f"{self.standings.total_laps}"
        )

    def _column_layout(
        self,
        width: float,
        entries: list[StandingEntry] | None = None,
    ) -> list[tuple[str, float, float]]:
        entries = self._visible_entries() if entries is None else entries
        columns_to_show = self._visible_column_names()

        columns: list[tuple[str, float, float]] = []
        x = 0.0
        for name in columns_to_show:
            column_width = self._column_width(name, entries)
            columns.append((name, x, column_width))
            x += column_width

        if not columns or x <= 0:
            return columns

        widths = [column_width for _, _, column_width in columns]
        if x > width:
            auto_indices = [
                index
                for index, (name, _, _) in enumerate(columns)
                if self._customization[f"column_width_{name}"] == 0
            ]
            fixed_total = sum(
                widths[index]
                for index in range(len(widths))
                if index not in auto_indices
            )
            auto_total = sum(widths[index] for index in auto_indices)
            available_auto = max(0.0, width - fixed_total)
            if auto_indices and auto_total > 0:
                ratio = min(1.0, available_auto / auto_total)
                for index in auto_indices:
                    widths[index] *= ratio
        elif x < width:
            flexible_index = next(
                (
                    index
                    for index, (name, _, _) in enumerate(columns)
                    if name == "driver"
                    and self._customization[f"column_width_{name}"] == 0
                ),
                next(
                    (
                        index
                        for index in range(len(columns) - 1, -1, -1)
                        if self._customization[
                            f"column_width_{columns[index][0]}"
                        ]
                        == 0
                    ),
                    -1,
                ),
            )
            if flexible_index >= 0:
                widths[flexible_index] += width - x

        adjusted: list[tuple[str, float, float]] = []
        x = 0.0
        for (name, _, _), column_width in zip(columns, widths):
            adjusted.append((name, x, column_width))
            x += column_width
        return adjusted

    def _visible_column_names(self) -> list[str]:
        columns_to_show = ["position"]
        if self._customization["show_driver"]:
            columns_to_show.append("driver")
        if self._customization["show_tyre"]:
            columns_to_show.append("tyre")
        columns_to_show.append("team")
        if self._customization["show_gap"]:
            columns_to_show.append("gap")
        if self._customization["show_fastest_lap"]:
            columns_to_show.append("fastest")
        if self._customization["show_last_lap"]:
            columns_to_show.append("last")
        if self._customization["show_lap_deltas"]:
            columns_to_show.extend(
                ("lap_delta_0", "lap_delta_1", "lap_delta_2")
            )
        if self._customization["show_pit_stop"]:
            columns_to_show.append("pit_stop")
        columns_to_show.append("penalty")
        return columns_to_show

    def _column_width(
        self,
        name: str,
        entries: list[StandingEntry],
    ) -> float:
        return self._column_width_at_scale(name, entries, self._ui_scale())

    def _column_width_at_scale(
        self,
        name: str,
        entries: list[StandingEntry],
        scale: float,
        *,
        honor_configured: bool = True,
    ) -> float:
        configured_width = self._customization[f"column_width_{name}"]
        if honor_configured and configured_width > 0:
            return configured_width * scale

        labels = {
            "position": "POS",
            "driver": "DRIVER",
            "tyre": "TYRE",
            "team": "CAR",
            "gap": "GAP",
            "fastest": "FASTEST",
            "last": "LAST",
            "lap_delta_0": "L-1",
            "lap_delta_1": "L-2",
            "lap_delta_2": "L-3",
            "pit_stop": "PIT",
            "penalty": "PEN",
        }
        font = QFont(self.font())
        item_scale = self._customization[f"item_scale_{name}"] / 100
        font.setPixelSize(
            max(6, round(DEFAULT_TABLE_FONT_SIZE * scale * item_scale))
        )
        font.setBold(name in ("position", "driver"))
        metrics = QFontMetrics(font)
        values = [labels[name]]
        if name == "position":
            values.extend(str(entry.position) for entry in entries)
        elif name == "driver":
            values.extend(
                _abbreviate_driver_name(entry.driver_name)
                for entry in entries
            )
        elif name == "tyre":
            values.extend(entry.tyre_compound or "-" for entry in entries)
        elif name == "gap":
            values.extend(_format_gap(entry) for entry in entries)
        elif name == "fastest":
            values.extend(
                format_lap_time(entry.fastest_lap_time)
                for entry in entries
            )
        elif name == "last":
            values.extend(
                format_lap_time(entry.last_lap_time)
                for entry in entries
            )
        elif name.startswith("lap_delta_"):
            delta_index = int(name.rsplit("_", 1)[1])
            values.extend(
                _format_lap_delta(
                    entry.lap_deltas_to_player[delta_index]
                    if delta_index < len(entry.lap_deltas_to_player)
                    else None
                )
                for entry in entries
            )
        elif name == "pit_stop":
            values.extend(_format_pit_stop(entry) for entry in entries)
        elif name == "penalty":
            values.extend(
                _penalty_badge(entry)[0] if _penalty_badge(entry) else "-"
                for entry in entries
            )

        measured = max(metrics.horizontalAdvance(value) for value in values)
        if name == "position":
            minimum = 36.0 * scale
        elif name in ("team", "penalty"):
            minimum = 36.0 * scale
        else:
            minimum = 0.0
        return max(minimum, float(measured + 10 * scale))

    def _preferred_widget_width(self) -> float:
        return self._preferred_width_base

    def _calculate_preferred_widget_width(self) -> float:
        entries = self._visible_entries() if hasattr(self, "standings") else []
        names = self._visible_column_names()
        baseline_widths = [
            self._column_width_at_scale(
                name,
                entries,
                1.0,
                honor_configured=False,
            )
            for name in names
        ]
        available_width = DEFAULT_WIDTH - 20.0
        baseline_total = sum(baseline_widths)
        if baseline_total > available_width and baseline_total > 0:
            ratio = available_width / baseline_total
            baseline_widths = [width * ratio for width in baseline_widths]
        elif baseline_total < available_width and baseline_widths:
            flexible_index = (
                names.index("driver")
                if "driver" in names
                else len(baseline_widths) - 1
            )
            baseline_widths[flexible_index] += available_width - baseline_total

        table_width = sum(
            self._customization[f"column_width_{name}"]
            if self._customization[f"column_width_{name}"] > 0
            else baseline_width
            for name, baseline_width in zip(names, baseline_widths)
        )
        return max(120.0, table_width + 20.0)

    def _table_font(self, *, bold: bool = False) -> QFont:
        font = QFont(self.font())
        font.setPixelSize(
            max(8, round(DEFAULT_TABLE_FONT_SIZE * self._ui_scale()))
        )
        font.setBold(bold)
        return font

    def _column_font(self, name: str, *, bold: bool = False) -> QFont:
        font = self._table_font(bold=bold)
        item_scale = self._customization[f"item_scale_{name}"] / 100
        font.setPixelSize(max(6, round(font.pixelSize() * item_scale)))
        return font

    def _item_scale(self, name: str) -> float:
        return self._customization[f"item_scale_{name}"] / 100

    def _ui_scale(self) -> float:
        return self._scale_for_width(
            self.width(),
            self._preferred_widget_width(),
        )

    @staticmethod
    def _scale_for_width(width: float, preferred_width: float) -> float:
        scale = width / preferred_width if preferred_width > 0 else 1.0
        if abs(scale - 1.0) < 0.005:
            return 1.0
        return max(0.45, min(2.5, scale))

    def _draw_column_headers(
        self,
        painter: QPainter,
        rect: QRectF,
        columns: list[tuple[str, float, float]],
    ) -> None:
        radius = max(3.0, 4.0 * self._ui_scale())
        header_background = QColor(COLUMN_BACKGROUND)
        header_background.setAlpha(210)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(header_background)
        painter.drawRoundedRect(rect, radius, radius)
        font = QFont(self.font())
        font.setPixelSize(max(8, round(11 * self._ui_scale())))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(MUTED_TEXT_COLOR))
        labels = {
            "position": "POS",
            "driver": "DRIVER",
            "tyre": "TYRE",
            "team": "CAR",
            "gap": "GAP",
            "fastest": "FASTEST",
            "last": "LAST",
            "lap_delta_0": "L-1",
            "lap_delta_1": "L-2",
            "lap_delta_2": "L-3",
            "pit_stop": "PIT",
            "penalty": "PEN",
        }
        for name, offset, width in columns:
            alignment = (
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                if name in ("position", "driver", "tyre", "team")
                else Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            painter.drawText(
                QRectF(rect.left() + offset + 5, rect.top(), width - 10, rect.height()),
                alignment,
                labels[name],
            )

    def _draw_entry(
        self,
        painter: QPainter,
        rect: QRectF,
        entry: StandingEntry,
        columns: list[tuple[str, float, float]],
        row_index: int,
    ) -> None:
        vertical_padding = max(2.0, 3.0 * self._ui_scale())
        row_gap = max(1.0, 2.0 * self._ui_scale())
        row_rect = rect.adjusted(0, row_gap / 2, 0, -row_gap / 2)
        content_rect = row_rect.adjusted(0, vertical_padding, 0, -vertical_padding)
        background = QColor(
            ROW_EVEN_BACKGROUND if row_index % 2 == 0 else ROW_ODD_BACKGROUND
        )
        background.setAlpha(232 if row_index % 2 == 0 else 218)
        if entry.is_player:
            background = QColor(PLAYER_ROW_BACKGROUND)
            background.setAlpha(230)
        row_radius = max(2.0, 4.0 * self._ui_scale())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(background)
        painter.drawRoundedRect(row_rect, row_radius, row_radius)
        if entry.is_player:
            accent_width = max(3.0, 4.0 * self._ui_scale())
            painter.fillRect(
                QRectF(
                    row_rect.left(),
                    row_rect.top(),
                    accent_width,
                    row_rect.height(),
                ),
                QColor(self._customization["personal_best_color"]),
            )
        separator = QColor(ROW_SEPARATOR_COLOR)
        separator.setAlpha(130)
        painter.setPen(separator)
        painter.drawLine(row_rect.bottomLeft(), row_rect.bottomRight())

        text_color = QColor(self._customization["text_color"])
        for name, offset, width in columns:
            row_cell = QRectF(
                row_rect.left() + offset,
                row_rect.top(),
                width,
                row_rect.height(),
            )
            cell = QRectF(
                content_rect.left() + offset,
                content_rect.top(),
                width,
                content_rect.height(),
            )
            if name == "team":
                self._draw_team_logo(painter, cell, entry.team_id)
                continue
            if name == "tyre":
                self._draw_tyre(painter, row_cell, entry.tyre_compound)
                continue
            if name == "position":
                self._draw_position_marker(painter, row_cell, entry.position)
                continue
            if name == "penalty":
                self._draw_penalty_badge(painter, cell, entry)
                continue
            elif name == "driver":
                font = self._column_font("driver", bold=True)
                metrics = QFontMetrics(font)
                value = metrics.elidedText(
                    _abbreviate_driver_name(entry.driver_name),
                    Qt.TextElideMode.ElideRight,
                    max(1, round(width - 10)),
                )
                color = text_color
                alignment = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            elif name == "gap":
                font = self._column_font("gap")
                value = _format_gap(entry)
                color = text_color
                alignment = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            elif name == "fastest":
                font = self._column_font("fastest")
                value = format_lap_time(entry.fastest_lap_time)
                color = (
                    QColor(self._customization["fastest_lap_color"])
                    if entry.has_session_fastest_lap
                    else text_color
                )
                alignment = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            elif name.startswith("lap_delta_"):
                font = self._column_font(name)
                delta_index = int(name.rsplit("_", 1)[1])
                delta = (
                    entry.lap_deltas_to_player[delta_index]
                    if delta_index < len(entry.lap_deltas_to_player)
                    else None
                )
                value = _format_lap_delta(delta)
                if delta is None or abs(delta) < 0.0005:
                    color = text_color
                elif delta > 0:
                    color = QColor(self._customization["personal_best_color"])
                else:
                    color = QColor(SLOWER_THAN_RIVAL_COLOR)
                alignment = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            elif name == "pit_stop":
                font = self._column_font("pit_stop")
                value = _format_pit_stop(entry)
                color = text_color
                alignment = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            else:
                font = self._column_font("last")
                value = format_lap_time(entry.last_lap_time)
                color = (
                    QColor(self._customization["personal_best_color"])
                    if entry.last_lap_is_personal_best
                    else text_color
                )
                alignment = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            font = _fit_font_to_width(
                font,
                value,
                max(1.0, cell.width() - 10.0),
            )
            painter.setFont(font)
            painter.setPen(color)
            painter.drawText(cell.adjusted(5, 0, -5, 0), alignment, value)

    def _draw_penalty_badge(
        self,
        painter: QPainter,
        rect: QRectF,
        entry: StandingEntry,
    ) -> None:
        badge = _penalty_badge(entry)
        if badge is None:
            return

        label, background, foreground = badge
        inset = max(2.0, 3.0 * self._ui_scale())
        size = max(
            1.0,
            (min(rect.width(), rect.height()) - inset * 2)
            * self._item_scale("penalty"),
        )
        size = min(size, rect.width(), rect.height())
        badge_rect = QRectF(
            rect.center().x() - size / 2,
            rect.center().y() - size / 2,
            size,
            size,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(background))
        painter.drawRect(badge_rect)
        font = _fit_font_to_width(
            self._column_font("penalty", bold=True),
            label,
            max(1.0, badge_rect.width() - inset),
        )
        painter.setFont(font)
        painter.setPen(QColor(foreground))
        painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, label)

    def _draw_tyre(
        self,
        painter: QPainter,
        rect: QRectF,
        compound: str,
    ) -> None:
        compound = compound.upper()
        color = QColor(TYRE_COLORS.get(compound, "#59616d"))
        diameter = min(
            max(1.0, rect.width()),
            max(1.0, rect.height() - 6.0),
        )
        diameter *= self._item_scale("tyre")
        diameter = min(diameter, rect.width(), rect.height())
        circle = QRectF(
            rect.center().x() - diameter / 2,
            rect.center().y() - diameter / 2,
            diameter,
            diameter,
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(
                color,
                max(2.0, diameter * 0.12),
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        painter.drawEllipse(circle)
        font = self._column_font("tyre", bold=True)
        font.setPixelSize(
            min(
                font.pixelSize(),
                max(6, round(diameter * 0.62)),
            )
        )
        painter.setFont(
            _fit_font_to_width(font, compound or "-", diameter * 0.72)
        )
        painter.setPen(color)
        painter.drawText(
            circle,
            Qt.AlignmentFlag.AlignCenter,
            compound or "-",
        )

    def _draw_position_marker(
        self,
        painter: QPainter,
        rect: QRectF,
        position: int,
    ) -> None:
        side = max(1.0, rect.height() * self._item_scale("position"))
        side = min(side, rect.width(), rect.height())
        marker = QRectF(
            rect.center().x() - side / 2,
            rect.center().y() - side / 2,
            side,
            side,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#f5f7fa"))
        painter.drawRect(marker)
        painter.setFont(self._column_font("position", bold=True))
        painter.setPen(QColor("#111318"))
        painter.drawText(
            marker,
            Qt.AlignmentFlag.AlignCenter,
            str(position),
        )

    def _draw_team_logo(
        self,
        painter: QPainter,
        rect: QRectF,
        team_id: int,
    ) -> None:
        pixmap = self._team_pixmap(team_id)
        if pixmap.isNull():
            return
        target = pixmap.size()
        item_scale = self._item_scale("team")
        target.scale(
            max(1, round((rect.width() - 12) * item_scale)),
            max(1, round((rect.height() - 8) * item_scale)),
            Qt.AspectRatioMode.KeepAspectRatio,
        )
        x = round(rect.center().x() - target.width() / 2)
        y = round(rect.center().y() - target.height() / 2)
        painter.drawPixmap(x, y, target.width(), target.height(), pixmap)

    def _team_pixmap(self, team_id: int) -> QPixmap:
        if team_id not in self._team_pixmaps:
            filename = TEAM_ASSETS.get(team_id, FALLBACK_TEAM_ASSET)
            pixmap = _load_image_pixmap(
                ASSET_ROOT / "f1-teams" / filename
            )
            if pixmap.isNull() and filename != FALLBACK_TEAM_ASSET:
                pixmap = _load_image_pixmap(
                    ASSET_ROOT / "f1-teams" / FALLBACK_TEAM_ASSET
                )
            self._team_pixmaps[team_id] = pixmap
        return self._team_pixmaps[team_id]

    def _visible_entries(self) -> list[StandingEntry]:
        return [
            entry
            for _, entries in self._visible_sections()
            for entry in entries
        ]

    def _visible_sections(self) -> list[tuple[str, list[StandingEntry]]]:
        entries = sorted(self.standings.entries, key=lambda entry: entry.position)
        if not entries:
            return []
        grouped: dict[str, list[StandingEntry]] = {}
        order: list[str] = []
        for entry in entries:
            class_name = entry.vehicle_class or self.standings.category
            if class_name not in grouped:
                grouped[class_name] = []
                order.append(class_name)
            grouped[class_name].append(entry)
        player_class = next(
            (
                entry.vehicle_class or self.standings.category
                for entry in entries
                if entry.is_player
            ),
            order[0],
        )
        ordered_classes = []
        if player_class in grouped:
            ordered_classes.append(player_class)
        ordered_classes.extend(
            class_name for class_name in order if class_name != player_class
        )
        sections: list[tuple[str, list[StandingEntry]]] = []
        for class_name in ordered_classes:
            class_entries = grouped[class_name]
            if class_name == player_class:
                selected = class_entries[
                    : 1 + self._customization["leader_rows"]
                ]
                player_index = next(
                    (
                        index
                        for index, entry in enumerate(class_entries)
                        if entry.is_player
                    ),
                    None,
                )
                if player_index is not None:
                    radius = self._customization["player_rows"]
                    selected = [
                        *selected,
                        *class_entries[
                            max(0, player_index - radius) : player_index
                            + radius
                            + 1
                        ],
                    ]
                selected = sorted(
                    {
                        (entry.vehicle_class, entry.driver_name, entry.position): entry
                        for entry in selected
                    }.values(),
                    key=lambda entry: entry.position,
                )
            else:
                selected = class_entries[
                    : self._customization["other_class_rows"]
                ]
            if selected:
                sections.append((class_name, list(selected)))
        return sections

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


def _format_duration(seconds: int) -> str:
    hours, remainder = divmod(max(0, seconds), 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _format_lap_delta(delta: float | None) -> str:
    if delta is None:
        return "-"
    return f"{abs(delta):.1f}"


def _format_pit_stop(entry: StandingEntry) -> str:
    if entry.last_pit_stop_lap <= 0 or entry.last_pit_stop_duration <= 0:
        return "-"
    return f"L{entry.last_pit_stop_lap} {entry.last_pit_stop_duration:.1f}"


def _format_gap(entry: StandingEntry) -> str:
    if entry.position == 1:
        return "-"
    if entry.laps_to_ahead > 0:
        return f"+{entry.laps_to_ahead}L"
    return f"+{entry.gap_to_ahead:.3f}"


def _penalty_badge(
    entry: StandingEntry,
) -> tuple[str, str, str] | None:
    if entry.unserved_stop_go_penalties > 0:
        return "SG", "#e5484d", "#ffffff"
    if entry.unserved_drive_through_penalties > 0:
        return "DT", "#f0883e", "#111318"
    if entry.time_penalty_seconds > 0:
        return f"+{entry.time_penalty_seconds}s", "#f2c94c", "#111318"
    return None


def _abbreviate_driver_name(name: str) -> str:
    parts = name.split()
    if len(parts) <= 1:
        surname = name.strip()
        initial = F1_25_DRIVER_INITIALS.get(surname.casefold())
        if initial:
            if surname.isupper():
                surname = surname.title()
            return f"{initial} {surname}"
        return surname
    return f"{parts[0][0].upper()}. {' '.join(parts[1:])}"


def _fit_font_to_width(font: QFont, text: str, width: float) -> QFont:
    fitted = QFont(font)
    measured = QFontMetrics(fitted).horizontalAdvance(text)
    if measured <= width or measured <= 0:
        return fitted

    fitted.setStretch(max(35, int(100 * width / measured) - 1))
    measured = QFontMetrics(fitted).horizontalAdvance(text)
    if measured > width and fitted.pixelSize() > 0:
        fitted.setPixelSize(
            max(6, int(fitted.pixelSize() * width / measured))
        )
    while (
        QFontMetrics(fitted).horizontalAdvance(text) > width
        and fitted.pixelSize() > 6
    ):
        fitted.setPixelSize(fitted.pixelSize() - 1)
    return fitted


def _load_image_pixmap(path: Path) -> QPixmap:
    try:
        with Image.open(path) as image:
            rgba = image.convert("RGBA")
            data = rgba.tobytes("raw", "RGBA")
            qimage = QImage(
                data,
                rgba.width,
                rgba.height,
                rgba.width * 4,
                QImage.Format.Format_RGBA8888,
            ).copy()
            return QPixmap.fromImage(qimage)
    except (OSError, ValueError):
        return QPixmap()


def _load_svg_pixmap(path: Path, size: int) -> QPixmap:
    renderer = QSvgRenderer(str(path))
    if not renderer.isValid():
        return QPixmap()
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.setCompositionMode(
        QPainter.CompositionMode.CompositionMode_SourceIn
    )
    painter.fillRect(pixmap.rect(), QColor("#f0f6fc"))
    painter.end()
    return pixmap
