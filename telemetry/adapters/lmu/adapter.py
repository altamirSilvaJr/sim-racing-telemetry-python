"""Normalize LMU shared-memory snapshots into application telemetry."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
import math
import time

from telemetry.adapters.lmu.reader import LmuSharedMemorySnapshot
from telemetry.models import (
    CarConditionData,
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


LMU_UNLIMITED_LAPS_SENTINEL = 2_147_483_647


class LmuTelemetryAdapter:
    """Convert the currently supported LMU fields to the canonical model."""

    def __init__(self) -> None:
        self._last_session_elapsed: float | None = None
        self._last_lap_number: int | None = None
        self._last_session_id: int | None = None
        self._last_player_had_vehicle = False
        self._reset_session_state()

    def _reset_session_state(self) -> None:
        self._current_lap: int | None = None
        self._fuel_at_lap_start: float | None = None
        self._fuel_consumption: deque[float] = deque(maxlen=3)
        self._timing_lap: int | None = None
        self._previous_lap_delta_to_best = float("nan")
        self._personal_best_sectors = (0.0, 0.0, 0.0)
        self._held_sector_times = (0.0, 0.0, 0.0)
        self._last_sector = 0
        self._sector_personal_references = [0.0, 0.0, 0.0]
        self._sector_session_references = [0.0, 0.0, 0.0]
        self._last_session_best_sectors = (0.0, 0.0, 0.0)
        self._lap_history: dict[str, deque[tuple[int, float]]] = {}
        self._last_scored_lap: dict[str, int] = {}
        self._track_length_estimate = 0.0

    def convert(self, snapshot: LmuSharedMemorySnapshot) -> TelemetryData:
        self._reset_if_new_session(snapshot)
        game_paused = snapshot.game_phase == 9
        session_active = (
            snapshot.player_has_vehicle
            and snapshot.in_realtime
            and not game_paused
        )
        self._update_fuel_consumption(snapshot)
        if (
            snapshot.strategy_fuel_per_lap_litres is not None
            and snapshot.strategy_fuel_per_lap_litres > 0
        ):
            fuel_per_lap = snapshot.strategy_fuel_per_lap_litres
        else:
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
        rpm_warning_percent = (
            round(snapshot.engine_rpm / snapshot.engine_max_rpm * 100)
            if snapshot.engine_max_rpm > 0
            else 0
        )
        current_lap_time = max(
            0.0,
            snapshot.elapsed_time - snapshot.lap_start_time,
        )
        self._capture_sector_references(snapshot)
        self._update_timing_state(snapshot)
        sector_times, completed_sectors = self._sector_state(
            snapshot,
            current_lap_time,
        )
        self._update_completed_sector_bests(sector_times, completed_sectors)
        ideal_lap_time = (
            sum(self._personal_best_sectors)
            if all(value > 0 for value in self._personal_best_sectors)
            else 0.0
        )
        return TelemetryData(
            timestamp=time.time(),
            throttle=min(1.0, max(0.0, snapshot.throttle)),
            brake=min(1.0, max(0.0, snapshot.brake)),
            steering=min(1.0, max(-1.0, -snapshot.steering)),
            steering_angle_degrees=(
                -snapshot.steering_angle_degrees
                if abs(snapshot.steering_angle_degrees) > 0.0005
                else -snapshot.steering * 180.0
            ),
            fuel_remaining=max(0.0, snapshot.fuel_litres),
            fuel_remaining_laps=estimated_laps,
            fuel_per_lap=fuel_per_lap,
            estimated_laps=estimated_laps,
            current_lap_time=current_lap_time,
            best_lap_time=snapshot.best_lap_time,
            ideal_lap_time=ideal_lap_time,
            delta_to_ideal=(
                current_lap_time - ideal_lap_time
                if ideal_lap_time > 0
                else 0.0
            ),
            fuel_capacity=max(0.0, snapshot.fuel_capacity_litres),
            fuel_unit="L",
            previous_lap_time=snapshot.last_lap_time,
            previous_lap_delta_to_best=snapshot.delta_to_best,
            current_sector_times=sector_times,
            completed_sectors=completed_sectors,
            personal_best_sector_times=self._display_sector_references(
                self._personal_best_sectors,
                completed_sectors,
                self._sector_personal_references,
            ),
            session_best_sector_times=self._display_sector_references(
                snapshot.session_best_sector_times,
                completed_sectors,
                self._sector_session_references,
            ),
            speed_kph=max(
                0,
                round(snapshot.speed_metres_per_second * 3.6),
            ),
            gear=snapshot.gear,
            engine_rpm=max(0, round(snapshot.engine_rpm)),
            rpm_warning_percent=min(100, max(0, rpm_warning_percent)),
            session_active=session_active,
            game_paused=game_paused,
            standings=self._standings_snapshot(snapshot),
            relatives=self._relatives_snapshot(snapshot, current_lap_time),
            track_map=self._track_map_snapshot(snapshot),
            weather=self._weather_snapshot(snapshot),
            car_condition=CarConditionData(
                tyres=tuple(
                    TyreCondition(
                        temperature_c=temperature,
                        wear_percent=wear,
                        is_flat=is_flat,
                        is_detached=is_detached,
                        optimal_temperature_c=optimal_temperature,
                    )
                    for (
                        temperature,
                        optimal_temperature,
                        wear,
                        is_flat,
                        is_detached,
                    ) in zip(
                        snapshot.tyre_temperatures_c,
                        snapshot.tyre_optimal_temperatures_c,
                        snapshot.tyre_wear_percent,
                        snapshot.tyre_flat,
                        snapshot.tyre_detached,
                    )
                ),
                vehicle_style="touring",
                rear_wing_damage=(75 if snapshot.vehicle_detached else 0),
                body_damage_zones=self._touring_damage_zones(
                    snapshot.body_damage_zones
                ),
            ),
        )

    def _weather_snapshot(self, snapshot: LmuSharedMemorySnapshot) -> WeatherData:
        raining = self._percent(snapshot.raining)
        wetness = self._percent(snapshot.avg_path_wetness)
        cloud_cover = self._cloud_cover_percent(snapshot.cloud_coverage)
        wind_speed = math.sqrt(
            snapshot.wind_x**2 + snapshot.wind_y**2 + snapshot.wind_z**2
        )
        condition = self._weather_condition(raining, wetness, cloud_cover)
        return WeatherData(
            condition=condition,
            air_temp_c=snapshot.ambient_temp_c,
            track_temp_c=snapshot.track_temp_c,
            rain_intensity_percent=raining,
            track_wetness_percent=wetness,
            wind_speed_mps=wind_speed,
            wind_direction_degrees=(
                math.degrees(math.atan2(snapshot.wind_x, snapshot.wind_z)) % 360.0
                if wind_speed > 0
                else math.nan
            ),
            cloud_cover_percent=cloud_cover,
        )

    @staticmethod
    def _percent(value: float) -> float:
        if not math.isfinite(value):
            return math.nan
        return min(100.0, max(0.0, value * 100.0 if value <= 1.0 else value))

    @staticmethod
    def _cloud_cover_percent(value: int) -> float:
        return min(100.0, max(0.0, float(value)))

    @staticmethod
    def _weather_condition(
        rain_percent: float,
        wetness_percent: float,
        cloud_cover_percent: float,
    ) -> str:
        if rain_percent >= 70:
            return "heavy_rain"
        if rain_percent > 1:
            return "light_rain"
        if wetness_percent >= 20:
            return "wet"
        if cloud_cover_percent >= 75:
            return "overcast"
        if cloud_cover_percent >= 35:
            return "light_cloud"
        return "clear"

    def _track_map_snapshot(
        self,
        snapshot: LmuSharedMemorySnapshot,
    ) -> TrackMapData:
        entries = [
            entry
            for entry in snapshot.scoring_entries
            if entry.overall_position > 0 or entry.is_player
        ]
        track_length = snapshot.track_length
        if track_length <= 1.0:
            track_length = max(
                (entry.lap_distance for entry in entries if entry.lap_distance > 0),
                default=0.0,
            )
        return TrackMapData(
            game="lmu",
            track_name=snapshot.track_name,
            session_id=snapshot.session_id,
            lap_number=snapshot.lap_number,
            lap_valid=not snapshot.lap_invalidated,
            track_length=track_length,
            vehicles=tuple(
                TrackMapVehicle(
                    position=entry.overall_position if entry.overall_position > 0 else 1,
                    driver_name=entry.driver_name,
                    vehicle_class=entry.vehicle_class,
                    lap_distance=max(0.0, entry.lap_distance),
                    total_laps=max(0, entry.total_laps),
                    world_x=entry.world_x,
                    world_y=entry.world_y,
                    is_player=entry.is_player,
                )
                for entry in entries
            ),
        )

    def _reset_if_new_session(self, snapshot: LmuSharedMemorySnapshot) -> None:
        if not snapshot.player_has_vehicle:
            if self._last_player_had_vehicle:
                self._reset_session_state()
            self._last_player_had_vehicle = False
            self._last_session_elapsed = None
            self._last_lap_number = None
            return

        session_changed = (
            self._last_session_id is not None
            and snapshot.session_id != self._last_session_id
        )
        if session_changed or (
            self._last_session_elapsed is not None
            and snapshot.session_elapsed + 2.0 < self._last_session_elapsed
        ) or (
            self._last_lap_number is not None
            and snapshot.lap_number < self._last_lap_number
        ):
            self._reset_session_state()

        self._last_player_had_vehicle = True
        self._last_session_elapsed = snapshot.session_elapsed
        self._last_lap_number = snapshot.lap_number
        self._last_session_id = snapshot.session_id

    @staticmethod
    def _damage_percent(severity: int) -> int:
        return {1: 35, 2: 75}.get(severity, 0)

    @classmethod
    def _touring_damage_zones(
        cls,
        zones: tuple[int, int, int, int, int, int, int, int],
    ) -> tuple[int, int, int, int, int, int, int, int]:
        damage = tuple(cls._damage_percent(severity) for severity in zones)
        # LMU mDentSeverity is bodywork around the car. Keep its order intact;
        # the touring widget paints these eight values as silhouette segments.
        return damage

    def _standings_snapshot(
        self,
        snapshot: LmuSharedMemorySnapshot,
    ) -> StandingsData:
        entries = [
            entry
            for entry in snapshot.scoring_entries
            if entry.vehicle_class
        ]
        player_entry = next(
            (entry for entry in entries if entry.is_player),
            None,
        )
        player_class = (
            player_entry.vehicle_class
            if player_entry is not None
            else (entries[0].vehicle_class if entries else "LMU")
        )
        category = self._standings_category(entries, player_class)
        session_name = self._session_name(snapshot.session_id)
        sorted_entries = sorted(entries, key=self._standings_sort_key(session_name))
        self._update_lap_history(sorted_entries)
        fastest_lap = min(
            (
                entry.best_lap_time
                for entry in sorted_entries
                if entry.best_lap_time > 0
            ),
            default=0.0,
        )
        standings_entries: list[StandingEntry] = []
        lap_history = self._standings_lap_history(snapshot)
        for class_entries in self._standings_class_groups(
            sorted_entries,
            player_class,
        ):
            for index, entry in enumerate(class_entries):
                gap_to_ahead, laps_to_ahead = self._gap_to_ahead(
                    entry,
                    class_entries[index - 1] if index > 0 else None,
                )
                standings_entries.append(
                    StandingEntry(
                        position=index + 1,
                        driver_name=entry.driver_name,
                        team_id=255,
                        team_name=entry.vehicle_name,
                        gap_to_ahead=gap_to_ahead,
                        fastest_lap_time=entry.best_lap_time,
                        last_lap_time=entry.last_lap_time,
                        vehicle_class=entry.vehicle_class,
                        tyre_compound=entry.tyre_compound,
                        lap_deltas_to_player=self._lap_deltas_to_player(
                            entry.driver_name,
                            player_entry.driver_name if player_entry else "",
                            lap_history,
                        ),
                        laps_to_ahead=laps_to_ahead,
                        is_player=entry.is_player,
                        has_session_fastest_lap=(
                            fastest_lap > 0
                            and abs(entry.best_lap_time - fastest_lap) < 0.0005
                        ),
                        last_lap_is_personal_best=(
                            entry.last_lap_time > 0
                            and entry.best_lap_time > 0
                            and abs(entry.last_lap_time - entry.best_lap_time)
                            < 0.0005
                        ),
                    )
                )

        timed_race = self._is_timed_race(snapshot)
        current_lap = self._current_standings_lap(
            snapshot,
            player_entry,
            timed_race,
        )
        remaining_seconds = 0
        estimated_laps_remaining = 0
        total_seconds = (
            round(snapshot.session_end)
            if timed_race and snapshot.session_end > 0
            else 0
        )
        if timed_race:
            remaining = snapshot.session_time_remaining
            if remaining <= 0 and snapshot.session_end > 0:
                remaining = snapshot.session_end - snapshot.session_elapsed
            remaining_seconds = max(0, round(remaining))
            leader_lap_time = self._leader_lap_time(sorted_entries)
            if leader_lap_time > 0 and remaining_seconds > 0:
                estimated_laps_remaining = math.ceil(
                    remaining_seconds / leader_lap_time
                )
        return StandingsData(
            session_name=session_name,
            category=category,
            car_count=len(sorted_entries),
            current_lap=current_lap,
            total_laps=0 if timed_race else max(0, snapshot.session_max_laps),
            elapsed_seconds=max(0, round(snapshot.session_elapsed)),
            total_seconds=total_seconds,
            remaining_seconds=remaining_seconds,
            estimated_laps_remaining=estimated_laps_remaining,
            timed_race=timed_race,
            entries=tuple(standings_entries),
        )

    @staticmethod
    def _standings_class_groups(
        entries: list[LmuScoringEntrySnapshot],
        player_class: str,
    ) -> list[list[LmuScoringEntrySnapshot]]:
        grouped: dict[str, list[LmuScoringEntrySnapshot]] = {}
        order: list[str] = []
        for entry in entries:
            class_name = entry.vehicle_class or "LMU"
            if class_name not in grouped:
                grouped[class_name] = []
                order.append(class_name)
            grouped[class_name].append(entry)
        ordered_classes = []
        if player_class in grouped:
            ordered_classes.append(player_class)
        ordered_classes.extend(
            class_name for class_name in order if class_name != player_class
        )
        return [grouped[class_name] for class_name in ordered_classes]

    @staticmethod
    def _standings_category(
        entries: list[LmuScoringEntrySnapshot],
        player_class: str,
    ) -> str:
        classes = {
            entry.vehicle_class
            for entry in entries
            if entry.vehicle_class
        }
        if len(classes) > 1:
            return "MULTICLASS"
        return player_class or (next(iter(classes), "LMU"))

    @staticmethod
    def _standings_sort_key(session_name: str):
        if session_name != "RACE":
            return lambda entry: (
                entry.best_lap_time <= 0,
                entry.best_lap_time if entry.best_lap_time > 0 else math.inf,
                entry.overall_position if entry.overall_position > 0 else 999,
            )
        return lambda entry: (
            -entry.total_laps,
            -entry.lap_distance,
            entry.overall_position,
        )

    def _relatives_snapshot(
        self,
        snapshot: LmuSharedMemorySnapshot,
        current_lap_time: float,
    ) -> RelativesData:
        entries = [
            entry
            for entry in snapshot.scoring_entries
            if entry.overall_position > 0
        ]
        player = next((entry for entry in entries if entry.is_player), None)
        track_length = self._estimated_track_length(entries)
        if player is None or track_length <= 1.0:
            return RelativesData()

        reference_lap = (
            player.estimated_lap_time
            or player.best_lap_time
            or player.last_lap_time
            or snapshot.best_lap_time
            or snapshot.last_lap_time
            or self._projected_current_lap_time(
                current_lap_time,
                player.lap_distance,
                track_length,
            )
        )
        player_total = player.total_laps + self._lap_fraction(
            player.lap_distance,
            track_length,
        )
        relatives: list[RelativeEntry] = []
        for entry in entries:
            raw_delta = (
                entry.total_laps
                + self._lap_fraction(entry.lap_distance, track_length)
                - player_total
            )
            wrapped_delta = (
                0.0 if entry.is_player else self._wrap_lap_delta(raw_delta)
            )
            time_to_player = self._relative_time_gap(
                entry,
                player,
                wrapped_delta,
                reference_lap,
            )
            sortable_distance = (
                time_to_player / reference_lap
                if reference_lap > 0
                else wrapped_delta
            )
            relatives.append(
                RelativeEntry(
                    position=entry.overall_position,
                    driver_name=entry.driver_name,
                    distance_to_player=sortable_distance,
                    time_to_player=time_to_player,
                    lap_difference=entry.total_laps - player.total_laps,
                    is_player=entry.is_player,
                )
            )
        return RelativesData(
            entries=tuple(
                sorted(relatives, key=lambda entry: entry.distance_to_player)
            )
        )

    @staticmethod
    def _session_name(session_id: int) -> str:
        if session_id in (5, 6, 7, 8):
            return "QUALIFY"
        if session_id >= 10:
            return "RACE"
        return "PRACTICE"

    @staticmethod
    def _is_timed_race(snapshot: LmuSharedMemorySnapshot) -> bool:
        return (
            snapshot.session_max_laps <= 0
            or snapshot.session_max_laps >= LMU_UNLIMITED_LAPS_SENTINEL
        )

    @staticmethod
    def _current_standings_lap(
        snapshot: LmuSharedMemorySnapshot,
        player_entry,
        timed_race: bool,
    ) -> int:
        if player_entry is None:
            return max(0, snapshot.lap_number)
        current_lap = max(1, player_entry.total_laps + 1)
        if timed_race or snapshot.session_max_laps <= 0:
            return current_lap
        return min(snapshot.session_max_laps, current_lap)

    @staticmethod
    def _leader_lap_time(entries) -> float:
        if not entries:
            return 0.0
        leader = entries[0]
        if leader.last_lap_time > 0:
            return leader.last_lap_time
        return max(0.0, leader.best_lap_time)

    def _estimated_track_length(self, entries) -> float:
        current_max = max(
            (entry.lap_distance for entry in entries if entry.lap_distance > 1.0),
            default=0.0,
        )
        self._track_length_estimate = max(self._track_length_estimate, current_max)
        return self._track_length_estimate

    @staticmethod
    def _lap_fraction(lap_distance: float, track_length: float) -> float:
        if track_length <= 0:
            return 0.0
        return min(1.0, max(0.0, lap_distance / track_length))

    @staticmethod
    def _wrap_lap_delta(delta: float) -> float:
        return ((delta + 0.5) % 1.0) - 0.5

    @classmethod
    def _relative_time_gap(
        cls,
        entry,
        player,
        wrapped_delta: float,
        reference_lap: float,
    ) -> float:
        if entry.is_player:
            return 0.0
        if (
            reference_lap > 0
            and entry.time_into_lap > 0
            and player.time_into_lap > 0
        ):
            return cls._wrap_time_delta(
                entry.time_into_lap - player.time_into_lap,
                reference_lap,
            )
        return wrapped_delta * reference_lap if reference_lap > 0 else 0.0

    @staticmethod
    def _wrap_time_delta(delta: float, reference_lap: float) -> float:
        if reference_lap <= 0:
            return delta
        return ((delta + reference_lap / 2.0) % reference_lap) - (
            reference_lap / 2.0
        )

    @classmethod
    def _projected_current_lap_time(
        cls,
        current_lap_time: float,
        lap_distance: float,
        track_length: float,
    ) -> float:
        progress = cls._lap_fraction(lap_distance, track_length)
        if current_lap_time <= 0 or progress <= 0.01:
            return 0.0
        return current_lap_time / progress

    @staticmethod
    def _gap_to_ahead(entry, ahead) -> tuple[float, int]:
        if ahead is None:
            return 0.0, 0
        lap_gap = max(0, ahead.total_laps - entry.total_laps)
        if lap_gap > 0:
            return 0.0, lap_gap
        if (
            entry.laps_behind_leader == ahead.laps_behind_leader
            and entry.time_behind_leader > 0
            and ahead.time_behind_leader >= 0
        ):
            return max(0.0, entry.time_behind_leader - ahead.time_behind_leader), 0
        if entry.time_behind_next > 0 and entry.laps_behind_next <= 0:
            return entry.time_behind_next, 0
        return 0.0, 0

    def _update_lap_history(self, entries) -> None:
        for entry in entries:
            if entry.last_lap_time <= 0 or entry.total_laps <= 0:
                continue
            previous_lap = self._last_scored_lap.get(entry.driver_name)
            history = self._lap_history.setdefault(
                entry.driver_name,
                deque(maxlen=3),
            )
            if previous_lap == entry.total_laps:
                for index, (lap_number, lap_time) in enumerate(history):
                    if lap_number == entry.total_laps:
                        if abs(lap_time - entry.last_lap_time) > 0.0005:
                            history[index] = (
                                entry.total_laps,
                                entry.last_lap_time,
                            )
                        break
                continue
            history.appendleft((entry.total_laps, entry.last_lap_time))
            self._last_scored_lap[entry.driver_name] = entry.total_laps

    def _standings_lap_history(
        self,
        snapshot: LmuSharedMemorySnapshot,
    ) -> Mapping[str, tuple[tuple[int, float], ...]]:
        history = {
            driver_name: tuple(driver_history)
            for driver_name, driver_history in self._lap_history.items()
        }
        if snapshot.history_lap_times:
            history = self._merge_lap_histories(
                snapshot.history_lap_times,
                history,
            )
        return history

    @staticmethod
    def _merge_lap_histories(
        base: Mapping[str, tuple[tuple[int, float], ...]],
        overlay: Mapping[str, tuple[tuple[int, float], ...]],
    ) -> dict[str, tuple[tuple[int, float], ...]]:
        driver_names = set(base) | set(overlay)
        merged: dict[str, tuple[tuple[int, float], ...]] = {}
        for driver_name in driver_names:
            laps_by_number: dict[int, float] = {}
            for lap_number, lap_time in base.get(driver_name, ()):
                if lap_number > 0 and lap_time > 0:
                    laps_by_number[lap_number] = lap_time
            for lap_number, lap_time in overlay.get(driver_name, ()):
                if lap_number > 0 and lap_time > 0:
                    laps_by_number[lap_number] = lap_time
            merged[driver_name] = tuple(
                sorted(
                    laps_by_number.items(),
                    key=lambda item: item[0],
                    reverse=True,
                )[:3]
            )
        return merged

    @staticmethod
    def _lap_deltas_to_player(
        driver_name: str,
        player_name: str,
        lap_history: Mapping[str, tuple[tuple[int, float], ...]],
    ) -> tuple[float | None, float | None, float | None]:
        player_laps = lap_history.get(player_name, ())
        driver_laps = lap_history.get(driver_name, ())
        driver_by_lap = {
            lap_number: lap_time
            for lap_number, lap_time in driver_laps
        }
        deltas: list[float | None] = []
        for index in range(3):
            if index < len(player_laps):
                lap_number, player_lap_time = player_laps[index]
                driver_lap_time = driver_by_lap.get(lap_number)
                if driver_lap_time is not None:
                    deltas.append(driver_lap_time - player_lap_time)
                else:
                    deltas.append(None)
            else:
                deltas.append(None)
        return tuple(deltas)

    def _update_fuel_consumption(
        self,
        snapshot: LmuSharedMemorySnapshot,
    ) -> None:
        if not snapshot.player_has_vehicle:
            self._current_lap = None
            self._fuel_at_lap_start = None
            self._fuel_consumption.clear()
            return

        if self._current_lap is None:
            self._current_lap = snapshot.lap_number
            return
        if snapshot.lap_number <= self._current_lap:
            return

        if self._fuel_at_lap_start is not None:
            consumption = self._fuel_at_lap_start - snapshot.fuel_litres
            if 0 < consumption <= max(1.0, snapshot.fuel_capacity_litres):
                self._fuel_consumption.append(consumption)
        self._current_lap = snapshot.lap_number
        self._fuel_at_lap_start = snapshot.fuel_litres

    def _update_timing_state(self, snapshot: LmuSharedMemorySnapshot) -> None:
        personal_sectors = (
            snapshot.history_personal_best_sectors
            or self._personal_sector_bests(snapshot)
        )
        self._personal_best_sectors = self._sector_minima(
            self._personal_best_sectors,
            personal_sectors,
        )

        if self._timing_lap is None:
            self._timing_lap = snapshot.lap_number
            if snapshot.best_lap_time > 0 and snapshot.last_lap_time > 0:
                self._previous_lap_delta_to_best = (
                    snapshot.last_lap_time - snapshot.best_lap_time
                )
            return
        if snapshot.lap_number <= self._timing_lap:
            return

        previous_best = snapshot.best_lap_time
        if (
            snapshot.last_lap_time > 0
            and snapshot.best_lap_time >= snapshot.last_lap_time - 0.0005
        ):
            previous_best = min(
                (
                    value
                    for value in (
                        snapshot.best_lap_time,
                        snapshot.last_lap_time,
                    )
                    if value > 0
                ),
                default=0.0,
            )
        self._previous_lap_delta_to_best = (
            snapshot.last_lap_time - previous_best
            if previous_best > 0 and snapshot.last_lap_time > 0
            else float("nan")
        )

        last_sectors = self._last_lap_sectors(snapshot)
        if all(value > 0 for value in last_sectors):
            self._held_sector_times = last_sectors
            self._personal_best_sectors = self._sector_minima(
                self._personal_best_sectors,
                last_sectors,
            )
        self._timing_lap = snapshot.lap_number

    def _sector_state(
        self,
        snapshot: LmuSharedMemorySnapshot,
        current_lap_time: float,
    ) -> tuple[tuple[float, float, float], tuple[bool, bool, bool]]:
        if current_lap_time <= 10.0:
            latest_last_sectors = self._last_lap_sectors(snapshot)
            if self._sectors_match_lap(
                latest_last_sectors,
                snapshot.last_lap_time,
            ):
                self._held_sector_times = latest_last_sectors
            if all(value > 0 for value in self._held_sector_times):
                return self._held_sector_times, (True, True, True)

        sector_one = max(0.0, snapshot.current_sector_one)
        sector_two = max(
            0.0,
            snapshot.current_sector_two_cumulative - sector_one,
        )
        if snapshot.current_sector <= 0:
            return (current_lap_time, 0.0, 0.0), (False, False, False)
        if snapshot.current_sector == 1:
            return (
                sector_one,
                max(0.0, current_lap_time - sector_one),
                0.0,
            ), (sector_one > 0, False, False)
        return (
            sector_one,
            sector_two,
            max(
                0.0,
                current_lap_time - snapshot.current_sector_two_cumulative,
            ),
        ), (sector_one > 0, sector_two > 0, False)

    @staticmethod
    def _sectors_match_lap(
        sectors: tuple[float, float, float],
        lap_time: float,
    ) -> bool:
        return (
            lap_time > 0
            and all(value > 0 for value in sectors)
            and abs(sum(sectors) - lap_time) <= 0.002
        )

    @staticmethod
    def _last_lap_sectors(
        snapshot: LmuSharedMemorySnapshot,
    ) -> tuple[float, float, float]:
        return (
            snapshot.last_sector_one,
            max(
                0.0,
                snapshot.last_sector_two_cumulative
                - snapshot.last_sector_one,
            ),
            max(
                0.0,
                snapshot.last_lap_time
                - snapshot.last_sector_two_cumulative,
            ),
        )

    @staticmethod
    def _best_lap_sectors(
        snapshot: LmuSharedMemorySnapshot,
    ) -> tuple[float, float, float]:
        return (
            snapshot.best_lap_sector_one,
            max(
                0.0,
                snapshot.best_lap_sector_two_cumulative
                - snapshot.best_lap_sector_one,
            ),
            max(
                0.0,
                snapshot.best_lap_time
                - snapshot.best_lap_sector_two_cumulative,
            ),
        )

    @staticmethod
    def _personal_sector_bests(
        snapshot: LmuSharedMemorySnapshot,
    ) -> tuple[float, float, float]:
        best_lap_sectors = LmuTelemetryAdapter._best_lap_sectors(snapshot)
        return (
            snapshot.personal_best_sector_one,
            max(
                0.0,
                snapshot.personal_best_sector_two_cumulative
                - snapshot.personal_best_sector_one,
            ),
            best_lap_sectors[2],
        )

    @staticmethod
    def _sector_minima(
        current: tuple[float, float, float],
        candidate: tuple[float, float, float],
    ) -> tuple[float, float, float]:
        return tuple(
            min(existing, new) if existing > 0 and new > 0 else max(existing, new)
            for existing, new in zip(current, candidate)
        )

    def _update_completed_sector_bests(
        self,
        sector_times: tuple[float, float, float],
        completed: tuple[bool, bool, bool],
    ) -> None:
        values = list(self._personal_best_sectors)
        for index, is_completed in enumerate(completed):
            sector_time = sector_times[index]
            if not is_completed or sector_time <= 0:
                continue
            if values[index] <= 0 or sector_time < values[index]:
                values[index] = sector_time
        self._personal_best_sectors = tuple(values)

    def _capture_sector_references(
        self,
        snapshot: LmuSharedMemorySnapshot,
    ) -> None:
        current_sector = snapshot.current_sector
        personal = (
            snapshot.history_personal_best_sectors
            or self._personal_sector_bests(snapshot)
        )
        session = (
            snapshot.history_session_best_sectors
            or snapshot.session_best_sector_times
        )
        if current_sector != self._last_sector:
            completed_index = 2 if current_sector == 0 else current_sector - 1
            self._sector_personal_references[completed_index] = (
                self._personal_best_sectors[completed_index]
            )
            self._sector_session_references[completed_index] = (
                self._last_session_best_sectors[completed_index]
            )
        for index in range(3):
            if self._sector_personal_references[index] <= 0:
                self._sector_personal_references[index] = personal[index]
            if self._sector_session_references[index] <= 0:
                self._sector_session_references[index] = session[index]
        self._last_sector = current_sector
        self._last_session_best_sectors = session

    @staticmethod
    def _display_sector_references(
        current: tuple[float, float, float],
        completed: tuple[bool, bool, bool],
        frozen: list[float],
    ) -> tuple[float, float, float]:
        return tuple(
            frozen[index]
            if completed[index] and frozen[index] > 0
            else current[index]
            for index in range(3)
        )
