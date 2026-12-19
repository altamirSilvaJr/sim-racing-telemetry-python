"""Parser and consolidation state for F1 25 UDP packets."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import logging
import math
import struct
import time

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


PACKET_FORMAT = 2025
MAX_CARS = 22

PACKET_ID_MOTION = 0
PACKET_ID_SESSION = 1
PACKET_ID_LAP_DATA = 2
PACKET_ID_EVENT = 3
PACKET_ID_PARTICIPANTS = 4
PACKET_ID_CAR_TELEMETRY = 6
PACKET_ID_CAR_STATUS = 7
PACKET_ID_CAR_DAMAGE = 10
PACKET_ID_SESSION_HISTORY = 11

HEADER_STRUCT = struct.Struct("<HBBBBBQfIIBB")
HEADER_SIZE = HEADER_STRUCT.size

CAR_TELEMETRY_SIZE = 60
CAR_STATUS_SIZE = 55
LAP_DATA_SIZE = 57
LAP_HISTORY_SIZE = 14
CAR_DAMAGE_SIZE = 46
SECTOR_RESULT_HOLD_SECONDS = 10.0
ERS_MAX_ENERGY_JOULES = 4_000_000.0
LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PacketHeader:
    packet_format: int
    game_year: int
    game_major_version: int
    game_minor_version: int
    packet_version: int
    packet_id: int
    session_uid: int
    session_time: float
    frame_identifier: int
    overall_frame_identifier: int
    player_car_index: int
    secondary_player_car_index: int


class F1PacketParser:
    """Convert F1 25 packet fragments into normalized telemetry snapshots."""

    def __init__(self) -> None:
        self._session_uid: int | None = None
        self._reset_state()

    def _reset_state(self) -> None:
        self._throttle = 0.0
        self._brake = 0.0
        self._steering = 0.0
        self._speed_kph = 0
        self._gear = 0
        self._suggested_gear = 0
        self._engine_rpm = 0
        self._rpm_warning_percent = 0
        self._drs_active = False
        self._drs_allowed = False
        self._tyre_temperatures = (0, 0, 0, 0)
        self._tyre_wear = (0.0, 0.0, 0.0, 0.0)
        self._front_left_wing_damage = 0
        self._front_right_wing_damage = 0
        self._rear_wing_damage = 0
        self._player_car_index = 0
        self._active_car_count = 0
        self._participant_names: dict[int, str] = {}
        self._participant_team_ids: dict[int, int] = {}
        self._car_positions: dict[int, int] = {}
        self._car_current_laps: dict[int, int] = {}
        self._car_lap_distances: dict[int, float] = {}
        self._car_total_distances: dict[int, float] = {}
        self._car_world_positions: dict[int, tuple[float, float]] = {}
        self._car_last_laps: dict[int, float] = {}
        self._car_best_laps: dict[int, float] = {}
        self._car_best_sectors: dict[int, tuple[float, float, float]] = {}
        self._car_lap_history: dict[int, dict[int, float]] = {}
        self._car_gaps_to_ahead: dict[int, float] = {}
        self._car_tyre_compounds: dict[int, str] = {}
        self._car_last_pit_stops: dict[int, tuple[int, float]] = {}
        self._car_penalties: dict[int, tuple[int, int, int]] = {}
        self._vehicle_fia_flag = 0
        self._safety_car_status = 0
        self._event_flag = ""
        self._total_laps = 0
        self._track_length = 0
        self._session_time_left = 0
        self._session_duration = 0
        self._session_type_id: int | None = None
        self._session_name = ""
        self._track_id = 0
        self._track_name = "F1 Track"
        self._session_active = False
        self._game_paused = False
        self._weather = 0
        self._air_temperature_c = math.nan
        self._track_temperature_c = math.nan
        self._weather_forecast: tuple[WeatherForecastSample, ...] = ()
        self._fuel_remaining = 0.0
        self._fuel_remaining_laps = 0.0
        self._ers_charge_percent = 0.0
        self._ers_mode = "OFF"
        self._previous_ers_harvested_total: float | None = None
        self._fuel_consumption: deque[float] = deque(maxlen=3)
        self._fuel_at_lap_start: float | None = None
        self._current_lap_number: int | None = None
        self._current_lap_time = 0.0
        self._best_lap_time = 0.0
        self._ideal_lap_time = 0.0
        self._previous_lap_time = 0.0
        self._previous_lap_delta_to_best = float("nan")
        self._current_sector_times = (0.0, 0.0, 0.0)
        self._completed_sectors = (False, False, False)
        self._zero_fuel_samples = 0
        self._fuel_data_restricted = False

    @property
    def fuel_data_restricted(self) -> bool:
        return self._fuel_data_restricted

    def parse(self, packet: bytes) -> TelemetryData | None:
        """Parse one datagram and return the consolidated state when supported."""
        header = self.parse_header(packet)
        if header is None:
            return None
        if self._session_uid is None:
            self._session_uid = header.session_uid
        elif header.session_uid != self._session_uid:
            LOGGER.info(
                "F1 25 session changed from %s to %s",
                self._session_uid,
                header.session_uid,
            )
            self._reset_state()
            self._session_uid = header.session_uid

        self._player_car_index = header.player_car_index
        parsed = False
        if header.packet_id == PACKET_ID_MOTION:
            parsed = self._parse_motion(packet)
        elif header.packet_id == PACKET_ID_SESSION:
            parsed = self._parse_session(packet)
        elif header.packet_id == PACKET_ID_CAR_TELEMETRY:
            parsed = self._parse_car_telemetry(packet, header.player_car_index)
        elif header.packet_id == PACKET_ID_CAR_STATUS:
            parsed = self._parse_car_status(packet, header.player_car_index)
        elif header.packet_id == PACKET_ID_CAR_DAMAGE:
            parsed = self._parse_car_damage(packet, header.player_car_index)
        elif header.packet_id == PACKET_ID_LAP_DATA:
            parsed = self._parse_lap_data(packet, header.player_car_index)
        elif header.packet_id == PACKET_ID_EVENT:
            parsed = self._parse_event(packet)
        elif header.packet_id == PACKET_ID_SESSION_HISTORY:
            parsed = self._parse_session_history(packet, header.player_car_index)
        elif header.packet_id == PACKET_ID_PARTICIPANTS:
            parsed = self._parse_participants(packet)
        else:
            LOGGER.debug("Ignoring unsupported F1 25 packet ID %s", header.packet_id)

        if not parsed:
            return None
        return self.snapshot()

    def parse_header(self, packet: bytes) -> PacketHeader | None:
        """Validate and decode the common F1 25 packet header."""
        if len(packet) < HEADER_SIZE:
            LOGGER.debug("Ignoring packet shorter than header: %s bytes", len(packet))
            return None

        values = HEADER_STRUCT.unpack_from(packet)
        header = PacketHeader(*values)
        if header.packet_format != PACKET_FORMAT:
            LOGGER.debug("Ignoring packet format %s", header.packet_format)
            return None
        if header.game_year != 25:
            LOGGER.debug("Ignoring game year %s", header.game_year)
            return None
        if header.player_car_index >= MAX_CARS:
            LOGGER.warning(
                "Ignoring invalid player car index %s",
                header.player_car_index,
            )
            return None
        return header

    def snapshot(self) -> TelemetryData:
        fuel_per_lap = (
            sum(self._fuel_consumption) / len(self._fuel_consumption)
            if self._fuel_consumption
            else 0.0
        )
        if self._fuel_remaining_laps > 0:
            estimated_laps = self._fuel_remaining_laps
        elif fuel_per_lap > 0:
            estimated_laps = self._fuel_remaining / fuel_per_lap
        else:
            estimated_laps = 0.0

        delta = (
            self._current_lap_time - self._ideal_lap_time
            if self._ideal_lap_time > 0
            else 0.0
        )
        return TelemetryData(
            timestamp=time.time(),
            throttle=self._throttle,
            brake=self._brake,
            steering=self._steering,
            steering_angle_degrees=self._steering * 180.0,
            fuel_remaining=self._fuel_remaining,
            fuel_remaining_laps=self._fuel_remaining_laps,
            fuel_per_lap=fuel_per_lap,
            estimated_laps=estimated_laps,
            current_lap_time=self._current_lap_time,
            best_lap_time=self._best_lap_time,
            ideal_lap_time=self._ideal_lap_time,
            delta_to_ideal=delta,
            previous_lap_time=self._previous_lap_time,
            previous_lap_delta_to_best=self._previous_lap_delta_to_best,
            current_sector_times=self._current_sector_times,
            completed_sectors=self._completed_sectors,
            personal_best_sector_times=self._car_best_sectors.get(
                self._player_car_index,
                (0.0, 0.0, 0.0),
            ),
            session_best_sector_times=self._session_best_sectors(),
            speed_kph=self._speed_kph,
            gear=self._gear,
            suggested_gear=self._suggested_gear,
            engine_rpm=self._engine_rpm,
            rpm_warning_percent=self._rpm_warning_percent,
            ers_charge_percent=self._ers_charge_percent,
            ers_mode=self._ers_mode,
            session_active=self._session_active,
            game_paused=self._game_paused,
            standings=self._standings_snapshot(),
            relatives=self._relatives_snapshot(),
            track_map=self._track_map_snapshot(),
            weather=self._weather_snapshot(),
            car_condition=self._car_condition_snapshot(),
            race_flag=RaceFlagData(self._active_race_flag()),
            drs=DrsData(self._drs_state()),
        )

    def _weather_snapshot(self) -> WeatherData:
        return WeatherData(
            condition=_f1_weather_condition(self._weather),
            air_temp_c=float(self._air_temperature_c),
            track_temp_c=float(self._track_temperature_c),
            rain_intensity_percent=_f1_rain_intensity(self._weather),
            forecast=self._weather_forecast,
        )

    def _active_race_flag(self) -> str:
        if self._event_flag:
            return self._event_flag
        if self._safety_car_status in (1, 3):
            return "safety_car"
        if self._safety_car_status == 2:
            return "virtual_safety_car"
        return {
            1: "green",
            2: "blue",
            3: "yellow",
        }.get(self._vehicle_fia_flag, "")

    def _drs_state(self) -> str:
        if self._drs_active:
            return "active"
        if self._drs_allowed:
            return "available"
        return "unavailable"

    def _car_condition_snapshot(self) -> CarConditionData:
        return CarConditionData(
            tyres=tuple(
                TyreCondition(float(temperature), float(wear))
                for temperature, wear in zip(
                    self._tyre_temperatures,
                    self._tyre_wear,
                )
            ),
            front_left_wing_damage=self._front_left_wing_damage,
            front_right_wing_damage=self._front_right_wing_damage,
            rear_wing_damage=self._rear_wing_damage,
        )

    def _standings_snapshot(self) -> StandingsData:
        fastest_session_lap = min(
            (lap for lap in self._car_best_laps.values() if lap > 0),
            default=0.0,
        )
        entries: list[StandingEntry] = []
        player_laps = self._recent_player_laps()
        sorted_indices = sorted(self._car_positions, key=self._standings_sort_key())
        for display_index, car_index in enumerate(sorted_indices, start=1):
            position = self._car_positions[car_index]
            if position <= 0:
                continue
            best_lap = self._car_best_laps.get(car_index, 0.0)
            last_lap = self._car_last_laps.get(car_index, 0.0)
            team_id = self._participant_team_ids.get(car_index, 255)
            pit_lap, pit_duration = self._car_last_pit_stops.get(
                car_index,
                (0, 0.0),
            )
            entries.append(
                StandingEntry(
                    position=display_index if self._session_name != "RACE" else position,
                    driver_name=self._participant_names.get(
                        car_index,
                        f"Driver {car_index + 1}",
                    ),
                    team_id=team_id,
                    team_name=_team_name(team_id),
                    gap_to_ahead=self._car_gaps_to_ahead.get(car_index, 0.0),
                    fastest_lap_time=best_lap,
                    last_lap_time=last_lap,
                    vehicle_class="F1",
                    tyre_compound=self._car_tyre_compounds.get(
                        car_index,
                        "",
                    ),
                    lap_deltas_to_player=self._lap_deltas_to_player(
                        car_index,
                        player_laps,
                    ),
                    last_pit_stop_lap=pit_lap,
                    last_pit_stop_duration=pit_duration,
                    time_penalty_seconds=self._car_penalties.get(
                        car_index,
                        (0, 0, 0),
                    )[0],
                    unserved_drive_through_penalties=self._car_penalties.get(
                        car_index,
                        (0, 0, 0),
                    )[1],
                    unserved_stop_go_penalties=self._car_penalties.get(
                        car_index,
                        (0, 0, 0),
                    )[2],
                    is_player=car_index == self._player_car_index,
                    has_session_fastest_lap=(
                        fastest_session_lap > 0
                        and abs(best_lap - fastest_session_lap) < 0.0005
                    ),
                    last_lap_is_personal_best=(
                        last_lap > 0
                        and best_lap > 0
                        and abs(last_lap - best_lap) < 0.0005
                    ),
                )
            )

        leader_index = next(
            (
                index
                for index, position in self._car_positions.items()
                if position == 1
            ),
            None,
        )
        current_lap = (
            self._car_current_laps.get(leader_index, 0)
            if leader_index is not None
            else 0
        )
        timed_race = self._total_laps == 0 and self._session_duration > 0
        return StandingsData(
            session_name=self._session_name,
            category="F1",
            car_count=self._active_car_count or len(entries),
            current_lap=current_lap,
            total_laps=self._total_laps,
            elapsed_seconds=max(
                0,
                self._session_duration - self._session_time_left,
            ),
            total_seconds=self._session_duration,
            timed_race=timed_race,
            entries=tuple(entries),
        )

    def _standings_sort_key(self):
        if self._session_name != "RACE":
            return lambda index: (
                self._car_best_laps.get(index, 0.0) <= 0,
                (
                    self._car_best_laps.get(index, 0.0)
                    if self._car_best_laps.get(index, 0.0) > 0
                    else math.inf
                ),
                self._car_positions[index],
            )
        return lambda index: self._car_positions[index]

    def _session_best_sectors(self) -> tuple[float, float, float]:
        return tuple(
            min(
                (
                    sectors[index]
                    for sectors in self._car_best_sectors.values()
                    if sectors[index] > 0
                ),
                default=0.0,
            )
            for index in range(3)
        )

    def _relatives_snapshot(self) -> RelativesData:
        player_index = self._player_car_index
        if (
            player_index not in self._car_total_distances
            or self._track_length <= 0
        ):
            return RelativesData()

        player_total = self._car_total_distances[player_index]
        entries: list[RelativeEntry] = []
        for car_index, total_distance in self._car_total_distances.items():
            position = self._car_positions.get(car_index, 0)
            if position <= 0:
                continue
            raw_distance = total_distance - player_total
            if car_index == player_index:
                track_distance = 0.0
                lap_difference = 0
            else:
                track_distance = _wrapped_track_distance(
                    raw_distance,
                    self._track_length,
                )
                lap_difference = round(
                    (raw_distance - track_distance) / self._track_length
                )
            entries.append(
                RelativeEntry(
                    position=position,
                    driver_name=self._participant_names.get(
                        car_index,
                        f"Driver {car_index + 1}",
                    ),
                    distance_to_player=track_distance,
                    time_to_player=self._relative_time_gap(track_distance),
                    lap_difference=lap_difference,
                    is_player=car_index == player_index,
                )
            )
        return RelativesData(
            entries=tuple(
                sorted(entries, key=lambda entry: entry.distance_to_player)
            )
        )

    def _relative_time_gap(self, track_distance: float) -> float:
        reference_lap = (
            self._car_best_laps.get(self._player_car_index, 0.0)
            or self._car_last_laps.get(self._player_car_index, 0.0)
        )
        if reference_lap > 0 and self._track_length > 0:
            return track_distance / self._track_length * reference_lap

        speed_metres_per_second = self._speed_kph / 3.6
        if speed_metres_per_second > 1.0:
            return track_distance / speed_metres_per_second
        return 0.0

    def _track_map_snapshot(self) -> TrackMapData:
        vehicles: list[TrackMapVehicle] = []
        for car_index, lap_distance in self._car_lap_distances.items():
            position = self._car_positions.get(car_index, 0)
            if position <= 0:
                continue
            world_x, world_y = self._car_world_positions.get(
                car_index,
                (math.nan, math.nan),
            )
            vehicles.append(
                TrackMapVehicle(
                    position=position,
                    driver_name=self._participant_names.get(
                        car_index,
                        f"Driver {car_index + 1}",
                    ),
                    vehicle_class="F1",
                    lap_distance=max(0.0, lap_distance),
                    total_laps=max(0, self._car_current_laps.get(car_index, 0)),
                    world_x=world_x,
                    world_y=world_y,
                    is_player=car_index == self._player_car_index,
                )
            )
        return TrackMapData(
            game="f1_25",
            track_name=self._track_name,
            session_id=self._session_uid or 0,
            lap_number=self._car_current_laps.get(self._player_car_index, 0),
            lap_valid=True,
            track_length=float(self._track_length),
            vehicles=tuple(sorted(vehicles, key=lambda vehicle: vehicle.position)),
        )

    def _recent_player_laps(self) -> tuple[int, ...]:
        history = self._car_lap_history.get(self._player_car_index, {})
        return tuple(sorted(history, reverse=True)[:3])

    def _lap_deltas_to_player(
        self,
        car_index: int,
        player_laps: tuple[int, ...],
    ) -> tuple[float | None, ...]:
        player_history = self._car_lap_history.get(self._player_car_index, {})
        car_history = self._car_lap_history.get(car_index, {})
        return tuple(
            (
                car_history[lap_number] - player_history[lap_number]
                if lap_number in car_history
                else None
            )
            for lap_number in player_laps
        )

    def _parse_session(self, packet: bytes) -> bool:
        offset = HEADER_SIZE
        if len(packet) < offset + 15:
            return False
        session_type = packet[offset + 6]
        if (
            self._session_type_id is not None
            and session_type != self._session_type_id
        ):
            player_car_index = self._player_car_index
            self._reset_state()
            self._player_car_index = player_car_index
        self._session_type_id = session_type
        self._session_name = _f1_session_name(session_type)
        self._weather = packet[offset]
        self._track_temperature_c = float(struct.unpack_from("<b", packet, offset + 1)[0])
        self._air_temperature_c = float(struct.unpack_from("<b", packet, offset + 2)[0])
        self._total_laps = packet[offset + 3]
        self._track_length = struct.unpack_from("<H", packet, offset + 4)[0]
        self._track_id = struct.unpack_from("<b", packet, offset + 7)[0]
        self._track_name = _f1_track_name(self._track_id)
        self._session_active = session_type != 0
        self._session_time_left = struct.unpack_from("<H", packet, offset + 9)[0]
        self._session_duration = struct.unpack_from("<H", packet, offset + 11)[0]
        self._game_paused = packet[offset + 14] != 0
        safety_car_offset = offset + 124
        if len(packet) > safety_car_offset:
            self._safety_car_status = packet[safety_car_offset]
        self._weather_forecast = self._parse_weather_forecast(packet, offset)
        return True

    def _parse_weather_forecast(
        self,
        packet: bytes,
        session_offset: int,
    ) -> tuple[WeatherForecastSample, ...]:
        count_offset = session_offset + 126
        samples_offset = session_offset + 127
        sample_size = 8
        if len(packet) <= count_offset:
            return ()
        count = min(64, packet[count_offset])
        samples: list[WeatherForecastSample] = []
        for index in range(count):
            offset = samples_offset + index * sample_size
            if len(packet) < offset + sample_size:
                break
            samples.append(
                WeatherForecastSample(
                    offset_minutes=packet[offset + 1],
                    condition=_f1_weather_condition(packet[offset + 2]),
                    track_temp_c=float(
                        struct.unpack_from("<b", packet, offset + 3)[0]
                    ),
                    air_temp_c=float(
                        struct.unpack_from("<b", packet, offset + 5)[0]
                    ),
                    rain_chance_percent=float(packet[offset + 7]),
                )
            )
        return tuple(samples)

    def _parse_motion(self, packet: bytes) -> bool:
        if len(packet) < HEADER_SIZE + MAX_CARS * 60:
            return False
        for car_index in range(MAX_CARS):
            offset = HEADER_SIZE + car_index * 60
            world_x, _, world_z = struct.unpack_from("<fff", packet, offset)
            self._car_world_positions[car_index] = (float(world_x), float(world_z))
        return True

    def _parse_event(self, packet: bytes) -> bool:
        offset = HEADER_SIZE
        if len(packet) < offset + 4:
            return False

        event_code = bytes(packet[offset : offset + 4])
        if event_code == b"SSTA":
            self._event_flag = ""
            self._safety_car_status = 0
            self._session_active = True
            self._game_paused = False
        elif event_code == b"SEND":
            self._event_flag = ""
            self._safety_car_status = 0
            self._vehicle_fia_flag = 0
            self._session_active = False
            self._game_paused = False
        elif event_code == b"CHQF":
            self._event_flag = "chequered"
        elif event_code == b"RDFL":
            self._event_flag = "red"
        elif event_code == b"SCAR" and len(packet) >= offset + 6:
            safety_car_type = packet[offset + 4]
            event_type = packet[offset + 5]
            if event_type in (0, 1):
                self._safety_car_status = safety_car_type
            elif event_type in (2, 3):
                self._safety_car_status = 0
                if event_type == 3 and self._event_flag == "red":
                    self._event_flag = ""
        return True

    def _parse_participants(self, packet: bytes) -> bool:
        offset = HEADER_SIZE
        if len(packet) <= offset:
            return False
        self._active_car_count = min(MAX_CARS, packet[offset])
        participant_size = (len(packet) - offset - 1) // MAX_CARS
        if participant_size < 55:
            return False

        for car_index in range(self._active_car_count):
            participant_offset = offset + 1 + car_index * participant_size
            if len(packet) < participant_offset + 55:
                break
            team_id = packet[participant_offset + 3]
            raw_name = packet[
                participant_offset + 7 : participant_offset + 55
            ]
            name = raw_name.split(b"\0", 1)[0].decode(
                "utf-8",
                errors="replace",
            )
            self._participant_names[car_index] = (
                name.strip() or f"Driver {car_index + 1}"
            )
            self._participant_team_ids[car_index] = team_id
        return True

    def _parse_car_telemetry(self, packet: bytes, car_index: int) -> bool:
        offset = HEADER_SIZE + car_index * CAR_TELEMETRY_SIZE
        if len(packet) < offset + CAR_TELEMETRY_SIZE:
            return False

        self._speed_kph = struct.unpack_from("<H", packet, offset)[0]
        self._throttle = _clamp(struct.unpack_from("<f", packet, offset + 2)[0])
        raw_steering = struct.unpack_from("<f", packet, offset + 6)[0]
        self._steering = min(
            1.0,
            max(-1.0, -raw_steering),
        )
        self._brake = _clamp(struct.unpack_from("<f", packet, offset + 10)[0])
        self._gear = struct.unpack_from("<b", packet, offset + 15)[0]
        self._engine_rpm = struct.unpack_from("<H", packet, offset + 16)[0]
        self._drs_active = packet[offset + 18] != 0
        self._rpm_warning_percent = min(100, packet[offset + 19])
        suggested_gear_offset = HEADER_SIZE + MAX_CARS * CAR_TELEMETRY_SIZE + 2
        if len(packet) > suggested_gear_offset:
            self._suggested_gear = max(
                0,
                min(8, struct.unpack_from("<b", packet, suggested_gear_offset)[0]),
            )
        # Inner/carcass temperature matches the game's tyre working-range HUD.
        game_order = struct.unpack_from("<4B", packet, offset + 34)
        self._tyre_temperatures = _player_tyre_order(game_order)
        return True

    def _parse_car_damage(self, packet: bytes, car_index: int) -> bool:
        offset = HEADER_SIZE + car_index * CAR_DAMAGE_SIZE
        if len(packet) < offset + CAR_DAMAGE_SIZE:
            return False

        game_order = struct.unpack_from("<4f", packet, offset)
        self._tyre_wear = _player_tyre_order(game_order)
        self._front_left_wing_damage = packet[offset + 28]
        self._front_right_wing_damage = packet[offset + 29]
        self._rear_wing_damage = packet[offset + 30]
        return True

    def _parse_car_status(self, packet: bytes, car_index: int) -> bool:
        player_offset = HEADER_SIZE + car_index * CAR_STATUS_SIZE
        if len(packet) < player_offset + CAR_STATUS_SIZE:
            return False

        for current_car_index in range(MAX_CARS):
            offset = HEADER_SIZE + current_car_index * CAR_STATUS_SIZE
            if len(packet) < offset + CAR_STATUS_SIZE:
                break
            visual_compound = packet[offset + 26]
            self._car_tyre_compounds[current_car_index] = (
                _tyre_compound(visual_compound)
            )

        fuel_remaining, _, fuel_remaining_laps = struct.unpack_from(
            "<fff",
            packet,
            player_offset + 5,
        )
        self._fuel_remaining = max(0.0, fuel_remaining)
        self._fuel_remaining_laps = fuel_remaining_laps
        self._drs_allowed = packet[player_offset + 22] != 0
        self._vehicle_fia_flag = struct.unpack_from(
            "<b",
            packet,
            player_offset + 28,
        )[0]
        ers_store_energy = struct.unpack_from(
            "<f",
            packet,
            player_offset + 37,
        )[0]
        ers_deploy_mode = packet[player_offset + 41]
        harvested_total = sum(
            struct.unpack_from(
                "<ff",
                packet,
                player_offset + 42,
            )
        )
        recovering = (
            ers_deploy_mode == 0
            and self._previous_ers_harvested_total is not None
            and harvested_total > self._previous_ers_harvested_total + 1.0
        )
        self._previous_ers_harvested_total = harvested_total
        self._ers_charge_percent = min(
            100.0,
            max(0.0, ers_store_energy / ERS_MAX_ENERGY_JOULES * 100.0),
        )
        self._ers_mode = (
            "RECOVERING"
            if recovering
            else {
                0: "OFF",
                1: "MEDIUM",
                2: "HOTLAP",
                3: "OVERTAKE",
            }.get(ers_deploy_mode, "OFF")
        )
        if fuel_remaining == 0.0 and fuel_remaining_laps == 0.0:
            self._zero_fuel_samples += 1
        else:
            self._zero_fuel_samples = 0
        self._fuel_data_restricted = self._zero_fuel_samples >= 3
        return True

    def _parse_lap_data(self, packet: bytes, car_index: int) -> bool:
        player_offset = HEADER_SIZE + car_index * LAP_DATA_SIZE
        if len(packet) < player_offset + LAP_DATA_SIZE:
            return False

        for current_car_index in range(MAX_CARS):
            offset = HEADER_SIZE + current_car_index * LAP_DATA_SIZE
            if len(packet) < offset + LAP_DATA_SIZE:
                break
            last_lap_ms = struct.unpack_from("<I", packet, offset)[0]
            gap_ms = struct.unpack_from("<H", packet, offset + 14)[0]
            gap_minutes = packet[offset + 16]
            position = packet[offset + 32]
            current_lap_number = packet[offset + 33]
            lap_distance = struct.unpack_from("<f", packet, offset + 20)[0]
            total_distance = struct.unpack_from("<f", packet, offset + 24)[0]
            time_penalty_seconds = packet[offset + 38]
            unserved_drive_through = packet[offset + 41]
            unserved_stop_go = packet[offset + 42]
            pit_stop_timer_ms = struct.unpack_from("<H", packet, offset + 49)[0]
            self._car_penalties[current_car_index] = (
                time_penalty_seconds,
                unserved_drive_through,
                unserved_stop_go,
            )
            if position > 0:
                self._car_positions[current_car_index] = position
                self._car_current_laps[current_car_index] = current_lap_number
                self._car_lap_distances[current_car_index] = lap_distance
                self._car_total_distances[current_car_index] = total_distance
                self._car_gaps_to_ahead[current_car_index] = (
                    gap_minutes * 60 + gap_ms / 1000.0
                )
            if last_lap_ms > 0:
                last_lap = last_lap_ms / 1000.0
                self._car_last_laps[current_car_index] = last_lap
                previous_best = self._car_best_laps.get(current_car_index, 0.0)
                if previous_best <= 0 or last_lap < previous_best:
                    self._car_best_laps[current_car_index] = last_lap
            if pit_stop_timer_ms > 0:
                previous_lap, previous_duration = self._car_last_pit_stops.get(
                    current_car_index,
                    (current_lap_number, 0.0),
                )
                pit_lap = (
                    current_lap_number
                    if previous_lap != current_lap_number
                    else previous_lap
                )
                if previous_lap != current_lap_number:
                    previous_duration = 0.0
                self._car_last_pit_stops[current_car_index] = (
                    pit_lap,
                    max(previous_duration, pit_stop_timer_ms / 1000.0),
                )

        last_lap_ms, current_lap_ms = struct.unpack_from(
            "<II",
            packet,
            player_offset,
        )
        current_lap_number = packet[player_offset + 33]
        sector = packet[player_offset + 36]
        sector_one = (
            packet[player_offset + 10] * 60
            + struct.unpack_from("<H", packet, player_offset + 8)[0] / 1000.0
        )
        sector_two = (
            packet[player_offset + 13] * 60
            + struct.unpack_from("<H", packet, player_offset + 11)[0] / 1000.0
        )
        self._current_lap_time = current_lap_ms / 1000.0

        lap_completed = (
            last_lap_ms > 0
            and (
                self._current_lap_number is None
                or current_lap_number > self._current_lap_number
            )
        )
        if lap_completed:
            last_lap_time = last_lap_ms / 1000.0
            previous_sector_one, previous_sector_two, _ = (
                self._current_sector_times
            )
            sector_three = max(
                0.0,
                last_lap_time - previous_sector_one - previous_sector_two,
            )
            self._current_sector_times = (
                previous_sector_one,
                previous_sector_two,
                sector_three,
            )
            self._completed_sectors = (True, True, sector_three > 0)
            self._previous_lap_time = last_lap_time
            self._previous_lap_delta_to_best = (
                last_lap_time - self._best_lap_time
                if self._best_lap_time > 0
                else 0.0
            )
            if self._best_lap_time <= 0 or last_lap_time < self._best_lap_time:
                self._best_lap_time = last_lap_time
        elif self._current_lap_time > SECTOR_RESULT_HOLD_SECONDS:
            self._update_live_sectors(
                sector,
                self._current_lap_time,
                sector_one,
                sector_two,
            )

        self._update_fuel_consumption(current_lap_number)
        return True

    def _update_live_sectors(
        self,
        sector: int,
        current_lap_time: float,
        sector_one: float,
        sector_two: float,
    ) -> None:
        if sector <= 0:
            self._current_sector_times = (current_lap_time, 0.0, 0.0)
            self._completed_sectors = (False, False, False)
            return

        if sector == 1:
            self._current_sector_times = (
                sector_one,
                max(0.0, current_lap_time - sector_one),
                0.0,
            )
            self._completed_sectors = (sector_one > 0, False, False)
            return

        self._current_sector_times = (
            sector_one,
            sector_two,
            max(0.0, current_lap_time - sector_one - sector_two),
        )
        self._completed_sectors = (
            sector_one > 0,
            sector_two > 0,
            False,
        )

    def _parse_session_history(self, packet: bytes, player_car_index: int) -> bool:
        metadata_offset = HEADER_SIZE
        history_offset = HEADER_SIZE + 7
        minimum_size = history_offset + 100 * LAP_HISTORY_SIZE
        if len(packet) < minimum_size:
            return False

        car_index = packet[metadata_offset]
        num_laps = packet[metadata_offset + 1]
        best_lap_number = packet[metadata_offset + 3]
        best_sector_numbers = (
            packet[metadata_offset + 4],
            packet[metadata_offset + 5],
            packet[metadata_offset + 6],
        )

        if 0 < best_lap_number <= num_laps:
            lap_offset = history_offset + (best_lap_number - 1) * LAP_HISTORY_SIZE
            best_lap_ms = struct.unpack_from("<I", packet, lap_offset)[0]
            if best_lap_ms > 0:
                best_lap_time = best_lap_ms / 1000.0
                self._car_best_laps[car_index] = best_lap_time
                if car_index == player_car_index:
                    self._best_lap_time = best_lap_time

        lap_history = self._car_lap_history.setdefault(car_index, {})
        for lap_number in range(1, min(num_laps, 100) + 1):
            lap_offset = history_offset + (lap_number - 1) * LAP_HISTORY_SIZE
            lap_time_ms = struct.unpack_from("<I", packet, lap_offset)[0]
            lap_valid_flags = packet[lap_offset + 13]
            if lap_time_ms > 0 and lap_valid_flags & 0x01:
                lap_history[lap_number] = lap_time_ms / 1000.0

        sector_times = [
            self._history_sector_time(
                packet,
                history_offset,
                lap_number,
                sector_index,
                num_laps,
            )
            for sector_index, lap_number in enumerate(best_sector_numbers)
        ]
        if all(sector_time > 0 for sector_time in sector_times):
            self._car_best_sectors[car_index] = tuple(sector_times)
            if car_index == player_car_index:
                self._ideal_lap_time = sum(sector_times)
        return True

    def _history_sector_time(
        self,
        packet: bytes,
        history_offset: int,
        lap_number: int,
        sector_index: int,
        num_laps: int,
    ) -> float:
        if lap_number <= 0 or lap_number > num_laps:
            return 0.0

        lap_offset = history_offset + (lap_number - 1) * LAP_HISTORY_SIZE
        sector_offsets = ((4, 6), (7, 9), (10, 12))
        milliseconds_offset, minutes_offset = sector_offsets[sector_index]
        milliseconds = struct.unpack_from(
            "<H",
            packet,
            lap_offset + milliseconds_offset,
        )[0]
        minutes = packet[lap_offset + minutes_offset]
        return minutes * 60.0 + milliseconds / 1000.0

    def _update_fuel_consumption(self, current_lap_number: int) -> None:
        if self._current_lap_number is None:
            self._current_lap_number = current_lap_number
            self._fuel_at_lap_start = self._fuel_remaining
            return

        if current_lap_number == self._current_lap_number:
            return

        if (
            current_lap_number > self._current_lap_number
            and self._fuel_at_lap_start is not None
        ):
            consumption = self._fuel_at_lap_start - self._fuel_remaining
            if consumption > 0:
                self._fuel_consumption.append(consumption)

        self._current_lap_number = current_lap_number
        self._fuel_at_lap_start = self._fuel_remaining


def _clamp(value: float) -> float:
    return min(1.0, max(0.0, value))


def _wrapped_track_distance(distance: float, track_length: int) -> float:
    half_track = track_length / 2.0
    return (distance + half_track) % track_length - half_track


def _player_tyre_order(values: tuple) -> tuple:
    rear_left, rear_right, front_left, front_right = values
    return front_left, front_right, rear_left, rear_right


def _f1_session_name(session_type: int) -> str:
    if session_type in (5, 6, 7, 8, 9):
        return "QUALIFY"
    if session_type in (10, 11, 12):
        return "RACE"
    if session_type in (1, 2, 3, 4, 13):
        return "PRACTICE"
    return ""


def _f1_weather_condition(value: int) -> str:
    return {
        0: "clear",
        1: "light_cloud",
        2: "overcast",
        3: "light_rain",
        4: "heavy_rain",
        5: "storm",
    }.get(value, "unknown")


def _f1_rain_intensity(value: int) -> float:
    return {
        0: 0.0,
        1: 0.0,
        2: 0.0,
        3: 35.0,
        4: 75.0,
        5: 100.0,
    }.get(value, math.nan)


F1_TRACK_NAMES = {
    0: "Melbourne",
    1: "Paul Ricard",
    2: "Shanghai",
    3: "Sakhir",
    4: "Catalunya",
    5: "Monaco",
    6: "Montreal",
    7: "Silverstone",
    8: "Hockenheim",
    9: "Hungaroring",
    10: "Spa-Francorchamps",
    11: "Monza",
    12: "Singapore",
    13: "Suzuka",
    14: "Abu Dhabi",
    15: "Texas",
    16: "Brazil",
    17: "Austria",
    18: "Sochi",
    19: "Mexico",
    20: "Baku",
    21: "Sakhir Short",
    22: "Silverstone Short",
    23: "Texas Short",
    24: "Suzuka Short",
    25: "Hanoi",
    26: "Zandvoort",
    27: "Imola",
    28: "Portimao",
    29: "Jeddah",
    30: "Miami",
    31: "Las Vegas",
    32: "Losail",
}


def _f1_track_name(track_id: int) -> str:
    return F1_TRACK_NAMES.get(track_id, f"F1 Track {track_id}")


TEAM_NAMES = {
    0: "Mercedes",
    1: "Ferrari",
    2: "Red Bull Racing",
    3: "Williams",
    4: "Aston Martin",
    5: "Alpine",
    6: "Racing Bulls",
    7: "Haas",
    8: "McLaren",
    9: "Kick Sauber",
}


def _team_name(team_id: int) -> str:
    return TEAM_NAMES.get(team_id, "Formula 1")


TYRE_COMPOUNDS = {
    7: "I",
    8: "W",
    16: "S",
    17: "M",
    18: "H",
}


def _tyre_compound(compound_id: int) -> str:
    return TYRE_COMPOUNDS.get(compound_id, "")
