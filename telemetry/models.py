"""Canonical telemetry models used inside the application."""

from __future__ import annotations

from dataclasses import dataclass, field
import math


@dataclass(frozen=True, slots=True)
class StandingEntry:
    position: int
    driver_name: str
    team_id: int
    team_name: str
    gap_to_ahead: float
    fastest_lap_time: float
    last_lap_time: float
    vehicle_class: str = ""
    tyre_compound: str = ""
    lap_deltas_to_player: tuple[float | None, ...] = ()
    last_pit_stop_lap: int = 0
    last_pit_stop_duration: float = 0.0
    time_penalty_seconds: int = 0
    unserved_drive_through_penalties: int = 0
    unserved_stop_go_penalties: int = 0
    is_player: bool = False
    has_session_fastest_lap: bool = False
    last_lap_is_personal_best: bool = False
    laps_to_ahead: int = 0


@dataclass(frozen=True, slots=True)
class StandingsData:
    session_name: str = ""
    category: str = "F1"
    car_count: int = 0
    current_lap: int = 0
    total_laps: int = 0
    elapsed_seconds: int = 0
    total_seconds: int = 0
    remaining_seconds: int = 0
    estimated_laps_remaining: int = 0
    timed_race: bool = False
    entries: tuple[StandingEntry, ...] = ()


@dataclass(frozen=True, slots=True)
class RelativeEntry:
    position: int
    driver_name: str
    distance_to_player: float
    time_to_player: float = 0.0
    lap_difference: int = 0
    is_player: bool = False


@dataclass(frozen=True, slots=True)
class RelativesData:
    entries: tuple[RelativeEntry, ...] = ()


@dataclass(frozen=True, slots=True)
class TrackMapVehicle:
    position: int
    driver_name: str
    vehicle_class: str
    lap_distance: float
    total_laps: int
    world_x: float = math.nan
    world_y: float = math.nan
    is_player: bool = False

    @property
    def has_world_position(self) -> bool:
        return (
            self.world_x == self.world_x
            and self.world_y == self.world_y
            and abs(self.world_x) != float("inf")
            and abs(self.world_y) != float("inf")
        )


@dataclass(frozen=True, slots=True)
class TrackMapData:
    game: str = "lmu"
    track_name: str = ""
    session_id: int = 0
    lap_number: int = 0
    lap_valid: bool = True
    track_length: float = 0.0
    vehicles: tuple[TrackMapVehicle, ...] = ()


@dataclass(frozen=True, slots=True)
class WeatherForecastSample:
    offset_minutes: int
    condition: str = "unknown"
    air_temp_c: float = math.nan
    track_temp_c: float = math.nan
    rain_chance_percent: float = math.nan


@dataclass(frozen=True, slots=True)
class WeatherData:
    condition: str = "unknown"
    air_temp_c: float = math.nan
    track_temp_c: float = math.nan
    rain_intensity_percent: float = math.nan
    precipitation_percent: float = math.nan
    track_wetness_percent: float = math.nan
    wind_speed_mps: float = math.nan
    wind_direction_degrees: float = math.nan
    humidity_percent: float = math.nan
    fog_percent: float = math.nan
    cloud_cover_percent: float = math.nan
    declared_wet: bool = False
    forecast: tuple[WeatherForecastSample, ...] = ()


@dataclass(frozen=True, slots=True)
class TyreCondition:
    temperature_c: float = 0.0
    wear_percent: float = 0.0
    is_flat: bool = False
    is_detached: bool = False
    optimal_temperature_c: float = 0.0


@dataclass(frozen=True, slots=True)
class CarConditionData:
    tyres: tuple[TyreCondition, TyreCondition, TyreCondition, TyreCondition] = (
        TyreCondition(),
        TyreCondition(),
        TyreCondition(),
        TyreCondition(),
    )
    front_left_wing_damage: int = 0
    front_right_wing_damage: int = 0
    rear_wing_damage: int = 0
    vehicle_style: str = "formula"
    body_damage_zones: tuple[int, int, int, int, int, int, int, int] = (
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
    )


@dataclass(frozen=True, slots=True)
class RaceFlagData:
    kind: str = ""

    @property
    def active(self) -> bool:
        return bool(self.kind)


@dataclass(frozen=True, slots=True)
class DrsData:
    state: str = "unavailable"
    supported: bool = True

    @property
    def available(self) -> bool:
        return self.supported and self.state in {"available", "active"}

    @property
    def active(self) -> bool:
        return self.supported and self.state == "active"


@dataclass(slots=True)
class TelemetryData:
    """Normalized telemetry snapshot independent from any racing simulator."""

    timestamp: float

    throttle: float
    brake: float

    fuel_remaining: float
    fuel_remaining_laps: float
    fuel_per_lap: float
    estimated_laps: float

    current_lap_time: float
    best_lap_time: float
    ideal_lap_time: float
    delta_to_ideal: float
    steering: float = 0.0
    steering_angle_degrees: float = 0.0
    fuel_capacity: float = 35.0
    fuel_unit: str = "kg"
    previous_lap_time: float = 0.0
    previous_lap_number: int = 0
    previous_lap_delta_to_best: float = math.nan
    current_sector_times: tuple[float, float, float] = (0.0, 0.0, 0.0)
    completed_sectors: tuple[bool, bool, bool] = (False, False, False)
    personal_best_sector_times: tuple[float, float, float] = (0.0, 0.0, 0.0)
    session_best_sector_times: tuple[float, float, float] = (0.0, 0.0, 0.0)
    speed_kph: int = 0
    gear: int = 0
    suggested_gear: int = 0
    engine_rpm: int = 0
    rpm_warning_percent: int = 0
    ers_charge_percent: float = 0.0
    ers_mode: str = "OFF"
    session_active: bool = False
    game_paused: bool = False
    standings: StandingsData = field(default_factory=StandingsData)
    relatives: RelativesData = field(default_factory=RelativesData)
    track_map: TrackMapData = field(default_factory=TrackMapData)
    weather: WeatherData = field(default_factory=WeatherData)
    car_condition: CarConditionData = field(default_factory=CarConditionData)
    race_flag: RaceFlagData = field(default_factory=RaceFlagData)
    drs: DrsData = field(default_factory=DrsData)


@dataclass(frozen=True, slots=True)
class TelemetryDiagnostic:
    """Diagnostic state emitted by telemetry adapters."""

    code: str
    active: bool
    message: str
