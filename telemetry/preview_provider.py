"""Simulated telemetry source used by the visual preview."""

from __future__ import annotations

import random
import math
import time

from PySide6.QtCore import QObject, QTimer, Qt

from events import EventBus
from telemetry.models import (
    CarConditionData,
    DrsData,
    RaceFlagData,
    RelativeEntry,
    RelativesData,
    StandingEntry,
    StandingsData,
    TelemetryData,
    TrackMapData,
    TrackMapVehicle,
    TyreCondition,
    WeatherData,
    WeatherForecastSample,
)


TELEMETRY_UPDATED_EVENT = "telemetry.updated"
DEFAULT_PREVIEW_REFRESH_RATE = 20


class PreviewProvider(QObject):
    """Publish simulated telemetry snapshots at a configured refresh rate."""

    def __init__(
        self,
        event_bus: EventBus,
        refresh_rate: int = DEFAULT_PREVIEW_REFRESH_RATE,
        *,
        random_source: random.Random | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        if refresh_rate <= 0:
            raise ValueError("Refresh rate must be greater than zero.")

        self._event_bus = event_bus
        self._random = random_source or random.Random()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(round(1000 / refresh_rate))
        self._timer.timeout.connect(self.publish_snapshot)
        self._vehicle_style = "formula"

    @property
    def is_running(self) -> bool:
        return self._timer.isActive()

    @property
    def interval_ms(self) -> int:
        return self._timer.interval()

    def start(self) -> None:
        """Start publishing simulated telemetry."""
        if not self._timer.isActive():
            self._timer.start()

    def stop(self) -> None:
        """Stop publishing simulated telemetry."""
        self._timer.stop()

    def set_vehicle_style(self, vehicle_style: str) -> None:
        self._vehicle_style = vehicle_style

    def publish_snapshot(self) -> TelemetryData:
        """Generate and publish one simulated telemetry snapshot."""
        telemetry = self.generate_snapshot()
        self._event_bus.publish(TELEMETRY_UPDATED_EVENT, telemetry)
        return telemetry

    def generate_snapshot(self) -> TelemetryData:
        """Create a normalized snapshot with plausible preview values."""
        fuel_remaining = self._random.uniform(5.0, 35.0)
        fuel_per_lap = self._random.uniform(1.5, 2.5)
        estimated_laps = fuel_remaining / fuel_per_lap
        ideal_lap_time = self._random.uniform(80.0, 90.0)
        delta_to_ideal = self._random.uniform(0.0, 1.5)
        current_lap_time = ideal_lap_time + delta_to_ideal
        best_lap_time = ideal_lap_time + self._random.uniform(0.1, 0.8)
        previous_lap_time = best_lap_time + self._random.uniform(-0.4, 1.2)
        now = time.monotonic()
        throttle, brake = self._pedal_preview_values(now)
        rpm_progress = (math.sin(now * 1.4) + 1.0) / 2.0
        drs_phase = int(now / 2.0) % 3
        engine_rpm = round(3500 + rpm_progress * 9500)
        speed_kph = round(75 + rpm_progress * 245)
        gear = min(8, max(1, round(1 + rpm_progress * 7)))
        standings = self._generate_standings()
        relatives = self._generate_relatives()
        track_map = self._generate_track_map()
        weather = self._generate_weather()

        return TelemetryData(
            timestamp=time.time(),
            throttle=throttle,
            brake=brake,
            steering=math.sin(now * 0.8) * 0.8,
            steering_angle_degrees=(
                math.sin(now * 0.8) * 144.0
            ),
            fuel_remaining=fuel_remaining,
            fuel_remaining_laps=estimated_laps,
            fuel_per_lap=fuel_per_lap,
            estimated_laps=estimated_laps,
            current_lap_time=current_lap_time,
            best_lap_time=min(best_lap_time, previous_lap_time),
            ideal_lap_time=ideal_lap_time,
            delta_to_ideal=delta_to_ideal,
            previous_lap_time=previous_lap_time,
            previous_lap_delta_to_best=previous_lap_time - best_lap_time,
            current_sector_times=(25.421, 28.637, 30.114),
            completed_sectors=(True, True, False),
            personal_best_sector_times=(25.421, 28.412, 29.984),
            session_best_sector_times=(25.204, 28.412, 29.801),
            speed_kph=speed_kph,
            gear=gear,
            suggested_gear=min(8, gear + 1) if rpm_progress > 0.72 else 0,
            engine_rpm=engine_rpm,
            rpm_warning_percent=round(rpm_progress * 100),
            ers_charge_percent=round((1.0 - rpm_progress * 0.72) * 100, 1),
            ers_mode=(
                "OVERTAKE"
                if rpm_progress > 0.78
                else "RECOVERING"
                if rpm_progress < 0.24
                else "MEDIUM"
            ),
            session_active=True,
            standings=standings,
            relatives=relatives,
            track_map=track_map,
            weather=weather,
            car_condition=CarConditionData(
                tyres=(
                    TyreCondition(82, 18),
                    TyreCondition(94, 21),
                    TyreCondition(105, 24),
                    TyreCondition(116, 27),
                ),
                front_left_wing_damage=12,
                front_right_wing_damage=38,
                rear_wing_damage=68,
                vehicle_style=self._vehicle_style,
                body_damage_zones=(
                    (0, 35, 0, 75, 0, 0, 0, 0)
                    if self._vehicle_style == "touring"
                    else (0, 0, 0, 0, 0, 0, 0, 0)
                ),
            ),
            race_flag=RaceFlagData("yellow"),
            drs=DrsData(("unavailable", "available", "active")[drs_phase]),
        )

    @staticmethod
    def _pedal_preview_values(now: float) -> tuple[float, float]:
        wave = math.sin(now * 0.85)
        throttle = max(0.0, min(1.0, ((wave + 1.0) / 2.0) ** 2))
        brake = max(0.0, min(1.0, ((1.0 - wave) / 2.0) ** 2))
        return throttle, brake

    def _generate_standings(self) -> StandingsData:
        drivers = (
            ("Oscar Piastri", 8),
            ("Lando Norris", 8),
            ("Max Verstappen", 2),
            ("George Russell", 0),
            ("Charles Leclerc", 1),
            ("Lewis Hamilton", 1),
            ("Kimi Antonelli", 0),
            ("Fernando Alonso", 4),
            ("Carlos Sainz", 3),
            ("Alex Albon", 3),
            ("Pierre Gasly", 5),
            ("Esteban Ocon", 7),
        )
        entries = []
        session_best = 81.842
        for index, (name, team_id) in enumerate(drivers):
            best = session_best + index * 0.137
            last = best if index in (0, 4, 8) else best + 0.3 + index * 0.02
            entries.append(
                StandingEntry(
                    position=index + 1,
                    driver_name=name,
                    team_id=team_id,
                    team_name="F1 Team",
                    gap_to_ahead=0.0 if index == 0 else 0.7 + index * 0.13,
                    fastest_lap_time=best,
                    last_lap_time=last,
                    vehicle_class="F1",
                    tyre_compound=("M", "H", "S", "I", "W")[index % 5],
                    lap_deltas_to_player=(
                        (index - 7) * 0.083,
                        (index - 7) * -0.061,
                        (index - 7) * 0.047,
                    ),
                    last_pit_stop_lap=12 + index % 4,
                    last_pit_stop_duration=2.1 + (index % 5) * 0.2,
                    time_penalty_seconds=10 if index == 4 else 0,
                    unserved_drive_through_penalties=1 if index == 6 else 0,
                    unserved_stop_go_penalties=1 if index == 9 else 0,
                    is_player=index == 7,
                    has_session_fastest_lap=index == 0,
                    last_lap_is_personal_best=abs(last - best) < 0.0005,
                )
            )
        return StandingsData(
            session_name="RACE",
            category="F1",
            car_count=len(entries),
            current_lap=18,
            total_laps=57,
            entries=tuple(entries),
        )

    def _generate_relatives(self) -> RelativesData:
        drivers = (
            (4, "George Russell", -520.0, -8.6, -1),
            (9, "Carlos Sainz", -185.0, -3.1, 0),
            (2, "Lando Norris", -72.0, -1.2, 0),
            (8, "Fernando Alonso", 0.0, 0.0, 0),
            (12, "Pierre Gasly", 48.0, 0.8, 0),
            (6, "Lewis Hamilton", 134.0, 2.2, 0),
            (1, "Oscar Piastri", 390.0, 6.5, 1),
        )
        return RelativesData(
            entries=tuple(
                RelativeEntry(
                    position=position,
                    driver_name=name,
                    distance_to_player=distance,
                    time_to_player=time_gap,
                    lap_difference=lap_difference,
                    is_player=distance == 0,
                )
                for position, name, distance, time_gap, lap_difference in drivers
            )
        )

    def _generate_track_map(self) -> TrackMapData:
        progress = (time.monotonic() * 0.04) % 1.0
        vehicles = []
        for index, offset in enumerate((-0.20, -0.08, 0.0, 0.11, 0.24, 0.38)):
            lap_progress = (progress + offset) % 1.0
            angle = math.tau * lap_progress
            radius_x = 480.0 + 90.0 * math.sin(angle * 2.0)
            radius_y = 310.0 + 55.0 * math.cos(angle * 3.0)
            vehicles.append(
                TrackMapVehicle(
                    position=index + 1,
                    driver_name=f"Driver {index + 1}",
                    vehicle_class="GT3",
                    lap_distance=lap_progress * 5_000.0,
                    total_laps=18 + (1 if offset > 0.32 else 0),
                    world_x=math.cos(angle) * radius_x,
                    world_y=math.sin(angle) * radius_y,
                    is_player=index == 2,
                )
            )
        return TrackMapData(
            game="preview",
            track_name="Preview",
            session_id=1,
            lap_number=18,
            track_length=5_000.0,
            vehicles=tuple(vehicles),
        )

    def _generate_weather(self) -> WeatherData:
        conditions = ("clear", "light_cloud", "overcast", "light_rain")
        condition = conditions[int(time.monotonic() / 4) % len(conditions)]
        rain = {
            "clear": 0.0,
            "light_cloud": 0.0,
            "overcast": 8.0,
            "light_rain": 36.0,
        }[condition]
        return WeatherData(
            condition=condition,
            air_temp_c=24.0,
            track_temp_c=34.0,
            rain_intensity_percent=rain,
            track_wetness_percent=max(0.0, rain - 12.0),
            wind_speed_mps=4.4,
            wind_direction_degrees=135.0,
            humidity_percent=62.0,
            cloud_cover_percent={
                "clear": 5.0,
                "light_cloud": 38.0,
                "overcast": 86.0,
                "light_rain": 92.0,
            }[condition],
            forecast=(
                WeatherForecastSample(10, "light_cloud", 24.0, 34.0, 15.0),
                WeatherForecastSample(20, "overcast", 23.0, 31.0, 35.0),
                WeatherForecastSample(30, "light_rain", 22.0, 29.0, 60.0),
            ),
        )
