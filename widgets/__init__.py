"""Telemetry widget framework."""

from widgets.base_widget import BaseWidget
from widgets.brake_widget import BrakeThrottleWidget
from widgets.drs_widget import DrsWidget
from widgets.ers_widget import ErsWidget
from widgets.fuel_widget import FuelWidget
from widgets.gear_rpm_widget import GearRpmWidget
from widgets.laps_comparison_widget import LapsComparisonWidget
from widgets.phantom_lap_widget import PhantomLapWidget
from widgets.relatives_widget import RelativesWidget
from widgets.race_flag_widget import RaceFlagWidget
from widgets.standings_widget import StandingsWidget
from widgets.system_clock_widget import SystemClockWidget
from widgets.timing_widget import TimingWidget
from widgets.track_map_widget import TrackMapWidget
from widgets.tyres_damage_widget import TyresDamageWidget
from widgets.weather_widget import WeatherWidget
from widgets.widget_manager import WidgetManager

__all__ = [
    "BaseWidget",
    "BrakeThrottleWidget",
    "DrsWidget",
    "ErsWidget",
    "FuelWidget",
    "GearRpmWidget",
    "LapsComparisonWidget",
    "PhantomLapWidget",
    "RelativesWidget",
    "RaceFlagWidget",
    "StandingsWidget",
    "SystemClockWidget",
    "TimingWidget",
    "TrackMapWidget",
    "TyresDamageWidget",
    "WeatherWidget",
    "WidgetManager",
]
