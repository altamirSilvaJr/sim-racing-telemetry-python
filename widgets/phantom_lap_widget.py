"""Phantom lap comparison widget."""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import datetime
import json
import logging
import math
from pathlib import Path
import re
import time
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from telemetry.models import TelemetryData, TrackMapVehicle
from widgets.base_widget import BaseWidget, background_css, border_css


DEFAULT_STORAGE_ROOT = Path(__file__).resolve().parent.parent / "config" / "phantom_laps"
PHANTOM_DEBUG_LOG_PATH = (
    Path(__file__).resolve().parent.parent / "logs" / "phantom_lap_debug.log"
)
MIN_REFERENCE_SAMPLES = 30
MAX_RECORDING_SAMPLES = 900
PHANTOM_LOG_INTERVAL_SECONDS = 1.0
DEFAULT_LAP_GRAPH_WIDTH = 620
LOGGER = logging.getLogger(__name__)


def write_phantom_debug(message: str, *args: object) -> None:
    LOGGER.info(message, *args)
    text = message % args if args else message
    try:
        PHANTOM_DEBUG_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with PHANTOM_DEBUG_LOG_PATH.open("a", encoding="utf-8") as handle:
            handle.write(
                f"{datetime.now().isoformat(timespec='milliseconds')} "
                f"{text}\n"
            )
    except OSError:
        LOGGER.exception("Unable to write Phantom Lap debug log")


@dataclass(frozen=True, slots=True)
class PhantomLapSample:
    sample_time: float
    progress: float
    throttle: float
    brake: float
    speed_kph: float
    steering_angle_degrees: float
    gear: int


class PhantomLapWidget(BaseWidget):
    """Compare the current lap against a saved reference lap."""

    widget_id = "phantom_lap_widget"

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        storage_root: Path | None = None,
    ) -> None:
        super().__init__(parent)
        self._storage_root = storage_root or DEFAULT_STORAGE_ROOT
        self._reference_samples: list[PhantomLapSample] = []
        self._current_samples: list[PhantomLapSample] = []
        self._session_key: tuple[str, str, int] | None = None
        self._recording_lap: int | None = None
        self._recording_valid = True
        self._track_length = 0.0
        self._track_name = ""
        self._last_log_at = 0.0
        self._last_missing_player_log_at = 0.0
        self._last_invalid_length_log_at = 0.0
        self.setObjectName("phantomLapWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumSize(360, 190)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.apply_customization({})
        self._debug(
            "widget initialized storage_root=%s debug_log=%s",
            self._storage_root,
            PHANTOM_DEBUG_LOG_PATH,
        )

    def customization_defaults(self) -> dict[str, Any]:
        return {
            **super().customization_defaults(),
            "reference_throttle_color": "#20d98b",
            "current_throttle_color": "#20d98b",
            "reference_brake_color": "#f85149",
            "current_brake_color": "#f85149",
            "reference_speed_color": "#2dd4ff",
            "current_speed_color": "#58a6ff",
            "gear_color": "#f0f6fc",
            "cursor_color": "#c9d1d9",
            "auto_save_reference": True,
            "lap_graph_width": DEFAULT_LAP_GRAPH_WIDTH,
        }

    def apply_customization(self, customization: dict[str, Any]) -> None:
        super().apply_customization(customization)
        self._customization["auto_save_reference"] = bool(
            self._customization["auto_save_reference"]
        )
        self._customization["lap_graph_width"] = min(
            1400,
            max(320, int(self._customization["lap_graph_width"])),
        )
        self._apply_graph_width()
        self.update()

    def _apply_customization(self) -> None:
        background = background_css(
            self._customization["background_color"],
            self._customization["background_opacity"],
        )
        border = border_css(self._customization["show_border"])
        self.setStyleSheet(
            "QWidget#phantomLapWidget {"
            f"background: {background};"
            f"border: {border};"
            "}"
        )
        self.update()

    def update_data(self, telemetry: TelemetryData) -> None:
        if telemetry.track_map.game not in {"lmu", "preview"}:
            return
        self._sync_session(telemetry)
        sample = self._sample_from_telemetry(telemetry)
        if sample is None:
            self.update()
            return
        self._record_sample(telemetry, sample)
        self.update()

    def _sync_session(self, telemetry: TelemetryData) -> None:
        key = (
            telemetry.track_map.game,
            telemetry.track_map.track_name,
            telemetry.track_map.session_id,
        )
        if key == self._session_key:
            return
        self._session_key = key
        self._current_samples.clear()
        self._recording_lap = None
        self._recording_valid = True
        self._track_name = telemetry.track_map.track_name
        self._track_length = max(0.0, telemetry.track_map.track_length)
        self._reference_samples = self._load_reference(
            telemetry.track_map.game,
            telemetry.track_map.track_name,
        )
        self._debug(
            "Phantom Lap session synced: game=%s track=%r session_id=%s "
            "track_length=%.3f vehicles=%s reference_samples=%s",
            telemetry.track_map.game,
            telemetry.track_map.track_name,
            telemetry.track_map.session_id,
            telemetry.track_map.track_length,
            len(telemetry.track_map.vehicles),
            len(self._reference_samples),
        )

    def _sample_from_telemetry(
        self,
        telemetry: TelemetryData,
    ) -> PhantomLapSample | None:
        player = next(
            (
                vehicle
                for vehicle in telemetry.track_map.vehicles
                if vehicle.is_player
            ),
            None,
        )
        if player is None:
            self._log_missing_player(telemetry)
            return None
        track_length = max(self._track_length, telemetry.track_map.track_length)
        if track_length <= 1.0:
            track_length = self._track_length_from_player(player)
        self._track_length = max(self._track_length, track_length)
        if track_length <= 1.0:
            self._log_invalid_track_length(telemetry, player, track_length)
            return None
        progress = min(1.0, max(0.0, player.lap_distance / track_length))
        sample = PhantomLapSample(
            sample_time=self._sample_time(telemetry),
            progress=progress,
            throttle=min(1.0, max(0.0, telemetry.throttle)),
            brake=min(1.0, max(0.0, telemetry.brake)),
            speed_kph=max(0.0, float(telemetry.speed_kph)),
            steering_angle_degrees=float(telemetry.steering_angle_degrees),
            gear=int(telemetry.gear),
        )
        self._log_sample_state(telemetry, player, sample, track_length)
        return sample

    @staticmethod
    def _track_length_from_player(player: TrackMapVehicle) -> float:
        if player.total_laps <= 0:
            return 0.0
        return max(0.0, player.lap_distance)

    def _record_sample(
        self,
        telemetry: TelemetryData,
        sample: PhantomLapSample,
    ) -> None:
        lap = max(0, telemetry.track_map.lap_number)
        if self._recording_lap is None:
            self._recording_lap = lap
            self._debug(
                "Phantom Lap started recording: lap=%s track=%r",
                lap,
                self._track_name,
            )
        if lap != self._recording_lap:
            self._debug(
                "Phantom Lap lap changed: previous_lap=%s new_lap=%s "
                "samples=%s valid=%s",
                self._recording_lap,
                lap,
                len(self._current_samples),
                self._recording_valid,
            )
            self._finish_recording_lap()
            self._current_samples.clear()
            self._recording_lap = lap
            self._recording_valid = True

        sample = self._smooth_transient_neutral(sample, self._current_samples)
        if self._recording_valid and not telemetry.track_map.lap_valid:
            self._debug(
                "Phantom Lap current lap marked invalid: lap=%s samples=%s",
                lap,
                len(self._current_samples),
            )
        self._recording_valid = self._recording_valid and telemetry.track_map.lap_valid
        if self._current_samples and sample.progress < self._current_samples[-1].progress:
            self._debug(
                "Phantom Lap progress wrapped: lap=%s previous_progress=%.4f "
                "new_progress=%.4f samples=%s valid=%s",
                lap,
                self._current_samples[-1].progress,
                sample.progress,
                len(self._current_samples),
                self._recording_valid,
            )
            self._finish_recording_lap()
            self._current_samples.clear()
            self._recording_valid = telemetry.track_map.lap_valid

        if (
            self._current_samples
            and abs(sample.progress - self._current_samples[-1].progress) < 0.001
        ):
            self._current_samples[-1] = sample
        else:
            if (
                self._current_samples
                and sample.sample_time <= self._current_samples[-1].sample_time
            ):
                sample = replace(
                    sample,
                    sample_time=self._current_samples[-1].sample_time + 0.05,
                )
            self._current_samples.append(sample)
        if len(self._current_samples) > MAX_RECORDING_SAMPLES:
            self._current_samples = self._current_samples[-MAX_RECORDING_SAMPLES:]

    def _finish_recording_lap(self) -> None:
        if not self._customization["auto_save_reference"]:
            self._debug("Phantom Lap did not save: auto_save_reference disabled")
            return
        if self._session_key is None or self._session_key[0] != "lmu":
            self._debug(
                "Phantom Lap did not save: unsupported save game=%s",
                self._session_key[0] if self._session_key is not None else None,
            )
            return
        if not self._recording_valid:
            self._debug(
                "Phantom Lap did not save: lap invalid samples=%s",
                len(self._current_samples),
            )
            return
        if len(self._current_samples) < MIN_REFERENCE_SAMPLES:
            self._debug(
                "Phantom Lap did not save: not enough samples samples=%s "
                "minimum=%s",
                len(self._current_samples),
                MIN_REFERENCE_SAMPLES,
            )
            return
        if not self._track_name:
            self._debug("Phantom Lap did not save: missing track name")
            return
        self._reference_samples = list(self._current_samples)
        self._save_reference()

    def _load_reference(self, game: str, track_name: str) -> list[PhantomLapSample]:
        path = self._reference_path(game, track_name)
        if not path.exists():
            self._debug("Phantom Lap reference not found: path=%s", path)
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            samples = data.get("samples", ())
            loaded = [
                PhantomLapSample(
                    progress=float(item["progress"]),
                    sample_time=float(
                        item.get("sample_time", item.get("lap_time", 0.0))
                    ),
                    throttle=float(item["throttle"]),
                    brake=float(item["brake"]),
                    speed_kph=float(item["speed_kph"]),
                    steering_angle_degrees=float(
                        item.get("steering_angle_degrees", 0.0)
                    ),
                    gear=int(item.get("gear", 0)),
                )
                for item in samples
            ]
            loaded = self._smooth_reference_gears(
                self._normalize_reference_times(loaded)
            )
            self._debug(
                "Phantom Lap reference loaded: path=%s samples=%s",
                path,
                len(loaded),
            )
            return loaded
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
            LOGGER.exception("Phantom Lap failed to load reference: path=%s", path)
            self._debug("Phantom Lap failed to load reference: path=%s", path)
            return []

    def _save_reference(self) -> None:
        path = self._reference_path("lmu", self._track_name)
        payload = {
            "version": 1,
            "game": "lmu",
            "track_name": self._track_name,
            "track_length": self._track_length,
            "samples": [asdict(sample) for sample in self._reference_samples],
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(payload, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        self._debug(
            "Phantom Lap reference saved: path=%s samples=%s track_length=%.3f",
            path,
            len(self._reference_samples),
            self._track_length,
        )

    def _log_missing_player(self, telemetry: TelemetryData) -> None:
        now = time.monotonic()
        if now - self._last_missing_player_log_at < PHANTOM_LOG_INTERVAL_SECONDS:
            return
        self._last_missing_player_log_at = now
        self._debug(
            "Phantom Lap sample skipped: player not found game=%s track=%r "
            "session_id=%s lap=%s vehicles=%s positions=%s",
            telemetry.track_map.game,
            telemetry.track_map.track_name,
            telemetry.track_map.session_id,
            telemetry.track_map.lap_number,
            len(telemetry.track_map.vehicles),
            [
                (vehicle.driver_name, vehicle.position, vehicle.is_player)
                for vehicle in telemetry.track_map.vehicles[:8]
            ],
        )

    def _log_invalid_track_length(
        self,
        telemetry: TelemetryData,
        player: TrackMapVehicle,
        track_length: float,
    ) -> None:
        now = time.monotonic()
        if now - self._last_invalid_length_log_at < PHANTOM_LOG_INTERVAL_SECONDS:
            return
        self._last_invalid_length_log_at = now
        self._debug(
            "Phantom Lap sample skipped: invalid track length game=%s track=%r "
            "session_id=%s lap=%s track_length=%.3f telemetry_track_length=%.3f "
            "player_lap_distance=%.3f player_total_laps=%s",
            telemetry.track_map.game,
            telemetry.track_map.track_name,
            telemetry.track_map.session_id,
            telemetry.track_map.lap_number,
            track_length,
            telemetry.track_map.track_length,
            player.lap_distance,
            player.total_laps,
        )

    def _log_sample_state(
        self,
        telemetry: TelemetryData,
        player: TrackMapVehicle,
        sample: PhantomLapSample,
        track_length: float,
    ) -> None:
        now = time.monotonic()
        if now - self._last_log_at < PHANTOM_LOG_INTERVAL_SECONDS:
            return
        self._last_log_at = now
        self._debug(
            "Phantom Lap sample: game=%s track=%r session_id=%s lap=%s "
            "lap_valid=%s progress=%.4f lap_distance=%.3f track_length=%.3f "
            "throttle=%.3f brake=%.3f speed=%.1f gear=%s current_samples=%s "
            "reference_samples=%s recording_lap=%s recording_valid=%s",
            telemetry.track_map.game,
            telemetry.track_map.track_name,
            telemetry.track_map.session_id,
            telemetry.track_map.lap_number,
            telemetry.track_map.lap_valid,
            sample.progress,
            player.lap_distance,
            track_length,
            sample.throttle,
            sample.brake,
            sample.speed_kph,
            sample.gear,
            len(self._current_samples),
            len(self._reference_samples),
            self._recording_lap,
            self._recording_valid,
        )

    def _debug(self, message: str, *args: object) -> None:
        write_phantom_debug(message, *args)

    def _reference_path(self, game: str, track_name: str) -> Path:
        return self._storage_root / game / f"{self._slug(track_name)}.json"

    @staticmethod
    def _normalize_reference_times(
        samples: list[PhantomLapSample],
    ) -> list[PhantomLapSample]:
        if len(samples) < 2:
            return samples
        strictly_increasing = all(
            current.sample_time > previous.sample_time
            for previous, current in zip(samples, samples[1:])
        )
        if strictly_increasing:
            return samples
        return [
            replace(sample, sample_time=index * 0.05)
            for index, sample in enumerate(samples)
        ]

    @staticmethod
    def _smooth_transient_neutral(
        sample: PhantomLapSample,
        previous_samples: list[PhantomLapSample],
    ) -> PhantomLapSample:
        if not previous_samples or sample.gear != 0:
            return sample
        previous_gear = previous_samples[-1].gear
        if previous_gear <= 1:
            return sample
        return replace(sample, gear=previous_gear)

    @classmethod
    def _smooth_reference_gears(
        cls,
        samples: list[PhantomLapSample],
    ) -> list[PhantomLapSample]:
        smoothed: list[PhantomLapSample] = []
        for sample in samples:
            smoothed.append(cls._smooth_transient_neutral(sample, smoothed))
        return smoothed

    @staticmethod
    def _slug(value: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
        return slug or "unknown-track"

    @staticmethod
    def _sample_time(telemetry: TelemetryData) -> float:
        if telemetry.current_lap_time > 0.0:
            return float(telemetry.current_lap_time)
        return float(telemetry.timestamp)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            margin = 10.0
            header_height = 22.0
            graph_title_height = 18.0
            gap = 8.0
            content_width = min(
                max(1.0, self.width() - margin * 2),
                float(self._customization["lap_graph_width"]),
            )
            left = margin + max(
                0.0,
                (self.width() - margin * 2 - content_width) / 2,
            )
            graph_height = max(
                54.0,
                (
                    self.height()
                    - margin * 2
                    - header_height
                    - graph_title_height * 2
                    - gap
                )
                / 2,
            )

            self._draw_header(
                painter,
                QRectF(left, margin, content_width, header_height),
            )
            pedal_title = QRectF(
                left,
                margin + header_height,
                content_width,
                graph_title_height,
            )
            pedals = QRectF(
                left,
                pedal_title.bottom(),
                content_width,
                graph_height,
            )
            speed_title = QRectF(
                left,
                pedals.bottom() + gap,
                content_width,
                graph_title_height,
            )
            speed = QRectF(
                left,
                speed_title.bottom(),
                content_width,
                graph_height,
            )
            self._draw_graph_title(painter, pedal_title, "THROTTLE / BRAKE")
            self._draw_pedal_graph(painter, pedals)
            self._draw_graph_title(painter, speed_title, "SPEED / GEAR")
            self._draw_speed_graph(painter, speed)
            self._draw_cursor(painter, pedals, speed)
        finally:
            painter.end()

    def _draw_header(self, painter: QPainter, rect: QRectF) -> None:
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(10, round(rect.height() * 0.56)))
        painter.setFont(font)
        painter.setPen(QColor(self._customization["text_color"]))
        status = "REFERENCE LOADED" if self._reference_samples else "RECORDING"
        painter.drawText(
            rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"PHANTOM LAP  |  {status}",
        )

    def _draw_pedal_graph(self, painter: QPainter, rect: QRectF) -> None:
        self._draw_graph_background(painter, rect)
        self._draw_series(
            painter,
            rect,
            self._reference_samples,
            "throttle",
            self._reference_color(
                QColor(self._customization["reference_throttle_color"])
            ),
        )
        self._draw_series(
            painter,
            rect,
            self._reference_samples,
            "brake",
            self._reference_color(QColor(self._customization["reference_brake_color"])),
        )
        self._draw_series(
            painter,
            rect,
            self._current_samples,
            "throttle",
            QColor(self._customization["current_throttle_color"]),
        )
        self._draw_series(
            painter,
            rect,
            self._current_samples,
            "brake",
            QColor(self._customization["current_brake_color"]),
        )

    def _draw_speed_graph(self, painter: QPainter, rect: QRectF) -> None:
        self._draw_graph_background(painter, rect)
        self._draw_speed_series(
            painter,
            rect,
            self._reference_samples,
            self._reference_color(QColor(self._customization["reference_speed_color"])),
        )
        self._draw_speed_series(
            painter,
            rect,
            self._current_samples,
            QColor(self._customization["current_speed_color"]),
        )
        self._draw_gear_grid(painter, rect)
        self._draw_gear_series(
            painter,
            rect,
            self._reference_samples,
            self._reference_color(QColor(self._customization["gear_color"])),
        )
        self._draw_gear_series(
            painter,
            rect,
            self._current_samples,
            QColor(self._customization["gear_color"]),
        )

    def _draw_graph_background(
        self,
        painter: QPainter,
        rect: QRectF,
    ) -> None:
        painter.save()
        background = QColor("#0d1117")
        painter.setPen(QPen(QColor("#30363d"), 1.0))
        painter.setBrush(background)
        painter.drawRoundedRect(rect, 6.0, 6.0)
        painter.restore()

        grid = QColor("#30363d")
        grid.setAlpha(110)
        painter.setPen(QPen(grid, 1.0))
        for fraction in (0.25, 0.5, 0.75):
            y = rect.top() + rect.height() * fraction
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))

    def _draw_graph_title(
        self,
        painter: QPainter,
        rect: QRectF,
        label: str,
    ) -> None:
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(9, round(rect.height() * 0.58)))
        painter.setFont(font)
        painter.setPen(QColor("#c9d1d9"))
        painter.drawText(
            rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            label,
        )

    def _draw_series(
        self,
        painter: QPainter,
        rect: QRectF,
        samples: list[PhantomLapSample],
        attribute: str,
        color: QColor,
    ) -> None:
        points = self._lap_points(
            rect,
            samples,
            lambda sample: float(getattr(sample, attribute)),
        )
        self._draw_polyline(painter, points, color, 2.0)

    def _draw_speed_series(
        self,
        painter: QPainter,
        rect: QRectF,
        samples: list[PhantomLapSample],
        color: QColor,
    ) -> None:
        points = self._lap_points(
            rect,
            samples,
            lambda sample: sample.speed_kph / 350.0,
        )
        self._draw_polyline(painter, points, color, 2.0)

    def _draw_gear_grid(
        self,
        painter: QPainter,
        rect: QRectF,
    ) -> None:
        max_gear = self._max_gear()
        if max_gear <= 0:
            return
        grid = QColor(self._customization["gear_color"])
        grid.setAlpha(38)
        painter.setPen(QPen(grid, 1.0))
        for gear in range(max_gear + 1):
            y = self._gear_y(rect, gear, max_gear)
            painter.drawLine(
                QPointF(rect.left() + 4.0, y),
                QPointF(rect.right() - 4.0, y),
            )

    def _draw_gear_series(
        self,
        painter: QPainter,
        rect: QRectF,
        samples: list[PhantomLapSample],
        color: QColor,
    ) -> None:
        max_gear = self._max_gear()
        if max_gear <= 0:
            return
        points = self._lap_points(
            rect,
            samples,
            lambda sample: sample.gear / max_gear,
        )
        self._draw_polyline(painter, points, color, 1.8)

    def _draw_cursor(
        self,
        painter: QPainter,
        pedals: QRectF,
        speed: QRectF,
    ) -> None:
        if not self._current_samples:
            return
        progress = self._current_samples[-1].progress
        x = pedals.left() + pedals.width() * min(1.0, max(0.0, progress))
        painter.setPen(QPen(QColor(self._customization["cursor_color"]), 1.2))
        painter.drawLine(QPointF(x, pedals.top()), QPointF(x, speed.bottom()))

    def _lap_points(
        self,
        rect: QRectF,
        samples: list[PhantomLapSample],
        value_getter,
    ) -> list[QPointF]:
        if len(samples) < 2:
            return []
        points: list[QPointF] = []
        for sample in samples:
            points.append(
                QPointF(
                    rect.left()
                    + rect.width() * min(1.0, max(0.0, sample.progress)),
                    self._value_y(rect, min(1.0, max(0.0, value_getter(sample)))),
                )
            )
        return points

    def _max_gear(self) -> int:
        return max(
            [0]
            + [sample.gear for sample in self._reference_samples]
            + [sample.gear for sample in self._current_samples]
        )

    @staticmethod
    def _value_y(rect: QRectF, value: float) -> float:
        inner = max(1.0, rect.height() - 18.0)
        return rect.bottom() - 9.0 - value * inner

    def _gear_y(self, rect: QRectF, gear: int, max_gear: int) -> float:
        return self._value_y(rect, gear / max_gear)

    @staticmethod
    def _reference_color(color: QColor) -> QColor:
        lighter = color.lighter(145)
        lighter.setAlpha(170)
        return lighter

    def _apply_graph_width(self) -> None:
        width = int(self._customization["lap_graph_width"]) + 20
        self.setMinimumWidth(width)
        window = self.window()
        if window is not None and window is not self:
            geometry = window.geometry()
            if geometry.width() != width:
                window.resize(width, geometry.height())

    @staticmethod
    def _draw_polyline(
        painter: QPainter,
        points: list[QPointF],
        color: QColor,
        width: float,
    ) -> None:
        if len(points) < 2:
            return
        painter.save()
        painter.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath(points[0])
        for point in points[1:]:
            path.lineTo(point)
        painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine))
        painter.drawPath(path)
        painter.restore()

    def serialize(self) -> dict[str, Any]:
        geometry = self.geometry()
        return {
            "widget_id": self.widget_id,
            "x": geometry.x(),
            "y": geometry.y(),
            "width": geometry.width(),
            "height": geometry.height(),
            "visible": self.isVisible(),
            "customization": self.customization(),
        }

    def deserialize(self, state: dict[str, Any]) -> None:
        self.setGeometry(
            int(state.get("x", self.x())),
            int(state.get("y", self.y())),
            int(state.get("width", self.width())),
            int(state.get("height", self.height())),
        )
        self.apply_customization(state.get("customization", {}))
