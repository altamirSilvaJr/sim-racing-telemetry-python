"""Serializable layout models."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class WidgetLayout:
    widget_id: str
    x: int
    y: int
    width: int
    height: int
    visible: bool = True
    locked: bool = False
    customization: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WidgetLayout":
        layout = cls(
            widget_id=str(data["widget_id"]),
            x=int(data["x"]),
            y=int(data["y"]),
            width=int(data["width"]),
            height=int(data["height"]),
            visible=bool(data.get("visible", True)),
            locked=bool(data.get("locked", False)),
            customization=dict(data.get("customization", {})),
        )
        if not layout.widget_id:
            raise ValueError("Widget layout must contain a widget_id.")
        if layout.width <= 0 or layout.height <= 0:
            raise ValueError("Widget dimensions must be greater than zero.")
        return layout

    def to_dict(self) -> dict[str, Any]:
        return {
            "widget_id": self.widget_id,
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "visible": self.visible,
            "locked": self.locked,
            "customization": self.customization,
        }


@dataclass(slots=True)
class SimulatorLayout:
    refresh_rate: int = 60
    udp_host: str = "127.0.0.1"
    udp_port: int = 20777
    screen_width: int = 0
    screen_height: int = 0
    widgets: list[WidgetLayout] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SimulatorLayout":
        widgets = [
            WidgetLayout.from_dict(widget_data)
            for widget_data in data.get("widgets", [])
        ]
        layout = cls(
            refresh_rate=int(data.get("refresh_rate", 60)),
            udp_host=str(data.get("udp_host", "127.0.0.1")).strip(),
            udp_port=int(data.get("udp_port", 20777)),
            screen_width=int(data.get("screen_width", 0)),
            screen_height=int(data.get("screen_height", 0)),
            widgets=widgets,
        )
        if layout.refresh_rate not in (30, 60):
            raise ValueError("Refresh rate must be either 30 or 60 Hz.")
        if not layout.udp_host:
            raise ValueError("UDP host cannot be empty.")
        if not 0 <= layout.udp_port <= 65535:
            raise ValueError("UDP port must be between 0 and 65535.")
        if layout.screen_width < 0 or layout.screen_height < 0:
            raise ValueError("Screen dimensions cannot be negative.")
        return layout

    @classmethod
    def from_layout_file(cls, layout_file: "LayoutFile") -> "SimulatorLayout":
        return cls(
            refresh_rate=layout_file.refresh_rate,
            udp_host=layout_file.udp_host,
            udp_port=layout_file.udp_port,
            screen_width=layout_file.screen_width,
            screen_height=layout_file.screen_height,
            widgets=list(layout_file.widgets),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "refresh_rate": self.refresh_rate,
            "udp_host": self.udp_host,
            "udp_port": self.udp_port,
            "screen_width": self.screen_width,
            "screen_height": self.screen_height,
            "widgets": [widget.to_dict() for widget in self.widgets],
        }


@dataclass(slots=True)
class LayoutFile(SimulatorLayout):
    game: str = "f1_25"
    layouts: dict[str, SimulatorLayout] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LayoutFile":
        base = SimulatorLayout.from_dict(data)
        layouts = {
            str(game): SimulatorLayout.from_dict(layout_data)
            for game, layout_data in dict(data.get("layouts", {})).items()
        }
        return cls(
            refresh_rate=base.refresh_rate,
            udp_host=base.udp_host,
            udp_port=base.udp_port,
            screen_width=base.screen_width,
            screen_height=base.screen_height,
            widgets=base.widgets,
            game=str(data.get("game", "f1_25")),
            layouts=layouts,
        )

    def layout_for_game(self, game: str) -> SimulatorLayout:
        if game in self.layouts:
            return self.layouts[game]
        if game == self.game:
            return SimulatorLayout.from_layout_file(self)
        return SimulatorLayout()

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data["game"] = self.game
        if self.layouts:
            data["layouts"] = {
                game: layout.to_dict()
                for game, layout in self.layouts.items()
            }
        return data
