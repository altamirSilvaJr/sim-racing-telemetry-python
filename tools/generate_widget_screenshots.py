"""Generate README screenshots for the telemetry widgets."""

from __future__ import annotations

from pathlib import Path
import math
import sys

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from events import EventBus
from telemetry.models import DrsData, RaceFlagData
from telemetry.preview_provider import PreviewProvider
from widgets import (
    BrakeThrottleWidget,
    DrsWidget,
    ErsWidget,
    FuelWidget,
    GearRpmWidget,
    LapsComparisonWidget,
    PhantomLapWidget,
    RaceFlagWidget,
    RelativesWidget,
    StandingsWidget,
    SystemClockWidget,
    TimingWidget,
    TrackMapWidget,
    TyresDamageWidget,
    WeatherWidget,
)
from widgets.laps_comparison_widget import LapComparisonEntry
from widgets.phantom_lap_widget import PhantomLapSample


OUTPUT_DIR = ROOT / "docs" / "assets" / "widgets"


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setFont(_application_font())
    provider = PreviewProvider(EventBus())
    provider.set_vehicle_style("touring")
    telemetry = provider.generate_snapshot()
    telemetry.race_flag = RaceFlagData("yellow")
    telemetry.drs = DrsData("available", supported=True)

    widgets = (
        ("brake-throttle.png", BrakeThrottleWidget(), (640, 210)),
        ("fuel.png", FuelWidget(), (360, 220)),
        ("timing.png", TimingWidget(), (760, 190)),
        ("laps-comparison.png", LapsComparisonWidget(), (560, 300)),
        ("phantom-lap.png", PhantomLapWidget(), (680, 280)),
        ("gear-rpm-speed.png", GearRpmWidget(), (560, 190)),
        ("standings.png", StandingsWidget(), (760, 500)),
        ("relatives.png", RelativesWidget(), (420, 360)),
        ("tyres-damage.png", TyresDamageWidget(), (420, 440)),
        ("track-map.png", TrackMapWidget(), (420, 420)),
        ("weather.png", WeatherWidget(), (520, 300)),
        ("race-flag.png", RaceFlagWidget(), (520, 130)),
        ("system-clock.png", SystemClockWidget(), (260, 90)),
        ("ers.png", ErsWidget(), (180, 320)),
        ("drs.png", DrsWidget(), (160, 160)),
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for filename, widget, size in widgets:
        widget.setFont(app.font())
        widget.resize(*size)
        widget.update_data(telemetry)
        if isinstance(widget, LapsComparisonWidget):
            _populate_laps_comparison(widget)
            widget.resize(*size)
        if isinstance(widget, PhantomLapWidget):
            _populate_phantom_lap(widget)
            widget.resize(*size)
        widget.show()
        app.processEvents()
        widget.grab().save(str(OUTPUT_DIR / filename))
        widget.close()
    return 0


def _application_font() -> QFont:
    for font_path in (
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
    ):
        if font_path.exists():
            QFontDatabase.addApplicationFont(str(font_path))
            break
    font = QFont("Segoe UI")
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return font


def _populate_laps_comparison(widget: LapsComparisonWidget) -> None:
    widget._entries = [
        LapComparisonEntry(12, 25.421, 28.637, 30.114, 84.172),
        LapComparisonEntry(13, 25.204, 28.804, 30.422, 84.430),
        LapComparisonEntry(14, 25.510, 28.412, 29.984, 83.906),
        LapComparisonEntry(15, 25.330, 28.500, 30.260, 84.090),
        LapComparisonEntry(16, 25.612, 28.720, 30.305, 84.637),
    ]
    widget._sync_dynamic_height()
    widget.update()


def _populate_phantom_lap(widget: PhantomLapWidget) -> None:
    reference = []
    current = []
    for index in range(90):
        progress = index / 89
        throttle = max(0.0, min(1.0, 0.55 + 0.45 * math.sin(progress * math.tau)))
        brake = max(0.0, min(1.0, 0.65 * math.sin(progress * math.tau * 2.0 - 1.2)))
        speed = 165 + 130 * math.sin(progress * math.pi)
        reference.append(
            PhantomLapSample(
                progress,
                throttle,
                brake,
                speed,
                math.sin(progress * math.tau) * 120,
                max(1, min(6, round(2 + progress * 5))),
            )
        )
        current.append(
            PhantomLapSample(
                progress,
                max(0.0, throttle - 0.08),
                min(1.0, brake + 0.06),
                max(0.0, speed - 8.0),
                math.sin(progress * math.tau + 0.2) * 125,
                max(1, min(6, round(2 + progress * 5))),
            )
        )
    widget._reference_samples = reference
    widget._current_samples = current
    widget.update()


if __name__ == "__main__":
    raise SystemExit(main())
