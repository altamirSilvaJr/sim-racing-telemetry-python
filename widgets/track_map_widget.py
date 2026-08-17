"""Track map overlay widget."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from telemetry.models import TelemetryData, TrackMapData, TrackMapVehicle
from widgets.base_widget import BaseWidget, background_css, border_css


MIN_TRACK_POINTS = 12
MIN_RECORD_DISTANCE = 8.0
MIN_SAVE_LAP_COVERAGE = 0.85
MAP_PADDING_RATIO = 0.12
TRACK_MAP_VERSION = 1
DEFAULT_STORAGE_ROOT = Path(__file__).resolve().parent.parent / "config" / "track_maps"
CLASS_COLORS = (
    "#20d98b",
    "#facc15",
    "#38bdf8",
    "#f97316",
    "#c084fc",
    "#fb7185",
    "#a3e635",
    "#2dd4bf",
)


class TrackMapWidget(BaseWidget):
    """Display a generated track map with vehicle positions."""

    widget_id = "track_map_widget"

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        storage_root: Path | None = None,
    ) -> None:
        super().__init__(parent)
        self.track_map = TrackMapData()
        self._storage_root = storage_root or DEFAULT_STORAGE_ROOT
        self._session_key: tuple[str, str, int] | None = None
        self._loaded_track_name = ""
        self._recording_lap: int | None = None
        self._recording_lap_valid = True
        self._recording_points: list[tuple[float, float]] = []
        self._recording_lap_distances: list[float] = []
        self._last_player_lap_distance: float | None = None
        self._track_points: tuple[tuple[float, float], ...] = ()
        self._saved_track_lap_time = 0.0
        self.setObjectName("trackMapWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.apply_customization({})

    def customization_defaults(self) -> dict[str, Any]:
        return {
            **super().customization_defaults(),
            "map_color": "#e6edf3",
            "map_outline_color": "#05070a",
            "player_color": "#20d98b",
            "same_lap_color": "#e6edf3",
            "lap_ahead_color": "#ff4d57",
            "lap_behind_color": "#3b82f6",
            "marker_size": 13,
            "show_track_name": True,
            "keep_updating_map": True,
            "update_map_only_with_faster_lap": False,
        }

    def _apply_customization(self) -> None:
        background = background_css(
            self._customization["background_color"],
            self._customization["background_opacity"],
        )
        border = border_css(self._customization["show_border"])
        self.setStyleSheet(
            "QWidget#trackMapWidget {"
            f"background: {background};"
            f"border: {border};"
            "border-radius: 8px;"
            "}"
        )
        self.update()

    def update_data(self, telemetry: TelemetryData) -> None:
        self.track_map = telemetry.track_map
        self._record_player_position(telemetry)
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        content = self._content_rect()
        map_rect = self._map_rect(content)
        self._draw_track_name(painter, content)
        if self._has_track_points():
            transform = self._track_transform(map_rect)
            if transform is None:
                self._draw_circle_map(painter, map_rect)
            else:
                self._draw_recorded_map(painter, map_rect, transform)
        else:
            self._draw_circle_map(painter, map_rect)

    def _content_rect(self) -> QRectF:
        margin = max(8.0, min(self.width(), self.height()) * 0.08)
        return QRectF(
            margin,
            margin,
            max(1.0, self.width() - margin * 2),
            max(1.0, self.height() - margin * 2),
        )

    def _map_rect(self, content: QRectF) -> QRectF:
        if (
            not self.track_map.track_name
            or not self._customization["show_track_name"]
        ):
            return content
        top_offset = self._track_title_height() + max(
            4.0,
            min(self.width(), self.height()) * 0.025,
        )
        return content.adjusted(0.0, top_offset, 0.0, 0.0)

    def _record_player_position(self, telemetry: TelemetryData) -> None:
        track_map = telemetry.track_map
        session_key = (track_map.game, track_map.track_name, track_map.session_id)
        if session_key != self._session_key:
            self._session_key = session_key
            self._recording_lap = None
            self._recording_lap_valid = True
            self._recording_points = []
            self._recording_lap_distances = []
            self._last_player_lap_distance = None
            self._saved_track_lap_time = 0.0
            self._track_points = self._load_track_points(track_map)

        player = self._player_vehicle(track_map)
        if player is None or not player.has_world_position:
            return
        if self._track_points and not self._customization["keep_updating_map"]:
            self._last_player_lap_distance = player.lap_distance
            return

        track_length = self._recording_track_length(track_map)
        crossed_start_line = self._crossed_start_line(
            self._last_player_lap_distance,
            player.lap_distance,
            track_length,
        )
        if (
            self._recording_lap is None
            and self._requires_start_line_before_recording(track_map)
            and not crossed_start_line
        ):
            self._last_player_lap_distance = player.lap_distance
            return

        if self._recording_lap is None:
            self._recording_lap = track_map.lap_number
            self._recording_lap_valid = track_map.lap_valid
        elif track_map.lap_number != self._recording_lap:
            completed_lap_time = self._completed_lap_time(telemetry)
            if self._recording_can_be_saved(track_map, completed_lap_time):
                self._track_points = tuple(self._recording_points)
                self._save_track_points(track_map, completed_lap_time)
            if (
                self._requires_start_line_before_recording(track_map)
                and not crossed_start_line
            ):
                self._recording_lap = None
                self._recording_lap_valid = True
                self._recording_points = []
                self._recording_lap_distances = []
                self._last_player_lap_distance = player.lap_distance
                return
            self._recording_lap = track_map.lap_number
            self._recording_lap_valid = track_map.lap_valid
            self._recording_points = []
            self._recording_lap_distances = []
        elif not track_map.lap_valid:
            self._recording_lap_valid = False

        point = (player.world_x, player.world_y)
        if not self._recording_points:
            self._recording_points.append(point)
            self._recording_lap_distances.append(player.lap_distance)
            self._last_player_lap_distance = player.lap_distance
            return
        if _distance(self._recording_points[-1], point) >= MIN_RECORD_DISTANCE:
            self._recording_points.append(point)
            self._recording_lap_distances.append(player.lap_distance)
        self._last_player_lap_distance = player.lap_distance

    @staticmethod
    def _requires_start_line_before_recording(track_map: TrackMapData) -> bool:
        return track_map.game.casefold() == "f1_25"

    @staticmethod
    def _crossed_start_line(
        previous_lap_distance: float | None,
        current_lap_distance: float,
        track_length: float,
    ) -> bool:
        if previous_lap_distance is None or track_length <= 1.0:
            return False
        return (
            previous_lap_distance >= track_length * 0.75
            and current_lap_distance <= track_length * 0.25
        )

    def _completed_lap_time(self, telemetry: TelemetryData) -> float:
        value = telemetry.previous_lap_time
        if not math.isfinite(value) or value <= 0:
            return 0.0
        return value

    def _recording_can_be_saved(
        self,
        track_map: TrackMapData,
        completed_lap_time: float = 0.0,
    ) -> bool:
        if not self._recording_lap_valid:
            return False
        if self._customization["update_map_only_with_faster_lap"]:
            if completed_lap_time <= 0:
                return False
            if (
                self._saved_track_lap_time > 0
                and completed_lap_time >= self._saved_track_lap_time - 0.0005
            ):
                return False
        if len(self._recording_points) < MIN_TRACK_POINTS:
            return False
        track_length = self._recording_track_length(track_map)
        if track_length <= 0.0:
            return True
        if not self._recording_lap_distances:
            return False
        covered = max(self._recording_lap_distances) - min(
            self._recording_lap_distances
        )
        return covered >= track_length * MIN_SAVE_LAP_COVERAGE

    def _recording_track_length(self, track_map: TrackMapData) -> float:
        return max(
            track_map.track_length,
            max(self._recording_lap_distances, default=0.0),
            max(
                (vehicle.lap_distance for vehicle in track_map.vehicles),
                default=0.0,
            ),
        )

    def _active_track_points(self) -> tuple[tuple[float, float], ...]:
        return self._track_points

    def _has_track_points(self) -> bool:
        return len(self._active_track_points()) >= MIN_TRACK_POINTS

    def _draw_recorded_map(
        self,
        painter: QPainter,
        content: QRectF,
        transform,
    ) -> None:
        points = self._active_track_points()
        path = QPainterPath()
        first = transform(points[0])
        path.moveTo(first)
        for point in points[1:]:
            path.lineTo(transform(point))
        if (
            len(self._track_points) >= MIN_TRACK_POINTS
            and _distance(points[0], points[-1]) < 120.0
        ):
            path.closeSubpath()
        self._draw_path(painter, path)

        for vehicle in self._vehicle_draw_order():
            if self._should_project_vehicle_on_recorded_map(vehicle):
                point = self._vehicle_point_on_recorded_map(vehicle, transform)
            else:
                point = transform((vehicle.world_x, vehicle.world_y))
            self._draw_vehicle(painter, point, vehicle)

    def _should_project_vehicle_on_recorded_map(
        self,
        vehicle: TrackMapVehicle,
    ) -> bool:
        if not vehicle.has_world_position:
            return True
        return self.track_map.game.casefold() == "iracing"

    def _vehicle_point_on_recorded_map(self, vehicle: TrackMapVehicle, transform) -> QPointF:
        points = self._active_track_points()
        if not points:
            return QPointF()
        track_length = self._circle_track_length()
        progress = self._vehicle_track_progress(vehicle, track_length)
        index = min(
            len(points) - 1,
            max(0, round(progress * (len(points) - 1))),
        )
        return transform(points[index])

    def _draw_circle_map(self, painter: QPainter, content: QRectF) -> None:
        diameter = min(content.width(), content.height())
        rect = QRectF(
            content.center().x() - diameter / 2,
            content.center().y() - diameter / 2,
            diameter,
            diameter,
        )
        path = QPainterPath()
        path.addEllipse(rect)
        self._draw_path(painter, path)

        radius = diameter / 2
        center = rect.center()
        track_length = self._circle_track_length()
        for vehicle in self._vehicle_draw_order():
            progress = self._vehicle_track_progress(vehicle, track_length)
            angle = math.tau * progress - math.pi / 2
            point = QPointF(
                center.x() + math.cos(angle) * radius,
                center.y() + math.sin(angle) * radius,
            )
            self._draw_vehicle(painter, point, vehicle)

    def _vehicle_track_progress(
        self,
        vehicle: TrackMapVehicle,
        track_length: float,
    ) -> float:
        progress = vehicle.lap_distance / track_length if track_length > 0 else 0.0
        progress = progress - math.floor(progress)
        if self.track_map.game.casefold() == "f1_25" and progress > 0:
            return 1.0 - progress
        return progress

    def _draw_path(self, painter: QPainter, path: QPainterPath) -> None:
        outline_width = max(4.0, min(self.width(), self.height()) * 0.035)
        map_width = max(2.0, outline_width * 0.48)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(
                QColor(self._customization["map_outline_color"]),
                outline_width,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.drawPath(path)
        painter.setPen(
            QPen(
                QColor(self._customization["map_color"]),
                map_width,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.drawPath(path)

    def _draw_track_name(self, painter: QPainter, content: QRectF) -> None:
        if (
            not self.track_map.track_name
            or not self._customization["show_track_name"]
        ):
            return
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(9, round(min(self.width(), self.height()) * 0.055)))
        painter.setFont(font)
        text_rect = QRectF(
            content.left(),
            content.top(),
            content.width(),
            self._track_title_height(),
        )
        painter.setPen(QColor("#05070a"))
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            painter.drawText(
                text_rect.adjusted(dx, dy, dx, dy),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                self.track_map.track_name,
            )
        painter.setPen(QColor(self._customization["text_color"]))
        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
            self.track_map.track_name,
        )

    def _track_title_height(self) -> float:
        return max(18.0, round(min(self.width(), self.height()) * 0.055) * 1.7)

    def _draw_vehicle(
        self,
        painter: QPainter,
        point: QPointF,
        vehicle: TrackMapVehicle,
    ) -> None:
        size = self._marker_size(vehicle)
        fill_color = self._vehicle_fill_color(vehicle)
        border_color = self._vehicle_border_color(vehicle)
        rect = QRectF(
            point.x() - size / 2,
            point.y() - size / 2,
            size,
            size,
        )
        painter.setPen(
            QPen(
                border_color,
                max(1.5, size * 0.18),
                Qt.PenStyle.SolidLine,
            )
        )
        painter.setBrush(fill_color)
        painter.drawEllipse(rect)

        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(6, round(size * 0.58)))
        painter.setFont(font)
        painter.setPen(_readable_text_color(fill_color))
        painter.drawText(
            rect,
            Qt.AlignmentFlag.AlignCenter,
            str(max(0, vehicle.position)),
        )

    def _marker_size(self, vehicle: TrackMapVehicle) -> float:
        base_size = float(self._customization["marker_size"])
        if vehicle.is_player:
            return max(8.0, base_size * 1.18)
        return max(7.0, base_size)

    def _vehicle_fill_color(self, vehicle: TrackMapVehicle) -> QColor:
        if vehicle.is_player:
            return QColor(self._customization["player_color"])
        return QColor(self._class_color(vehicle.vehicle_class))

    def _vehicle_border_color(self, vehicle: TrackMapVehicle) -> QColor:
        if vehicle.is_player:
            return QColor("#05070a")
        player = self._player_vehicle(self.track_map)
        if player is None:
            return QColor("#05070a")
        lap_delta = vehicle.total_laps - player.total_laps
        if lap_delta > 0:
            return QColor(self._customization["lap_ahead_color"])
        if lap_delta < 0:
            return QColor(self._customization["lap_behind_color"])
        return QColor("#05070a")

    @staticmethod
    def _class_color(vehicle_class: str) -> str:
        normalized = vehicle_class.casefold().strip()
        if not normalized:
            return CLASS_COLORS[0]
        index = sum(ord(character) for character in normalized) % len(CLASS_COLORS)
        return CLASS_COLORS[index]

    def _track_transform(self, content: QRectF):
        points = self._active_track_points()
        if not points:
            return None
        xs = [point[0] for point in points]
        ys = [point[1] for point in points]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        width = max_x - min_x
        height = max_y - min_y
        if width <= 1.0 or height <= 1.0:
            return None

        padding_x = content.width() * MAP_PADDING_RATIO
        padding_y = content.height() * MAP_PADDING_RATIO
        area = content.adjusted(padding_x, padding_y, -padding_x, -padding_y)
        scale = min(area.width() / width, area.height() / height)
        offset_x = area.center().x() - (min_x + width / 2) * scale
        if self._uses_screen_y_direction():
            offset_y = area.center().y() - (min_y + height / 2) * scale
        else:
            offset_y = area.center().y() + (min_y + height / 2) * scale

        def transform(point: tuple[float, float]) -> QPointF:
            y = (
                point[1] * scale
                if self._uses_screen_y_direction()
                else -point[1] * scale
            )
            return QPointF(
                point[0] * scale + offset_x,
                y + offset_y,
            )

        return transform

    def _uses_screen_y_direction(self) -> bool:
        return self.track_map.game.casefold() == "f1_25"

    def _load_track_points(
        self,
        track_map: TrackMapData,
    ) -> tuple[tuple[float, float], ...]:
        if not track_map.track_name:
            self._loaded_track_name = ""
            return ()
        self._loaded_track_name = track_map.track_name
        path = self._track_file(track_map)
        try:
            with path.open("r", encoding="utf-8") as file:
                payload = json.load(file)
        except (OSError, json.JSONDecodeError):
            self._saved_track_lap_time = 0.0
            return ()
        if payload.get("version") != TRACK_MAP_VERSION:
            self._saved_track_lap_time = 0.0
            return ()
        if str(payload.get("game", "")).casefold() != track_map.game.casefold():
            self._saved_track_lap_time = 0.0
            return ()
        if str(payload.get("track_name", "")) != track_map.track_name:
            self._saved_track_lap_time = 0.0
            return ()
        points = payload.get("points")
        if not isinstance(points, list):
            self._saved_track_lap_time = 0.0
            return ()
        self._saved_track_lap_time = self._as_positive_float(
            payload.get("lap_time"),
        )
        loaded: list[tuple[float, float]] = []
        for point in points:
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                continue
            try:
                x = float(point[0])
                y = float(point[1])
            except (TypeError, ValueError):
                continue
            if x == x and y == y and abs(x) != float("inf") and abs(y) != float("inf"):
                loaded.append((x, y))
        if len(loaded) < MIN_TRACK_POINTS:
            self._saved_track_lap_time = 0.0
            return ()
        return tuple(loaded)

    def _save_track_points(
        self,
        track_map: TrackMapData,
        completed_lap_time: float = 0.0,
    ) -> None:
        if not track_map.track_name or len(self._track_points) < MIN_TRACK_POINTS:
            return
        path = self._track_file(track_map)
        lap_time = self._as_positive_float(completed_lap_time)
        payload = {
            "version": TRACK_MAP_VERSION,
            "game": track_map.game,
            "track_name": track_map.track_name,
            "track_key": self._track_key(track_map.track_name),
            "track_length": track_map.track_length,
            "lap_time": lap_time,
            "point_count": len(self._track_points),
            "points": [
                [round(point[0], 3), round(point[1], 3)]
                for point in self._track_points
            ],
        }
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("w", encoding="utf-8") as file:
                json.dump(payload, file, separators=(",", ":"))
            self._saved_track_lap_time = lap_time
        except OSError:
            return

    @staticmethod
    def _as_positive_float(value) -> float:
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return 0.0
        if not math.isfinite(number) or number <= 0:
            return 0.0
        return number

    def _track_file(self, track_map: TrackMapData | str) -> Path:
        if isinstance(track_map, str):
            game = "lmu"
            track_name = track_map
        else:
            game = self._game_key(track_map.game)
            track_name = track_map.track_name
        return self._storage_root / game / f"{self._track_key(track_name)}.json"

    @staticmethod
    def _game_key(game: str) -> str:
        normalized = re.sub(r"[^a-z0-9_]+", "-", game.casefold()).strip("-")
        return normalized or "unknown-game"

    @staticmethod
    def _track_key(track_name: str) -> str:
        normalized = re.sub(r"[^a-z0-9]+", "-", track_name.casefold()).strip("-")
        return normalized or "unknown-track"

    def _circle_track_length(self) -> float:
        if self.track_map.track_length > 0:
            return self.track_map.track_length
        return max(
            (vehicle.lap_distance for vehicle in self.track_map.vehicles),
            default=1.0,
        )

    def _vehicle_draw_order(self) -> tuple[TrackMapVehicle, ...]:
        return tuple(
            sorted(
                self.track_map.vehicles,
                key=lambda vehicle: (vehicle.is_player, vehicle.position),
            )
        )

    @staticmethod
    def _player_vehicle(track_map: TrackMapData) -> TrackMapVehicle | None:
        return next(
            (vehicle for vehicle in track_map.vehicles if vehicle.is_player),
            None,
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


def _distance(
    first: tuple[float, float],
    second: tuple[float, float],
) -> float:
    return math.hypot(second[0] - first[0], second[1] - first[1])


def _readable_text_color(background: QColor) -> QColor:
    brightness = (
        background.red() * 0.299
        + background.green() * 0.587
        + background.blue() * 0.114
    )
    return QColor("#05070a" if brightness > 145 else "#ffffff")
