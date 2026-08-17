"""Tyre temperature, wear, and aerodynamic damage widget."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from telemetry.models import CarConditionData, TelemetryData, TyreCondition
from widgets.base_widget import BaseWidget, background_css, border_css


FORMULA_ASSET_ROOT = (
    Path(__file__).resolve().parent.parent
    / "images"
    / "icons"
    / "f1car-processed"
)
FORMULA_MASK_NAMES = (
    "tyre_front_left",
    "tyre_front_right",
    "tyre_rear_left",
    "tyre_rear_right",
    "wing_front_left",
    "wing_front_right",
    "wing_rear",
)
FORMULA_MASK_PATHS = {
    name: FORMULA_ASSET_ROOT / "masks" / f"{name}.png"
    for name in (
        *FORMULA_MASK_NAMES,
    )
}
FORMULA_SOURCE_RECT = QRectF(350, 30, 554, 1190)
TOURING_ASPECT_RATIO = 0.66

TYRE_BLUE = QColor("#3b82f6")
TYRE_GREEN = QColor("#3fb950")
TYRE_ORANGE = QColor("#ff8a3d")
DAMAGE_LIGHT = QColor("#b7d84b")
DAMAGE_MEDIUM = QColor("#f2c94c")
DAMAGE_SEVERE = QColor("#ff4d57")


class TyresDamageWidget(BaseWidget):
    """Render individual tyre condition and wing damage on a car diagram."""

    widget_id = "tyres_damage_widget"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.condition = CarConditionData()
        self._outlines = {
            "formula": QPixmap(
                str(FORMULA_ASSET_ROOT / "f1car-outline.png")
            ),
        }
        self._asset_masks = {
            "formula": {
                name: QImage(str(path))
                for name, path in FORMULA_MASK_PATHS.items()
            },
        }
        # Retain these aliases for integrations that inspect the original
        # Formula asset directly.
        self._outline = self._outlines["formula"]
        self._masks = self._asset_masks["formula"]
        self._tinted_masks: dict[tuple[str, str], QPixmap] = {}

        self.setObjectName("tyresDamageWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.apply_customization({})

    def customization_defaults(self) -> dict[str, Any]:
        return {
            **super().customization_defaults(),
            "temperature_fahrenheit": False,
        }

    def apply_customization(self, customization: dict[str, Any]) -> None:
        super().apply_customization(customization)
        self._customization["temperature_fahrenheit"] = bool(
            self._customization["temperature_fahrenheit"]
        )
        self.update()

    def _apply_customization(self) -> None:
        background = background_css(
            self._customization["background_color"],
            self._customization["background_opacity"],
        )
        border = border_css(self._customization["show_border"])
        self.setStyleSheet(
            "QWidget#tyresDamageWidget {"
            f"background: {background};"
            f"border: {border};"
            "}"
        )
        self.update()

    def update_data(self, telemetry: TelemetryData) -> None:
        self.condition = telemetry.car_condition
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        margin = 10.0
        header_height = 28.0
        self._draw_header(
            painter,
            QRectF(margin, margin, self.width() - margin * 2, header_height),
        )

        content = QRectF(
            margin,
            margin + header_height,
            self.width() - margin * 2,
            self.height() - margin * 2 - header_height,
        )
        vehicle_style = self._vehicle_style()
        label_width = min(112.0, content.width() * 0.24)
        aspect_ratio = (
            TOURING_ASPECT_RATIO
            if vehicle_style == "touring"
            else FORMULA_SOURCE_RECT.width() / FORMULA_SOURCE_RECT.height()
        )
        car_width = min(
            max(1.0, content.width() - label_width * 2),
            content.height() * aspect_ratio,
        )
        car_height = car_width / aspect_ratio
        car_rect = QRectF(
            content.center().x() - car_width / 2,
            content.top() + (content.height() - car_height) / 2,
            car_width,
            car_height,
        )

        if vehicle_style == "touring":
            self._draw_touring_car(painter, car_rect)
        else:
            self._draw_condition_layers(painter, car_rect)
            painter.drawPixmap(
                car_rect,
                self._outlines["formula"],
                FORMULA_SOURCE_RECT,
            )
        self._draw_tyre_values(painter, content, car_rect, label_width)

    def _draw_header(self, painter: QPainter, rect: QRectF) -> None:
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(13)
        painter.setFont(font)
        painter.setPen(QColor(self._customization["text_color"]))
        painter.drawText(
            rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "TYRES / DAMAGE",
        )

    def _draw_condition_layers(
        self,
        painter: QPainter,
        target: QRectF,
    ) -> None:
        tyres = self.condition.tyres
        for name, tyre in zip(
            (
                "tyre_front_left",
                "tyre_front_right",
                "tyre_rear_left",
                "tyre_rear_right",
            ),
            tyres,
        ):
            color = (
                DAMAGE_SEVERE
                if tyre.is_flat or tyre.is_detached
                else _tyre_temperature_color(
                    tyre.temperature_c,
                    tyre.optimal_temperature_c,
                )
            )
            painter.drawPixmap(
                target,
                self._tinted_mask(name, color),
                FORMULA_SOURCE_RECT,
            )

        for name, damage in (
            ("wing_front_left", self.condition.front_left_wing_damage),
            ("wing_front_right", self.condition.front_right_wing_damage),
            ("wing_rear", self.condition.rear_wing_damage),
        ):
            color = _damage_color(damage)
            if color is not None:
                painter.drawPixmap(
                    target,
                    self._tinted_mask(name, color),
                    FORMULA_SOURCE_RECT,
                )

    def _draw_touring_car(
        self,
        painter: QPainter,
        target: QRectF,
    ) -> None:
        line_width = max(1.6, target.width() * 0.018)
        car_outline_width = line_width * 1.5
        neutral = QColor(self._customization["text_color"])
        neutral.setAlpha(165)
        zones = self.condition.body_damage_zones

        front_axle_y = target.top() + target.height() * 0.294
        rear_axle_y = target.top() + target.height() * 0.632
        tyre_width = target.width() * 0.17
        tyre_height = target.height() * 0.17
        tyre_left = target.left() + target.width() * 0.035
        tyre_right = target.right() - tyre_width - target.width() * 0.035
        left_center = tyre_left + tyre_width / 2
        right_center = tyre_right + tyre_width / 2
        body_left = left_center
        body_right = right_center
        body_top = target.top() + target.height() * 0.045
        body_bottom = target.top() + target.height() * 0.835
        corner_radius = target.width() * 0.105

        self._draw_damage_line(
            painter,
            body_left + corner_radius,
            body_top,
            body_right - corner_radius,
            body_top,
            zones[0],
            neutral,
            car_outline_width,
        )

        front_right_path = QPainterPath()
        front_right_path.moveTo(body_right - corner_radius, body_top)
        front_right_path.quadTo(
            body_right,
            body_top,
            body_right,
            body_top + corner_radius,
        )
        front_right_path.lineTo(body_right, front_axle_y)
        self._draw_damage_path(
            painter,
            front_right_path,
            zones[7],
            neutral,
            car_outline_width,
        )

        self._draw_damage_line(
            painter,
            body_right,
            front_axle_y,
            body_right,
            rear_axle_y,
            zones[6],
            neutral,
            car_outline_width,
        )

        rear_right_path = QPainterPath()
        rear_right_path.moveTo(body_right, rear_axle_y)
        rear_right_path.lineTo(body_right, body_bottom - corner_radius)
        rear_right_path.quadTo(
            body_right,
            body_bottom,
            body_right - corner_radius,
            body_bottom,
        )
        self._draw_damage_path(
            painter,
            rear_right_path,
            zones[5],
            neutral,
            car_outline_width,
        )

        self._draw_damage_line(
            painter,
            body_right - corner_radius,
            body_bottom,
            body_left + corner_radius,
            body_bottom,
            zones[4],
            neutral,
            car_outline_width,
        )

        rear_left_path = QPainterPath()
        rear_left_path.moveTo(body_left + corner_radius, body_bottom)
        rear_left_path.quadTo(
            body_left,
            body_bottom,
            body_left,
            body_bottom - corner_radius,
        )
        rear_left_path.lineTo(body_left, rear_axle_y)
        self._draw_damage_path(
            painter,
            rear_left_path,
            zones[3],
            neutral,
            car_outline_width,
        )

        self._draw_damage_line(
            painter,
            body_left,
            rear_axle_y,
            body_left,
            front_axle_y,
            zones[2],
            neutral,
            car_outline_width,
        )

        front_left_path = QPainterPath()
        front_left_path.moveTo(body_left, front_axle_y)
        front_left_path.lineTo(body_left, body_top + corner_radius)
        front_left_path.quadTo(
            body_left,
            body_top,
            body_left + corner_radius,
            body_top,
        )
        self._draw_damage_path(
            painter,
            front_left_path,
            zones[1],
            neutral,
            car_outline_width,
        )

        self._draw_suspension_block(
            painter,
            body_left,
            front_axle_y,
            left_side=True,
            damage=0,
            neutral=neutral,
            line_width=line_width,
            width=target.width() * 0.05,
            height=tyre_height * 0.74,
        )
        self._draw_suspension_block(
            painter,
            body_right,
            front_axle_y,
            left_side=False,
            damage=0,
            neutral=neutral,
            line_width=line_width,
            width=target.width() * 0.05,
            height=tyre_height * 0.74,
        )
        self._draw_suspension_block(
            painter,
            body_left,
            rear_axle_y,
            left_side=True,
            damage=0,
            neutral=neutral,
            line_width=line_width,
            width=target.width() * 0.05,
            height=tyre_height * 0.74,
        )
        self._draw_suspension_block(
            painter,
            body_right,
            rear_axle_y,
            left_side=False,
            damage=0,
            neutral=neutral,
            line_width=line_width,
            width=target.width() * 0.05,
            height=tyre_height * 0.74,
        )

        wing_top = body_bottom + target.height() * 0.02
        wing_bottom = wing_top + target.height() * 0.05625
        wing_top_left = body_left
        wing_top_right = body_right
        wing_bottom_left = body_left - target.width() * 0.035
        wing_bottom_right = body_right + target.width() * 0.035
        wing_color = (
            _damage_color(self.condition.rear_wing_damage)
            or neutral
        )
        wing_path = QPainterPath()
        wing_path.moveTo(wing_top_left, wing_top)
        wing_path.lineTo(wing_top_right, wing_top)
        wing_path.lineTo(wing_bottom_right, wing_bottom)
        wing_path.lineTo(wing_bottom_left, wing_bottom)
        wing_path.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(wing_color)
        painter.drawPath(wing_path)

        for tyre, x, axle_y in (
            (self.condition.tyres[0], tyre_left, front_axle_y),
            (self.condition.tyres[1], tyre_right, front_axle_y),
            (self.condition.tyres[2], tyre_left, rear_axle_y),
            (self.condition.tyres[3], tyre_right, rear_axle_y),
        ):
            rect = QRectF(
                x,
                axle_y - tyre_height / 2,
                tyre_width,
                tyre_height,
            )
            color = (
                DAMAGE_SEVERE
                if tyre.is_flat or tyre.is_detached
                else _tyre_temperature_color(
                    tyre.temperature_c,
                    tyre.optimal_temperature_c,
                )
            )
            painter.setPen(
                self._diagram_pen(neutral, max(1.0, line_width * 0.65))
            )
            painter.setBrush(color)
            painter.drawRoundedRect(
                rect,
                tyre_width * 0.18,
                tyre_width * 0.18,
            )

    @staticmethod
    def _draw_damage_line(
        painter: QPainter,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        damage: int,
        neutral: QColor,
        line_width: float,
    ) -> None:
        painter.setPen(
            TyresDamageWidget._diagram_pen(
                _damage_color(damage) or neutral,
                line_width,
            )
        )
        painter.drawLine(round(x1), round(y1), round(x2), round(y2))

    @staticmethod
    def _draw_damage_path(
        painter: QPainter,
        path: QPainterPath,
        damage: int,
        neutral: QColor,
        line_width: float,
    ) -> None:
        painter.setPen(
            TyresDamageWidget._diagram_pen(
                _damage_color(damage) or neutral,
                line_width,
            )
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    @staticmethod
    def _diagram_pen(color: QColor, width: float) -> QPen:
        pen = QPen(color, width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        return pen

    def _draw_suspension_block(
        self,
        painter: QPainter,
        body_edge_x: float,
        center_y: float,
        *,
        left_side: bool,
        damage: int,
        neutral: QColor,
        line_width: float,
        width: float,
        height: float,
    ) -> None:
        color = _damage_color(damage) or neutral
        inset = width * 2.2
        x = (
            body_edge_x + inset
            if left_side
            else body_edge_x - inset - width
        )
        rect = QRectF(
            x,
            center_y - height / 2,
            width,
            height,
        )
        fill = QColor(color)
        fill.setAlpha(115 if damage > 0 else 65)
        painter.setPen(self._diagram_pen(color, max(1.0, line_width * 0.7)))
        painter.setBrush(fill)
        painter.drawRoundedRect(rect, width * 0.35, width * 0.35)

    def _draw_tyre_values(
        self,
        painter: QPainter,
        content: QRectF,
        car_rect: QRectF,
        label_width: float,
    ) -> None:
        text_color = QColor(self._customization["text_color"])
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(self._value_font_size())
        painter.setFont(font)
        painter.setPen(text_color)

        if self._vehicle_style() == "touring":
            front_y = car_rect.top() + car_rect.height() * 0.27
            rear_y = car_rect.top() + car_rect.height() * 0.73
        else:
            front_y = car_rect.top() + car_rect.height() * 0.255
            rear_y = car_rect.top() + car_rect.height() * 0.881
        value_height = max(
            24.0,
            self._value_font_size() * 2.45,
        )
        positions = (
            (self.condition.tyres[0], False, False, front_y),
            (self.condition.tyres[1], True, False, front_y),
            (self.condition.tyres[2], False, True, rear_y),
            (self.condition.tyres[3], True, True, rear_y),
        )
        for tyre, right_side, rear_tyre, center_y in positions:
            center_y = min(
                content.bottom() - value_height / 2,
                max(content.top() + value_height / 2, center_y),
            )
            if right_side:
                rect = QRectF(
                    car_rect.right() + 4,
                    center_y - value_height / 2,
                    min(label_width, content.right() - car_rect.right() - 4),
                    value_height,
                )
                alignment = (
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                )
            else:
                width = min(
                    label_width,
                    car_rect.left() - content.left() - 4,
                )
                rect = QRectF(
                    car_rect.left() - width - 4,
                    center_y - value_height / 2,
                    width,
                    value_height,
                )
                alignment = (
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
            painter.drawText(
                rect,
                alignment,
                self._tyre_text(tyre, wear_first=rear_tyre),
            )

    def _value_font_size(self) -> int:
        scale = min(self.width() / 500.0, self.height() / 420.0)
        return max(9, round(36 * scale))

    def _tyre_text(
        self,
        tyre: TyreCondition,
        *,
        wear_first: bool = False,
    ) -> str:
        if self._customization["temperature_fahrenheit"]:
            temperature = tyre.temperature_c * 9 / 5 + 32
            unit = "°F"
        else:
            temperature = tyre.temperature_c
            unit = "°C"
        temperature_text = f"{temperature:.1f}{unit}"
        wear_text = f"{tyre.wear_percent:.0f}%"
        if wear_first:
            return f"{wear_text}\n{temperature_text}"
        return f"{temperature_text}\n{wear_text}"

    def _tinted_mask(
        self,
        name: str,
        color: QColor,
    ) -> QPixmap:
        key = (name, color.name())
        if key not in self._tinted_masks:
            image = self._asset_masks["formula"][name]
            pixmap = QPixmap.fromImage(image)
            painter = QPainter(pixmap)
            painter.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_SourceIn
            )
            painter.fillRect(pixmap.rect(), color)
            painter.end()
            self._tinted_masks[key] = pixmap
        return self._tinted_masks[key]

    def _vehicle_style(self) -> str:
        if self.condition.vehicle_style == "touring":
            return "touring"
        return "formula"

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


def _tyre_temperature_color(
    temperature_c: float,
    optimal_temperature_c: float = 0.0,
) -> QColor:
    if optimal_temperature_c > 0:
        cold = optimal_temperature_c - 20
        ideal_low = optimal_temperature_c - 10
        ideal_high = optimal_temperature_c + 10
        hot = optimal_temperature_c + 20
        if temperature_c <= cold:
            return TYRE_BLUE
        if temperature_c < ideal_low:
            return _interpolate_color(
                TYRE_BLUE,
                TYRE_GREEN,
                (temperature_c - cold) / (ideal_low - cold),
            )
        if temperature_c <= ideal_high:
            return TYRE_GREEN
        if temperature_c < hot:
            return _interpolate_color(
                TYRE_GREEN,
                TYRE_ORANGE,
                (temperature_c - ideal_high) / (hot - ideal_high),
            )
        return TYRE_ORANGE

    if temperature_c <= 70:
        return TYRE_BLUE
    if temperature_c < 85:
        return _interpolate_color(
            TYRE_BLUE,
            TYRE_GREEN,
            (temperature_c - 70) / 15,
        )
    if temperature_c <= 105:
        return TYRE_GREEN
    if temperature_c < 115:
        return _interpolate_color(
            TYRE_GREEN,
            TYRE_ORANGE,
            (temperature_c - 105) / 10,
        )
    return TYRE_ORANGE


def _interpolate_color(start: QColor, end: QColor, progress: float) -> QColor:
    progress = min(1.0, max(0.0, progress))
    return QColor(
        round(start.red() + (end.red() - start.red()) * progress),
        round(start.green() + (end.green() - start.green()) * progress),
        round(start.blue() + (end.blue() - start.blue()) * progress),
    )


def _damage_color(damage_percent: int) -> QColor | None:
    if damage_percent <= 0:
        return None
    if damage_percent <= 20:
        return DAMAGE_LIGHT
    if damage_percent <= 50:
        return DAMAGE_MEDIUM
    return DAMAGE_SEVERE
