"""Normalize iRacing SDK values into application telemetry."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import math
import time

from telemetry.models import (
    CarConditionData,
    DrsData,
    RelativeEntry,
    RelativesData,
    StandingEntry,
    StandingsData,
    TelemetryData,
    TrackMapData,
    TrackMapVehicle,
    TyreCondition,
    WeatherData,
)


@dataclass(frozen=True, slots=True)
class IRacingStandingDriverSnapshot:
    car_idx: int
    driver_name: str
    team_name: str
    car_class_id: int
    category: str
    position: int
    class_position: int
    current_lap: int
    completed_laps: int
    gap_to_leader: float
    best_lap_time: float
    last_lap_time: float
    is_player: bool = False
    lap_distance_percent: float = 0.0
    estimated_lap_time: float = 0.0
    tyre_compound: str = ""


@dataclass(frozen=True, slots=True)
class IRacingSnapshot:
    throttle: float
    brake: float
    session_active: bool
    session_identity: tuple[int, int] = (0, 0)
    session_name: str = ""
    category: str = "iRacing"
    current_lap: int = 0
    total_laps: int = 0
    elapsed_seconds: float = 0.0
    total_seconds: float = 0.0
    remaining_seconds: float = 0.0
    timed_race: bool = False
    track_name: str = ""
    track_length_meters: float = 0.0
    drivers: tuple[IRacingStandingDriverSnapshot, ...] = ()
    relative_drivers: tuple[IRacingStandingDriverSnapshot, ...] = ()
    current_lap_time: float = 0.0
    best_lap_time: float = 0.0
    last_lap_time: float = 0.0
    live_delta_to_session_best: float = float("nan")
    lap_distance_percent: float = 0.0
    sector_boundaries: tuple[float, float] = (1 / 3, 2 / 3)
    gear: int = 0
    engine_rpm: float = 0.0
    rpm_warning_percent: int = 0
    steering: float = 0.0
    steering_angle_degrees: float = 0.0
    speed_kph: float = 0.0
    fuel_litres: float = 0.0
    fuel_capacity_litres: float = 0.0
    player_completed_laps: int = 0
    drs_status: int = 0
    drs_supported: bool = True
    player_world_x: float = math.nan
    player_world_y: float = math.nan
    air_temp_c: float = math.nan
    track_temp_c: float = math.nan
    track_wetness_percent: float = math.nan
    wind_speed_mps: float = math.nan
    wind_direction_degrees: float = math.nan
    humidity_percent: float = math.nan
    fog_percent: float = math.nan
    precipitation_percent: float = math.nan
    cloud_cover_percent: float = math.nan
    declared_wet: bool = False
    weather_condition: str = "unknown"
    tyre_temperatures_c: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    tyre_wear_percent: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)


class IRacingTelemetryAdapter:
    """Convert the initially supported iRacing pedal channels."""

    def __init__(self) -> None:
        self._session_identity: tuple[int, int] | None = None
        self._lap_history: dict[int, deque[tuple[int, float]]] = {}
        self._last_scored_lap: dict[int, int] = {}
        self._fuel_lap: int | None = None
        self._fuel_at_lap_start: float | None = None
        self._fuel_consumption: deque[float] = deque(maxlen=3)
        self._reset_timing_state()

    def convert(self, snapshot: IRacingSnapshot) -> TelemetryData:
        self._reset_for_session(snapshot.session_identity)
        self._update_lap_history(snapshot.drivers)
        self._update_fuel_consumption(snapshot)
        fuel_per_lap = (
            sum(self._fuel_consumption) / len(self._fuel_consumption)
            if self._fuel_consumption
            else 0.0
        )
        estimated_laps = (
            snapshot.fuel_litres / fuel_per_lap
            if fuel_per_lap > 0
            else 0.0
        )
        sector_times, completed_sectors = self._timing_sectors(snapshot)
        return TelemetryData(
            timestamp=time.time(),
            throttle=min(1.0, max(0.0, snapshot.throttle)),
            brake=min(1.0, max(0.0, snapshot.brake)),
            steering=min(1.0, max(-1.0, snapshot.steering)),
            steering_angle_degrees=snapshot.steering_angle_degrees,
            fuel_remaining=max(0.0, snapshot.fuel_litres),
            fuel_remaining_laps=estimated_laps,
            fuel_per_lap=fuel_per_lap,
            estimated_laps=estimated_laps,
            current_lap_time=max(0.0, snapshot.current_lap_time),
            best_lap_time=max(0.0, snapshot.best_lap_time),
            ideal_lap_time=max(0.0, snapshot.best_lap_time),
            delta_to_ideal=snapshot.live_delta_to_session_best,
            fuel_capacity=max(0.0, snapshot.fuel_capacity_litres),
            fuel_unit="L",
            previous_lap_time=max(0.0, snapshot.last_lap_time),
            previous_lap_number=max(0, snapshot.player_completed_laps),
            previous_lap_delta_to_best=snapshot.live_delta_to_session_best,
            current_sector_times=sector_times,
            completed_sectors=completed_sectors,
            personal_best_sector_times=self._personal_best_sectors,
            session_best_sector_times=(0.0, 0.0, 0.0),
            speed_kph=max(0, round(snapshot.speed_kph)),
            gear=snapshot.gear,
            engine_rpm=max(0, round(snapshot.engine_rpm)),
            rpm_warning_percent=min(100, max(0, snapshot.rpm_warning_percent)),
            session_active=snapshot.session_active,
            standings=self._standings(snapshot),
            relatives=self._relatives(snapshot),
            track_map=self._track_map(snapshot),
            weather=self._weather(snapshot),
            car_condition=CarConditionData(
                tyres=tuple(
                    TyreCondition(
                        temperature_c=temperature,
                        wear_percent=wear,
                    )
                    for temperature, wear in zip(
                        snapshot.tyre_temperatures_c,
                        snapshot.tyre_wear_percent,
                    )
                ),
                vehicle_style="touring",
            ),
            drs=DrsData(
                self._drs_state(snapshot.drs_status),
                supported=snapshot.drs_supported,
            ),
        )

    def _weather(self, snapshot: IRacingSnapshot) -> WeatherData:
        condition = self._weather_condition(snapshot)
        if condition == "clear" and snapshot.weather_condition != "unknown":
            condition = snapshot.weather_condition
        return WeatherData(
            condition=condition,
            air_temp_c=snapshot.air_temp_c,
            track_temp_c=snapshot.track_temp_c,
            precipitation_percent=snapshot.precipitation_percent,
            track_wetness_percent=snapshot.track_wetness_percent,
            wind_speed_mps=snapshot.wind_speed_mps,
            wind_direction_degrees=snapshot.wind_direction_degrees,
            humidity_percent=snapshot.humidity_percent,
            fog_percent=snapshot.fog_percent,
            cloud_cover_percent=snapshot.cloud_cover_percent,
            declared_wet=snapshot.declared_wet,
        )

    @staticmethod
    def _weather_condition(snapshot: IRacingSnapshot) -> str:
        if snapshot.precipitation_percent > 1:
            if snapshot.precipitation_percent >= 70:
                return "heavy_rain"
            return "light_rain"
        if snapshot.track_wetness_percent >= 20:
            return "wet"
        if snapshot.cloud_cover_percent >= 75:
            return "overcast"
        if snapshot.cloud_cover_percent >= 35:
            return "light_cloud"
        return "clear"

    @staticmethod
    def _drs_state(status: int) -> str:
        if status == 3:
            return "active"
        if status == 2:
            return "available"
        return "unavailable"

    def _reset_for_session(self, identity: tuple[int, int]) -> None:
        if self._session_identity == identity:
            return
        self._session_identity = identity
        self._lap_history.clear()
        self._last_scored_lap.clear()
        self._fuel_lap = None
        self._fuel_at_lap_start = None
        self._fuel_consumption.clear()
        self._reset_timing_state()

    def _update_fuel_consumption(self, snapshot: IRacingSnapshot) -> None:
        if snapshot.fuel_litres <= 0:
            return
        lap = max(0, snapshot.current_lap)
        if self._fuel_lap is None:
            self._fuel_lap = lap
            self._fuel_at_lap_start = snapshot.fuel_litres
            return
        if lap <= self._fuel_lap:
            return
        if self._fuel_at_lap_start is not None:
            consumption = self._fuel_at_lap_start - snapshot.fuel_litres
            if 0 < consumption <= max(1.0, snapshot.fuel_capacity_litres):
                self._fuel_consumption.append(consumption)
        self._fuel_lap = lap
        self._fuel_at_lap_start = snapshot.fuel_litres

    def _reset_timing_state(self) -> None:
        self._timing_lap: int | None = None
        self._sector_times = [0.0, 0.0, 0.0]
        self._sector_index = 0
        self._timing_ready = False
        self._held_sector_times = (0.0, 0.0, 0.0)
        self._personal_best_sectors = (0.0, 0.0, 0.0)

    def _timing_sectors(
        self,
        snapshot: IRacingSnapshot,
    ) -> tuple[tuple[float, float, float], tuple[bool, bool, bool]]:
        lap = max(0, snapshot.current_lap)
        lap_time = max(0.0, snapshot.current_lap_time)
        if self._timing_lap is None:
            self._timing_lap = lap
            self._sector_index = self._sector_for_distance(
                snapshot.lap_distance_percent,
                snapshot.sector_boundaries,
            )
            self._timing_ready = self._sector_index == 0
        elif lap < self._timing_lap:
            self._timing_lap = lap
            self._sector_times = [0.0, 0.0, 0.0]
            self._sector_index = self._sector_for_distance(
                snapshot.lap_distance_percent,
                snapshot.sector_boundaries,
            )
            self._timing_ready = self._sector_index == 0
            self._held_sector_times = (0.0, 0.0, 0.0)
        elif lap > self._timing_lap:
            self._finish_timing_lap(snapshot.last_lap_time)
            self._timing_lap = lap
            self._sector_times = [0.0, 0.0, 0.0]
            self._sector_index = 0
            self._timing_ready = True

        if lap_time <= 10.0 and all(value > 0 for value in self._held_sector_times):
            return self._held_sector_times, (True, True, True)
        if not self._timing_ready:
            return (0.0, 0.0, 0.0), (False, False, False)

        current_sector = self._sector_for_distance(
            snapshot.lap_distance_percent,
            snapshot.sector_boundaries,
        )
        while self._sector_index < current_sector:
            completed_time = lap_time - sum(
                self._sector_times[: self._sector_index]
            )
            self._sector_times[self._sector_index] = max(0.0, completed_time)
            self._update_personal_sector(
                self._sector_index,
                self._sector_times[self._sector_index],
            )
            self._sector_index += 1

        elapsed_in_sector = lap_time - sum(self._sector_times[:current_sector])
        self._sector_times[current_sector] = max(0.0, elapsed_in_sector)
        return tuple(self._sector_times), tuple(
            index < current_sector for index in range(3)
        )

    def _finish_timing_lap(self, last_lap_time: float) -> None:
        if last_lap_time <= 0 or not all(
            value > 0 for value in self._sector_times[:2]
        ):
            return
        final_sector = last_lap_time - sum(self._sector_times[:2])
        if final_sector <= 0:
            return
        self._sector_times[2] = final_sector
        self._held_sector_times = tuple(self._sector_times)
        for index, sector_time in enumerate(self._held_sector_times):
            self._update_personal_sector(index, sector_time)

    def _update_personal_sector(self, index: int, sector_time: float) -> None:
        if sector_time <= 0:
            return
        values = list(self._personal_best_sectors)
        if values[index] <= 0 or sector_time < values[index]:
            values[index] = sector_time
            self._personal_best_sectors = tuple(values)

    @staticmethod
    def _sector_for_distance(
        lap_distance: float,
        boundaries: tuple[float, float],
    ) -> int:
        distance = min(1.0, max(0.0, lap_distance))
        first, second = boundaries
        if distance >= second:
            return 2
        if distance >= first:
            return 1
        return 0

    def _update_lap_history(
        self,
        drivers: tuple[IRacingStandingDriverSnapshot, ...],
    ) -> None:
        for driver in drivers:
            if driver.completed_laps <= 0 or driver.last_lap_time <= 0:
                continue
            if self._last_scored_lap.get(driver.car_idx) == driver.completed_laps:
                continue
            history = self._lap_history.setdefault(
                driver.car_idx,
                deque(maxlen=3),
            )
            history.appendleft((driver.completed_laps, driver.last_lap_time))
            self._last_scored_lap[driver.car_idx] = driver.completed_laps

    def _standings(self, snapshot: IRacingSnapshot) -> StandingsData:
        drivers = sorted(
            snapshot.drivers,
            key=self._standings_sort_key(snapshot.session_name),
        )
        player = next((driver for driver in drivers if driver.is_player), None)
        fastest_lap = min(
            (driver.best_lap_time for driver in drivers if driver.best_lap_time > 0),
            default=0.0,
        )
        entries: list[StandingEntry] = []
        for index, driver in enumerate(drivers):
            ahead = drivers[index - 1] if index else None
            gap, lap_gap = self._gap_to_ahead(driver, ahead)
            entries.append(
                StandingEntry(
                    position=index + 1,
                    driver_name=driver.driver_name,
                    team_id=255,
                    team_name=driver.team_name,
                    gap_to_ahead=gap,
                    fastest_lap_time=driver.best_lap_time,
                    last_lap_time=driver.last_lap_time,
                    vehicle_class=driver.category,
                    tyre_compound=driver.tyre_compound,
                    lap_deltas_to_player=self._lap_deltas(
                        driver.car_idx,
                        player.car_idx if player is not None else -1,
                    ),
                    laps_to_ahead=lap_gap,
                    is_player=driver.is_player,
                    has_session_fastest_lap=(
                        fastest_lap > 0
                        and abs(driver.best_lap_time - fastest_lap) < 0.0005
                    ),
                    last_lap_is_personal_best=(
                        driver.last_lap_time > 0
                        and driver.best_lap_time > 0
                        and abs(driver.last_lap_time - driver.best_lap_time) < 0.0005
                    ),
                )
            )
        estimated_laps = 0
        if snapshot.timed_race and snapshot.remaining_seconds > 0 and drivers:
            leader_time = drivers[0].last_lap_time or drivers[0].best_lap_time
            if leader_time > 0:
                estimated_laps = math.ceil(snapshot.remaining_seconds / leader_time)
        return StandingsData(
            session_name=snapshot.session_name,
            category=snapshot.category,
            car_count=len(drivers),
            current_lap=max(0, snapshot.current_lap),
            total_laps=0 if snapshot.timed_race else max(0, snapshot.total_laps),
            elapsed_seconds=max(0, round(snapshot.elapsed_seconds)),
            total_seconds=max(0, round(snapshot.total_seconds)),
            remaining_seconds=max(0, round(snapshot.remaining_seconds)),
            estimated_laps_remaining=estimated_laps,
            timed_race=snapshot.timed_race,
            entries=tuple(entries),
        )

    @staticmethod
    def _standings_sort_key(session_name: str):
        if session_name != "RACE":
            return lambda driver: (
                driver.best_lap_time <= 0,
                driver.best_lap_time if driver.best_lap_time > 0 else math.inf,
                driver.car_idx,
            )
        return lambda driver: (
            driver.class_position if driver.class_position > 0 else 999,
            driver.position if driver.position > 0 else 999,
            driver.car_idx,
        )

    @staticmethod
    def _gap_to_ahead(
        driver: IRacingStandingDriverSnapshot,
        ahead: IRacingStandingDriverSnapshot | None,
    ) -> tuple[float, int]:
        if ahead is None:
            return 0.0, 0
        lap_gap = max(0, ahead.completed_laps - driver.completed_laps)
        if lap_gap:
            return 0.0, lap_gap
        if driver.gap_to_leader >= 0 and ahead.gap_to_leader >= 0:
            return max(0.0, driver.gap_to_leader - ahead.gap_to_leader), 0
        return 0.0, 0

    def _lap_deltas(
        self,
        car_idx: int,
        player_car_idx: int,
    ) -> tuple[float | None, float | None, float | None]:
        player_laps = tuple(self._lap_history.get(player_car_idx, ()))
        driver_by_lap = dict(self._lap_history.get(car_idx, ()))
        deltas: list[float | None] = []
        for index in range(3):
            if index >= len(player_laps):
                deltas.append(None)
                continue
            lap_number, player_time = player_laps[index]
            driver_time = driver_by_lap.get(lap_number)
            deltas.append(
                None if driver_time is None else driver_time - player_time
            )
        return tuple(deltas)

    def _relatives(self, snapshot: IRacingSnapshot) -> RelativesData:
        drivers = snapshot.relative_drivers or snapshot.drivers
        player = next((driver for driver in drivers if driver.is_player), None)
        if player is None:
            return RelativesData()

        reference_lap = (
            player.best_lap_time
            or player.last_lap_time
            or snapshot.best_lap_time
            or snapshot.last_lap_time
            or self._projected_current_lap_time(
                snapshot.current_lap_time,
                player.lap_distance_percent,
            )
        )
        entries: list[RelativeEntry] = []
        player_total = player.completed_laps + self._valid_lap_pct(
            player.lap_distance_percent,
        )
        for driver in drivers:
            lap_pct = self._valid_lap_pct(driver.lap_distance_percent)
            raw_delta = driver.completed_laps + lap_pct - player_total
            wrapped_delta = 0.0 if driver.is_player else self._wrap_lap_delta(
                raw_delta,
            )
            entries.append(
                RelativeEntry(
                    position=(
                        driver.class_position
                        if driver.class_position > 0
                        else driver.position
                    ),
                    driver_name=driver.driver_name,
                    distance_to_player=wrapped_delta,
                    time_to_player=self._relative_time_gap(
                        driver,
                        player,
                        wrapped_delta,
                        reference_lap,
                    ),
                    lap_difference=round(raw_delta - wrapped_delta),
                    is_player=driver.is_player,
                )
            )
        return RelativesData(
            entries=tuple(
                sorted(entries, key=lambda entry: entry.distance_to_player)
            )
        )

    def _track_map(self, snapshot: IRacingSnapshot) -> TrackMapData:
        vehicles: list[TrackMapVehicle] = []
        track_length = max(0.0, snapshot.track_length_meters)
        for driver in snapshot.relative_drivers or snapshot.drivers:
            lap_pct = self._valid_lap_pct(driver.lap_distance_percent)
            world_x = math.nan
            world_y = math.nan
            if driver.is_player:
                world_x = snapshot.player_world_x
                world_y = snapshot.player_world_y
            vehicles.append(
                TrackMapVehicle(
                    position=(
                        driver.class_position
                        if driver.class_position > 0
                        else driver.position
                    ),
                    driver_name=driver.driver_name,
                    vehicle_class=driver.category,
                    lap_distance=lap_pct * track_length if track_length else lap_pct,
                    total_laps=driver.completed_laps,
                    world_x=world_x,
                    world_y=world_y,
                    is_player=driver.is_player,
                )
            )
        return TrackMapData(
            game="iracing",
            track_name=snapshot.track_name,
            session_id=self._iracing_session_id(snapshot.session_identity),
            lap_number=max(0, snapshot.current_lap),
            lap_valid=True,
            track_length=track_length or 1.0,
            vehicles=tuple(vehicles),
        )

    @staticmethod
    def _iracing_session_id(identity: tuple[int, int]) -> int:
        subsession_id, session_num = identity
        return max(0, subsession_id) * 100 + max(0, session_num)

    @staticmethod
    def _valid_lap_pct(value: float) -> float:
        return min(1.0, max(0.0, value if value == value else 0.0))

    @staticmethod
    def _wrap_lap_delta(delta: float) -> float:
        return ((delta + 0.5) % 1.0) - 0.5

    @classmethod
    def _projected_current_lap_time(
        cls,
        current_lap_time: float,
        lap_distance_percent: float,
    ) -> float:
        lap_pct = cls._valid_lap_pct(lap_distance_percent)
        if current_lap_time <= 0 or lap_pct <= 0.01:
            return 0.0
        return current_lap_time / lap_pct

    @classmethod
    def _relative_time_gap(
        cls,
        driver: IRacingStandingDriverSnapshot,
        player: IRacingStandingDriverSnapshot,
        wrapped_delta: float,
        reference_lap: float,
    ) -> float:
        if driver.is_player:
            return 0.0
        if reference_lap > 0:
            return wrapped_delta * reference_lap
        if driver.estimated_lap_time > 0 and player.estimated_lap_time > 0:
            delta = driver.estimated_lap_time - player.estimated_lap_time
            if abs(delta) < 60.0:
                return delta
        f2_delta = cls._f2_time_gap(driver, player)
        if f2_delta is not None and abs(f2_delta) < 60.0:
            return f2_delta
        return 0.0

    @staticmethod
    def _f2_time_gap(
        driver: IRacingStandingDriverSnapshot,
        player: IRacingStandingDriverSnapshot,
    ) -> float | None:
        if abs(driver.gap_to_leader + 1.0) < 0.0005:
            return None
        if abs(player.gap_to_leader + 1.0) >= 0.0005:
            delta = driver.gap_to_leader - player.gap_to_leader
        else:
            delta = driver.gap_to_leader
        if abs(delta) < 0.0005:
            return None
        return delta
