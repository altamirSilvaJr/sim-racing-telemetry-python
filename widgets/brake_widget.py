"""Brake and throttle telemetry widget."""

from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Any

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap, QResizeEvent
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLayout,
    QProgressBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from telemetry.models import TelemetryData
from widgets.base_widget import BaseWidget, background_css, border_css
from widgets.gear_rpm_widget import (
    ARC_SPAN_ANGLE,
    ARC_START_ANGLE,
    LED_COUNT,
    SHIFT_WARNING_THRESHOLD,
)


MAX_POINTS = 300
PLOT_BACKGROUND_COLOR = "#161b22"
GRID_LEVELS = (0.2, 0.4, 0.6, 0.8, 1.0)
DEFAULT_COMPONENT_WIDTH = 570.0
STEERING_ICON = (
    Path(__file__).resolve().parent.parent
    / "images"
    / "icons"
    / "steering-auto-car-turn-vehicle-svgrepo-com.svg"
)


class _RpmIndicatorMixin:
    def _rpm_color(self, progress: float) -> QColor:
        if progress < 0.7:
            return QColor(self._customization["rpm_low_color"])
        if progress < 0.9:
            return QColor(self._customization["rpm_mid_color"])
        return QColor(self._customization["rpm_high_color"])

    def _led_color(self, index: int) -> QColor:
        distance_from_edge = min(index, LED_COUNT - 1 - index)
        if distance_from_edge < 2:
            key = "rpm_low_color"
        elif distance_from_edge < 4:
            key = "rpm_mid_color"
        else:
            key = "rpm_high_color"
        return QColor(self._customization[key])

    def _lit_led_indices(self, rpm_warning_percent: int) -> set[int]:
        pair_count = LED_COUNT // 2
        lit_pair_count = round(rpm_warning_percent / 100 * pair_count)
        lit_indices: set[int] = set()
        for index in range(lit_pair_count):
            lit_indices.add(index)
            lit_indices.add(LED_COUNT - 1 - index)
        return lit_indices

    @staticmethod
    def _draw_neon_arc(
        painter: QPainter,
        rect: QRectF,
        color: QColor,
        arc_width: float,
        span: int,
    ) -> None:
        for width_factor, alpha in ((3.1, 24), (2.0, 58), (1.35, 105)):
            glow = QColor(color)
            glow.setAlpha(min(color.alpha(), alpha))
            painter.setPen(
                QPen(
                    glow,
                    arc_width * width_factor,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            painter.drawArc(rect, ARC_START_ANGLE * 16, span)

        painter.setPen(
            QPen(
                color,
                arc_width,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        painter.drawArc(rect, ARC_START_ANGLE * 16, span)

    @staticmethod
    def _draw_neon_led(
        painter: QPainter,
        rect: QRectF,
        color: QColor,
    ) -> None:
        for expansion, alpha in (
            (rect.width() * 0.65, 28),
            (rect.width() * 0.38, 62),
            (rect.width() * 0.18, 115),
        ):
            glow = QColor(color)
            glow.setAlpha(alpha)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(
                rect.adjusted(
                    -expansion,
                    -expansion,
                    expansion,
                    expansion,
                )
            )

        painter.setBrush(color)
        painter.drawEllipse(rect)
        core = QColor(color).lighter(145)
        core.setAlpha(220)
        core_size = rect.width() * 0.34
        painter.setBrush(core)
        painter.drawEllipse(
            QRectF(
                rect.center().x() - core_size / 2,
                rect.center().y() - core_size / 2,
                core_size,
                core_size,
            )
        )


class _BrakeGearDisplay(QWidget, _RpmIndicatorMixin):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.gear = 0
        self.suggested_gear = 0
        self.rpm_warning_percent = 0
        self._blink_visible = True
        self._customization: dict[str, Any] = {}
        self.setMinimumSize(0, 0)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

    def apply_customization(self, customization: dict[str, Any]) -> None:
        self._customization = customization
        self.update()

    def update_state(
        self,
        gear: int,
        suggested_gear: int,
        rpm_warning_percent: int,
        blink_visible: bool,
    ) -> None:
        self.gear = gear
        self.suggested_gear = suggested_gear
        self.rpm_warning_percent = rpm_warning_percent
        self._blink_visible = blink_visible
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        margin = max(3.0, min(self.width(), self.height()) * 0.06)
        size = max(1.0, min(self.width(), self.height()) - margin * 2)
        circle = QRectF(
            (self.width() - size) / 2,
            (self.height() - size) / 2,
            size,
            size,
        )
        arc_width = max(3.0, size * 0.065)
        self._draw_gear_arc(painter, circle, arc_width)
        self._draw_gear(painter, circle)
        self._draw_suggested_gear(painter, circle, arc_width)

    def _draw_gear_arc(
        self,
        painter: QPainter,
        circle: QRectF,
        arc_width: float,
    ) -> None:
        arc_rect = circle.adjusted(
            arc_width / 2,
            arc_width / 2,
            -arc_width / 2,
            -arc_width / 2,
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(
                QColor("#30363d"),
                arc_width,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        painter.drawArc(arc_rect, ARC_START_ANGLE * 16, ARC_SPAN_ANGLE * 16)

        progress = self.rpm_warning_percent / 100.0
        if progress <= 0:
            return
        color = self._rpm_color(progress)
        if (
            self.rpm_warning_percent >= SHIFT_WARNING_THRESHOLD
            and not self._blink_visible
        ):
            color.setAlpha(45)
        self._draw_neon_arc(
            painter,
            arc_rect,
            color,
            arc_width,
            round(ARC_SPAN_ANGLE * progress * 16),
        )

    def _draw_gear(self, painter: QPainter, circle: QRectF) -> None:
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(18, round(circle.height() * 0.48)))
        painter.setFont(font)
        painter.setPen(QColor(self._customization["text_color"]))
        painter.drawText(
            circle,
            Qt.AlignmentFlag.AlignCenter,
            BrakeThrottleWidget._format_gear(self.gear),
        )

    def _draw_suggested_gear(
        self,
        painter: QPainter,
        circle: QRectF,
        arc_width: float,
    ) -> None:
        if not 1 <= self.suggested_gear <= 8:
            return
        if self.suggested_gear == self.gear:
            return

        increasing = self.suggested_gear > self.gear
        color = QColor("#20d98b" if increasing else "#ff4d57")
        badge = self._suggested_gear_badge_rect(circle)
        expansion = max(3.0, arc_width * 0.8)
        painter.setPen(Qt.PenStyle.NoPen)
        glow = QColor(color)
        glow.setAlpha(70)
        painter.setBrush(glow)
        painter.drawEllipse(
            badge.adjusted(-expansion, -expansion, expansion, expansion)
        )
        painter.setBrush(color)
        painter.drawEllipse(badge)

        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(max(9, round(badge.width() * 0.55)))
        painter.setFont(font)
        painter.setPen(QColor("#111318"))
        painter.drawText(
            badge,
            Qt.AlignmentFlag.AlignCenter,
            str(self.suggested_gear),
        )

    @staticmethod
    def _suggested_gear_badge_rect(circle: QRectF) -> QRectF:
        diameter = max(14.0, circle.width() * 0.23)
        vertical_offset = 20.0 * (circle.width() / 130.0)
        return QRectF(
            circle.right() - diameter * 0.92,
            circle.bottom() - diameter - vertical_offset,
            diameter,
            diameter,
        )


class _BrakeRpmLedStrip(QWidget, _RpmIndicatorMixin):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.rpm_warning_percent = 0
        self._blink_visible = True
        self._customization: dict[str, Any] = {}
        self.setMinimumSize(0, 12)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

    def apply_customization(self, customization: dict[str, Any]) -> None:
        self._customization = customization
        self.update()

    def update_state(
        self,
        rpm_warning_percent: int,
        blink_visible: bool,
    ) -> None:
        self.rpm_warning_percent = rpm_warning_percent
        self._blink_visible = blink_visible
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        inset = max(2.0, float(self._customization["rpm_led_margin"]))
        area = QRectF(0, 0, self.width(), self.height()).adjusted(
            inset,
            0,
            -inset,
            0,
        )
        diameter = min(
            float(self._customization["rpm_led_size"]),
            max(1.0, area.height() * 0.78),
        )
        if diameter <= 0:
            return
        gap = float(self._customization["rpm_led_spacing"])
        total_width = diameter * LED_COUNT + gap * (LED_COUNT - 1)
        if total_width > area.width():
            scale = area.width() / total_width
            diameter *= scale
            gap *= scale
            total_width = area.width()
        start_x = area.left() + max(0.0, (area.width() - total_width) / 2)
        lit_indices = self._lit_led_indices(self.rpm_warning_percent)
        warning_hidden = (
            self.rpm_warning_percent >= SHIFT_WARNING_THRESHOLD
            and not self._blink_visible
        )
        y = area.center().y() - diameter / 2
        for index in range(LED_COUNT):
            x = start_x + index * (diameter + gap)
            rect = QRectF(x, y, diameter, diameter)
            if index in lit_indices and not warning_hidden:
                self._draw_neon_led(painter, rect, self._led_color(index))
            else:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#30363d"))
                painter.drawEllipse(rect)


class BrakeThrottleWidget(BaseWidget):
    """Display current pedal input and a fixed-size recent history."""

    widget_id = "brake_throttle_widget"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.throttle_history: deque[float] = deque(maxlen=MAX_POINTS)
        self.brake_history: deque[float] = deque(maxlen=MAX_POINTS)
        self._steering_angle_degrees = 0.0
        self._steering_rotation_degrees = 0.0
        self._gear = 0
        self._suggested_gear = 0
        self._rpm_warning_percent = 0
        self._blink_visible = True
        self._component_width_initialized = False
        self._component_preferred_width = DEFAULT_COMPONENT_WIDTH

        self.setObjectName("brakeThrottleWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        root = QVBoxLayout(self)
        root.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        root.setContentsMargins(10, 8, 10, 10)
        root.setSpacing(6)

        self.title_label = QLabel("BRAKE / THROTTLE", self)
        self.title_label.setStyleSheet("font-size: 12px; font-weight: 700;")
        root.addWidget(self.title_label)
        self.title_separator = self.create_separator()
        root.addWidget(self.title_separator)

        self.plot = pg.PlotWidget(self, background="#161b22")
        self.plot.setMenuEnabled(False)
        self.plot.setMouseEnabled(x=False, y=False)
        self.plot.hideButtons()
        self.plot.setYRange(0.0, 1.02, padding=0)
        self.plot.setXRange(0, MAX_POINTS - 1, padding=0)
        self.plot.getPlotItem().hideAxis("bottom")
        self.plot.getPlotItem().hideAxis("left")

        self.grid_lines = [
            pg.InfiniteLine(
                pos=level,
                angle=0,
                movable=False,
                pen=pg.mkPen("#30363d", width=1),
            )
            for level in GRID_LEVELS
        ]
        for grid_line in self.grid_lines:
            self.plot.addItem(grid_line, ignoreBounds=True)

        self.throttle_curve = self.plot.plot(
            pen=pg.mkPen("#2ea043", width=1),
            connect="all",
            antialias=False,
        )
        self.brake_curve = self.plot.plot(
            pen=pg.mkPen("#f85149", width=1),
            connect="all",
            antialias=False,
        )
        self._blink_timer = QTimer(self)
        self._blink_timer.setInterval(180)
        self._blink_timer.timeout.connect(self._toggle_blink)

        self.rpm_leds = _BrakeRpmLedStrip(self)
        self.rpm_leds.setObjectName("inputRpmLeds")
        root.addWidget(self.rpm_leds)

        content = QHBoxLayout()
        content.setSpacing(5)
        content.addWidget(self.plot, stretch=1)

        bars = QHBoxLayout()
        bars.setSpacing(8)
        self.throttle_bar, self.throttle_value = self._build_bar(
            "THROTTLE",
            "#2ea043",
        )
        self.brake_bar, self.brake_value = self._build_bar("BRAKE", "#f85149")

        self.throttle_column = self._build_bar_column(
            "THROTTLE",
            self.throttle_bar,
            self.throttle_value,
        )
        self.brake_column = self._build_bar_column(
            "BRAKE",
            self.brake_bar,
            self.brake_value,
        )
        bars.addWidget(self.throttle_column)
        bars.addWidget(self.brake_column)
        content.addLayout(bars)
        content.addWidget(self._build_driving_state())
        root.addLayout(content, stretch=1)
        self.apply_customization({})

    def customization_defaults(self) -> dict[str, Any]:
        return {
            **super().customization_defaults(),
            "throttle_line_color": "#2ea043",
            "brake_line_color": "#f85149",
            "line_width": 1,
            "show_title": True,
            "show_graph": True,
            "show_throttle": True,
            "show_brake": True,
            "show_gear": True,
            "show_rpm_leds": True,
            "show_steering": True,
            "show_speed": True,
            "graph_width": 250,
            "throttle_width": 50,
            "throttle_bar_width": 18,
            "brake_width": 50,
            "brake_bar_width": 18,
            "gear_size": 88,
            "rpm_led_size": 10,
            "rpm_led_spacing": 8,
            "rpm_led_height": 18,
            "rpm_led_margin": 10,
            "steering_size": 88,
            "speed_width": 90,
            "speed_font_size": 13,
            "rpm_low_color": "#20d98b",
            "rpm_mid_color": "#f2c94c",
            "rpm_high_color": "#ff4d57",
        }

    def apply_customization(self, customization: dict[str, Any]) -> None:
        previous_width = self._component_preferred_width
        previous_scale = (
            self.width() / previous_width
            if self._component_width_initialized and previous_width > 0
            else 1.0
        )
        super().apply_customization(customization)
        self._customization["line_width"] = min(
            8,
            max(1, int(self._customization["line_width"])),
        )
        for key in (
            "show_title",
            "show_graph",
            "show_throttle",
            "show_brake",
            "show_gear",
            "show_rpm_leds",
            "show_steering",
            "show_speed",
        ):
            self._customization[key] = bool(self._customization[key])
        for key, minimum, maximum in (
            ("graph_width", 120, 520),
            ("throttle_width", 32, 120),
            ("throttle_bar_width", 8, 48),
            ("brake_width", 32, 120),
            ("brake_bar_width", 8, 48),
            ("gear_size", 36, 160),
            ("rpm_led_size", 4, 28),
            ("rpm_led_spacing", 0, 36),
            ("rpm_led_height", 8, 56),
            ("rpm_led_margin", 0, 48),
            ("steering_size", 36, 160),
            ("speed_width", 50, 180),
            ("speed_font_size", 8, 36),
        ):
            self._customization[key] = min(
                maximum,
                max(minimum, int(self._customization[key])),
            )
        self._component_preferred_width = self._preferred_component_width()
        should_resize = self._component_width_initialized
        self._component_width_initialized = True
        self._apply_customization()
        if should_resize:
            self._sync_dynamic_width(
                round(self._component_preferred_width * previous_scale)
            )

    def _apply_customization(self) -> None:
        if not hasattr(self, "plot"):
            return
        background = background_css(
            self._customization["background_color"],
            self._customization["background_opacity"],
        )
        border = border_css(self._customization["show_border"])
        text_color = self._customization["text_color"]
        self.setStyleSheet(
            "QWidget#brakeThrottleWidget {"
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
        self.plot.setBackground(PLOT_BACKGROUND_COLOR)
        line_width = self._customization["line_width"]
        self.throttle_curve.setPen(
            pg.mkPen(
                self._customization["throttle_line_color"],
                width=line_width,
            )
        )
        self.brake_curve.setPen(
            pg.mkPen(
                self._customization["brake_line_color"],
                width=line_width,
            )
        )
        show_title = self._customization["show_title"]
        self.title_label.setVisible(show_title)
        self.title_separator.setVisible(show_title)
        self.plot.setVisible(self._customization["show_graph"])
        self.throttle_column.setVisible(self._customization["show_throttle"])
        self.brake_column.setVisible(self._customization["show_brake"])
        self.throttle_curve.setVisible(self._customization["show_throttle"])
        self.brake_curve.setVisible(self._customization["show_brake"])
        self.gear_value.setVisible(self._customization["show_gear"])
        self.rpm_leds.setVisible(self._customization["show_rpm_leds"])
        self.steering_icon.setVisible(self._customization["show_steering"])
        self.speed_value.setVisible(self._customization["show_speed"])
        self.gear_value.apply_customization(self._customization)
        self.rpm_leds.apply_customization(self._customization)
        self._sync_component_widths()
        self._sync_driving_state_size()

    def update_data(self, telemetry: TelemetryData) -> None:
        throttle = min(1.0, max(0.0, telemetry.throttle))
        brake = min(1.0, max(0.0, telemetry.brake))

        self.throttle_history.append(throttle)
        self.brake_history.append(brake)

        throttle_percent = round(throttle * 100)
        brake_percent = round(brake * 100)
        self.throttle_bar.setValue(throttle_percent)
        self.brake_bar.setValue(brake_percent)
        self.throttle_value.setText(f"{throttle_percent}%")
        self.brake_value.setText(f"{brake_percent}%")
        self._gear = int(telemetry.gear)
        self._suggested_gear = min(8, max(0, int(telemetry.suggested_gear)))
        self._rpm_warning_percent = min(
            100,
            max(0, int(telemetry.rpm_warning_percent)),
        )
        warning_active = self._rpm_warning_percent >= SHIFT_WARNING_THRESHOLD
        if warning_active and not self._blink_timer.isActive():
            self._blink_visible = True
            self._blink_timer.start()
        elif not warning_active and self._blink_timer.isActive():
            self._blink_timer.stop()
            self._blink_visible = True
        self._sync_rpm_indicators()
        steering_angle = telemetry.steering_angle_degrees
        if abs(steering_angle) < 0.0005 and abs(telemetry.steering) > 0.0005:
            steering_angle = telemetry.steering * 180.0
        self._update_steering_icon(steering_angle)
        self.speed_value.setText(f"{max(0, round(telemetry.speed_kph))} KM/H")

        x_values = np.arange(len(self.throttle_history), dtype=float)
        self.throttle_curve.setData(
            x_values,
            np.fromiter(self.throttle_history, dtype=float),
        )
        self.brake_curve.setData(
            x_values,
            np.fromiter(self.brake_history, dtype=float),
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

    def _build_bar(
        self,
        name: str,
        color: str,
    ) -> tuple[QProgressBar, QLabel]:
        bar = QProgressBar(self)
        bar.setObjectName(f"{name.lower()}Bar")
        bar.setRange(0, 100)
        bar.setValue(0)
        bar.setTextVisible(False)
        bar.setOrientation(Qt.Orientation.Vertical)
        bar.setInvertedAppearance(False)
        bar.setFixedWidth(18)
        bar.setMinimumHeight(60)
        bar.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Expanding,
        )
        bar.setStyleSheet(
            "QProgressBar {"
            "background: #30363d;"
            "border: none;"
            "}"
            f"QProgressBar::chunk {{ background: {color}; }}"
        )

        value = QLabel("0%", self)
        value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value.setMinimumWidth(42)
        value.setStyleSheet("font-size: 10px; font-weight: 700;")
        return bar, value

    def _build_bar_column(
        self,
        name: str,
        bar: QProgressBar,
        value: QLabel,
    ) -> QWidget:
        column = QWidget(self)
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        label = QLabel(name, column)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("font-size: 10px;")

        layout.addWidget(value)
        layout.addWidget(
            bar,
            stretch=1,
            alignment=Qt.AlignmentFlag.AlignHCenter,
        )
        layout.addWidget(label)
        return column

    def _sync_component_widths(self) -> None:
        graph_width = self._customization["graph_width"]
        self.plot.setMinimumWidth(graph_width)
        self.plot.setMaximumWidth(graph_width)
        self.throttle_column.setFixedWidth(self._customization["throttle_width"])
        self.brake_column.setFixedWidth(self._customization["brake_width"])
        self.throttle_value.setMinimumWidth(0)
        self.brake_value.setMinimumWidth(0)
        self.throttle_bar.setFixedWidth(self._customization["throttle_bar_width"])
        self.brake_bar.setFixedWidth(self._customization["brake_bar_width"])

    def _build_driving_state(self) -> QWidget:
        state = QWidget(self)
        self.driving_state = state
        state.setFixedWidth(180)
        state.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Expanding,
        )
        layout = QVBoxLayout(state)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)
        layout.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter
        )

        indicators = QWidget(state)
        indicators_layout = QHBoxLayout(indicators)
        indicators_layout.setContentsMargins(0, 0, 0, 0)
        indicators_layout.setSpacing(4)
        indicators_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.gear_value = _BrakeGearDisplay(indicators)
        self.gear_value.setObjectName("inputGearValue")
        self.gear_value.setMinimumSize(0, 0)
        self.gear_value.setMaximumSize(88, 88)
        self.gear_value.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        self.steering_icon = QLabel(indicators)
        self.steering_icon.setObjectName("steeringIcon")
        self.steering_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.steering_icon.setMinimumSize(0, 0)
        self.steering_icon.setMaximumSize(88, 88)
        self.steering_icon.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.steering_icon.setPixmap(self._steering_pixmap(86, 0.0))

        self.speed_value = QLabel("0 KM/H", state)
        self.speed_value.setObjectName("inputSpeedValue")
        self.speed_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.speed_value.setStyleSheet("font-size: 13px; font-weight: 700;")

        indicators_layout.addWidget(self.gear_value, stretch=1)
        indicators_layout.addWidget(self.steering_icon, stretch=1)
        layout.addWidget(indicators)
        layout.addWidget(
            self.speed_value,
            alignment=Qt.AlignmentFlag.AlignHCenter,
        )
        return state

    @staticmethod
    def _format_gear(gear: int) -> str:
        if gear < 0:
            return "R"
        if gear == 0:
            return "N"
        return str(gear)

    def _update_steering_icon(self, angle_degrees: float) -> None:
        self._steering_angle_degrees = angle_degrees
        self._steering_rotation_degrees = -angle_degrees
        size = max(1, self.steering_icon.width() - 2)
        self.steering_icon.setPixmap(
            self._steering_pixmap(
                size,
                self._steering_rotation_degrees,
            )
        )

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._sync_driving_state_size()

    def _sync_driving_state_size(self) -> None:
        if not hasattr(self, "driving_state"):
            return
        gear_size = self._customization["gear_size"]
        steering_size = self._customization["steering_size"]
        self.gear_value.setFixedSize(gear_size, gear_size)
        self.steering_icon.setFixedSize(steering_size, steering_size)
        self.rpm_leds.setFixedHeight(self._customization["rpm_led_height"])
        visible_indicators = [
            size
            for visible, size in (
                (self._customization["show_gear"], gear_size),
                (self._customization["show_steering"], steering_size),
            )
            if visible
        ]
        indicator_width = sum(visible_indicators) + (
            4 if len(visible_indicators) == 2 else 0
        )
        speed_width = (
            self._customization["speed_width"]
            if self._customization["show_speed"]
            else 0
        )
        self.speed_value.setFixedWidth(max(0, speed_width))
        self.driving_state.setFixedWidth(max(indicator_width, speed_width, 0))
        self.driving_state.setVisible(
            bool(visible_indicators) or self._customization["show_speed"]
        )
        self.speed_value.setStyleSheet(
            f"font-size: {self._customization['speed_font_size']}px;"
            "font-weight: 700;"
        )
        self._update_steering_icon(self._steering_angle_degrees)
        self._sync_rpm_indicators()

    def _preferred_component_width(self) -> float:
        groups: list[float] = []
        if self._customization["show_graph"]:
            groups.append(float(self._customization["graph_width"]))

        pedal_widths = [
            float(width)
            for visible, width in (
                (
                    self._customization["show_throttle"],
                    self._customization["throttle_width"],
                ),
                (
                    self._customization["show_brake"],
                    self._customization["brake_width"],
                ),
            )
            if visible
        ]
        if pedal_widths:
            groups.append(sum(pedal_widths) + (8.0 if len(pedal_widths) == 2 else 0.0))

        indicator_widths = [
            float(size)
            for visible, size in (
                (self._customization["show_gear"], self._customization["gear_size"]),
                (
                    self._customization["show_steering"],
                    self._customization["steering_size"],
                ),
            )
            if visible
        ]
        state_width = sum(indicator_widths)
        if len(indicator_widths) == 2:
            state_width += 4.0
        if self._customization["show_speed"]:
            state_width = max(state_width, float(self._customization["speed_width"]))
        if self._customization["show_rpm_leds"]:
            state_width = max(state_width, float(self._customization["gear_size"]) * 1.45)
        if state_width > 0:
            groups.append(state_width)

        spacing = max(0, len(groups) - 1) * 5.0
        return max(120.0, 20.0 + sum(groups) + spacing)

    def _sync_dynamic_width(self, desired_width: int) -> None:
        parent = self.parentWidget()
        if parent is not None and parent.isWindow():
            screen_geometry = getattr(parent, "screen_geometry", None)
            set_screen_geometry = getattr(parent, "set_screen_geometry", None)
            if callable(screen_geometry) and callable(set_screen_geometry):
                geometry = screen_geometry()
                geometry.setWidth(desired_width)
                set_screen_geometry(geometry)
            else:
                parent.resize(desired_width, parent.height())
            return
        self.resize(desired_width, self.height())

    @staticmethod
    def _steering_pixmap(size: int, rotation: float) -> QPixmap:
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        renderer = QSvgRenderer(str(STEERING_ICON))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.translate(size / 2, size / 2)
        painter.rotate(rotation)
        inset = size * 0.08
        renderer.render(
            painter,
            QRectF(
                -size / 2 + inset,
                -size / 2 + inset,
                size - inset * 2,
                size - inset * 2,
            ),
        )
        painter.end()
        return pixmap

    def _sync_rpm_indicators(self) -> None:
        if not hasattr(self, "gear_value"):
            return
        self.gear_value.update_state(
            self._gear,
            self._suggested_gear,
            self._rpm_warning_percent,
            self._blink_visible,
        )
        self.rpm_leds.update_state(
            self._rpm_warning_percent,
            self._blink_visible,
        )

    def _toggle_blink(self) -> None:
        self._blink_visible = not self._blink_visible
        self._sync_rpm_indicators()
