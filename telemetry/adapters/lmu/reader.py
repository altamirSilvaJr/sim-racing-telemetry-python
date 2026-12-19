"""Windows reader for Le Mans Ultimate's official shared memory."""

from __future__ import annotations

from dataclasses import dataclass
import ctypes
from ctypes import wintypes
import logging
import os
import sys
import time

from telemetry.adapters.lmu.structures import (
    SharedMemoryLayout,
    SharedMemoryLockData,
)


LMU_DATA_MAPPING = "LMU_Data"
LMU_DATA_EVENT = "LMU_Data_Event"
LMU_LOCK_MAPPING = "LMU_SharedMemoryLockData"
LMU_LOCK_EVENT = "LMU_SharedMemoryLockEvent"
LOGGER = logging.getLogger(__name__)

FILE_MAP_READ = 0x0004
FILE_MAP_ALL_ACCESS = 0xF001F
SYNCHRONIZE = 0x00100000
EVENT_MODIFY_STATE = 0x0002
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 258
TYRE_TEMPERATURE_DIAGNOSTIC_ENV = "LMU_TYRE_TEMP_DIAGNOSTIC"
TYRE_TEMPERATURE_DIAGNOSTIC_INTERVAL_ENV = "LMU_TYRE_TEMP_DIAGNOSTIC_INTERVAL"
DEFAULT_TYRE_TEMPERATURE_DIAGNOSTIC_INTERVAL = 1.0


@dataclass(frozen=True, slots=True)
class LmuScoringEntrySnapshot:
    vehicle_id: int
    driver_name: str
    vehicle_name: str
    vehicle_class: str
    overall_position: int
    total_laps: int
    lap_distance: float
    time_into_lap: float
    estimated_lap_time: float
    world_x: float
    world_y: float
    best_lap_time: float
    last_lap_time: float
    time_behind_leader: float
    laps_behind_leader: int
    time_behind_next: float
    laps_behind_next: int
    pit_stops: int
    penalties: int
    tyre_compound: str
    is_player: bool


@dataclass(frozen=True, slots=True)
class LmuSharedMemorySnapshot:
    throttle: float
    brake: float
    fuel_litres: float
    fuel_capacity_litres: float
    lap_number: int
    speed_metres_per_second: float
    gear: int
    engine_rpm: float
    engine_max_rpm: float
    player_name: str
    track_name: str
    elapsed_time: float
    lap_start_time: float
    current_sector: int
    lap_invalidated: bool
    delta_to_best: float
    last_lap_time: float
    best_lap_time: float
    last_sector_one: float
    last_sector_two_cumulative: float
    current_sector_one: float
    current_sector_two_cumulative: float
    best_lap_sector_one: float
    best_lap_sector_two_cumulative: float
    personal_best_sector_one: float
    personal_best_sector_two_cumulative: float
    session_best_sector_times: tuple[float, float, float]
    player_has_vehicle: bool
    in_realtime: bool
    game_phase: int
    session_id: int
    tyre_temperatures_c: tuple[float, float, float, float]
    tyre_optimal_temperatures_c: tuple[float, float, float, float]
    tyre_wear_percent: tuple[float, float, float, float]
    tyre_flat: tuple[bool, bool, bool, bool]
    tyre_detached: tuple[bool, bool, bool, bool]
    body_damage_zones: tuple[int, int, int, int, int, int, int, int]
    vehicle_detached: bool
    scoring_entries: tuple[LmuScoringEntrySnapshot, ...]
    session_elapsed: float
    session_end: float
    session_max_laps: int
    track_length: float = 0.0
    raining: float = 0.0
    ambient_temp_c: float = 0.0
    track_temp_c: float = 0.0
    wind_x: float = 0.0
    wind_y: float = 0.0
    wind_z: float = 0.0
    min_path_wetness: float = 0.0
    max_path_wetness: float = 0.0
    avg_path_wetness: float = 0.0
    cloud_coverage: int = 0
    track_grip_level: int = 0
    session_time_remaining: float = 0.0
    strategy_fuel_per_lap_litres: float | None = None
    history_personal_best_sectors: tuple[float, float, float] | None = None
    history_session_best_sectors: tuple[float, float, float] | None = None
    history_lap_times: dict[str, tuple[tuple[int, float], ...]] | None = None
    steering: float = 0.0
    steering_angle_degrees: float = 0.0


class LmuSharedMemoryUnavailable(RuntimeError):
    """Raised when LMU shared-memory objects are not available."""


class LmuSharedMemoryReader:
    """Wait for LMU updates and copy the player fields under the official lock."""

    def __init__(self) -> None:
        if sys.platform != "win32":
            raise LmuSharedMemoryUnavailable(
                "Le Mans Ultimate shared memory is only available on Windows."
            )

        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._configure_win32_api()
        self._mapping_handle = None
        self._data_event_handle = None
        self._lock_mapping_handle = None
        self._lock_event_handle = None
        self._mapping_address = None
        self._lock_address = None
        self._last_tyre_temperature_diagnostic_at = 0.0

    def open(self) -> None:
        if self.is_open:
            return
        try:
            self._mapping_handle = self._open_mapping(
                FILE_MAP_READ,
                LMU_DATA_MAPPING,
            )
            self._data_event_handle = self._open_event(
                SYNCHRONIZE,
                LMU_DATA_EVENT,
            )
            self._lock_mapping_handle = self._open_mapping(
                FILE_MAP_ALL_ACCESS,
                LMU_LOCK_MAPPING,
            )
            self._lock_event_handle = self._open_event(
                SYNCHRONIZE | EVENT_MODIFY_STATE,
                LMU_LOCK_EVENT,
            )
            self._mapping_address = self._map_view(
                self._mapping_handle,
                FILE_MAP_READ,
            )
            self._lock_address = self._map_view(
                self._lock_mapping_handle,
                FILE_MAP_ALL_ACCESS,
            )
        except Exception:
            self.close()
            raise

    @property
    def is_open(self) -> bool:
        return bool(self._mapping_address and self._lock_address)

    def wait_for_snapshot(
        self,
        timeout_ms: int = 250,
    ) -> LmuSharedMemorySnapshot | None:
        if not self.is_open:
            raise LmuSharedMemoryUnavailable("LMU shared memory is not open.")

        result = self._kernel32.WaitForSingleObject(
            self._data_event_handle,
            timeout_ms,
        )
        if result == WAIT_TIMEOUT:
            return None
        if result != WAIT_OBJECT_0:
            self._raise_last_error("Unable to wait for LMU telemetry")

        return self.read_snapshot(timeout_ms)

    def read_snapshot(
        self,
        timeout_ms: int = 250,
    ) -> LmuSharedMemorySnapshot | None:
        """Copy the current state without waiting for the next data event."""
        if not self.is_open:
            raise LmuSharedMemoryUnavailable("LMU shared memory is not open.")
        if not self._acquire_lock(timeout_ms):
            return None
        try:
            layout = SharedMemoryLayout.from_address(self._mapping_address)
            scoring = layout.data.scoring.scoringInfo
            telemetry = layout.data.telemetry
            player_index = int(telemetry.playerVehicleIdx)
            if (
                not telemetry.playerHasVehicle
                or player_index >= int(telemetry.activeVehicles)
            ):
                throttle = 0.0
                brake = 0.0
                steering = 0.0
                steering_angle_degrees = 0.0
                fuel_litres = 0.0
                fuel_capacity_litres = 0.0
                lap_number = 0
                speed_metres_per_second = 0.0
                gear = 0
                engine_rpm = 0.0
                engine_max_rpm = 0.0
                elapsed_time = 0.0
                lap_start_time = 0.0
                current_sector = 0
                lap_invalidated = False
                delta_to_best = 0.0
                tyre_temperatures_c = (0.0, 0.0, 0.0, 0.0)
                tyre_optimal_temperatures_c = (0.0, 0.0, 0.0, 0.0)
                tyre_wear_percent = (0.0, 0.0, 0.0, 0.0)
                tyre_flat = (False, False, False, False)
                tyre_detached = (False, False, False, False)
                body_damage_zones = (0, 0, 0, 0, 0, 0, 0, 0)
                vehicle_detached = False
            else:
                player = telemetry.telemInfo[player_index]
                throttle = float(player.mUnfilteredThrottle)
                brake = float(player.mUnfilteredBrake)
                steering = float(player.mUnfilteredSteering)
                steering_range = float(player.mPhysicalSteeringWheelRange)
                steering_angle_degrees = steering * (
                    steering_range / 2.0 if steering_range > 0 else 180.0
                )
                fuel_litres = float(player.mFuel)
                fuel_capacity_litres = float(player.mFuelCapacity)
                lap_number = int(player.mLapNumber)
                velocity = player.mLocalVel
                speed_metres_per_second = (
                    velocity.x**2 + velocity.y**2 + velocity.z**2
                ) ** 0.5
                gear = int(player.mGear)
                engine_rpm = float(player.mEngineRPM)
                engine_max_rpm = float(player.mEngineMaxRPM)
                elapsed_time = float(player.mElapsedTime)
                lap_start_time = float(player.mLapStartET)
                current_sector = int(player.mCurrentSector & 0x7FFFFFFF)
                lap_invalidated = bool(player.mLapInvalidated)
                delta_to_best = float(player.mDeltaBest)
                wheels = tuple(player.mWheel)
                self._log_tyre_temperature_channels(wheels)
                tyre_temperatures_c = tuple(
                    self._wheel_temperature_c(wheel)
                    for wheel in wheels
                )
                tyre_optimal_temperatures_c = tuple(
                    self._wheel_optimal_temperature_c(wheel)
                    for wheel in wheels
                )
                tyre_wear_percent = tuple(
                    self._wheel_wear_percent(wheel)
                    for wheel in wheels
                )
                tyre_flat = tuple(bool(wheel.mFlat) for wheel in wheels)
                tyre_detached = tuple(
                    bool(wheel.mDetached) for wheel in wheels
                )
                body_damage_zones = tuple(
                    int(value) for value in player.mDentSeverity
                )
                vehicle_detached = bool(player.mDetached)

            player_scoring = self._player_scoring(layout, player_index)
            if player_scoring is None:
                last_lap_time = 0.0
                best_lap_time = 0.0
                last_sector_one = 0.0
                last_sector_two_cumulative = 0.0
                current_sector_one = 0.0
                current_sector_two_cumulative = 0.0
                best_lap_sector_one = 0.0
                best_lap_sector_two_cumulative = 0.0
                personal_best_sector_one = 0.0
                personal_best_sector_two_cumulative = 0.0
            else:
                last_lap_time = self._valid_time(player_scoring.mLastLapTime)
                best_lap_time = self._valid_time(player_scoring.mBestLapTime)
                last_sector_one = self._valid_time(player_scoring.mLastSector1)
                last_sector_two_cumulative = self._valid_time(
                    player_scoring.mLastSector2
                )
                current_sector_one = self._valid_time(player_scoring.mCurSector1)
                current_sector_two_cumulative = self._valid_time(
                    player_scoring.mCurSector2
                )
                best_lap_sector_one = self._valid_time(
                    player_scoring.mBestLapSector1
                )
                best_lap_sector_two_cumulative = self._valid_time(
                    player_scoring.mBestLapSector2
                )
                personal_best_sector_one = self._valid_time(
                    player_scoring.mBestSector1
                )
                personal_best_sector_two_cumulative = self._valid_time(
                    player_scoring.mBestSector2
                )

            return LmuSharedMemorySnapshot(
                throttle=throttle,
                brake=brake,
                steering=steering,
                steering_angle_degrees=steering_angle_degrees,
                fuel_litres=fuel_litres,
                fuel_capacity_litres=fuel_capacity_litres,
                lap_number=lap_number,
                speed_metres_per_second=speed_metres_per_second,
                gear=gear,
                engine_rpm=engine_rpm,
                engine_max_rpm=engine_max_rpm,
                player_name=self._decode(scoring.mPlayerName),
                track_name=self._decode(scoring.mTrackName),
                elapsed_time=elapsed_time,
                lap_start_time=lap_start_time,
                current_sector=current_sector,
                lap_invalidated=lap_invalidated,
                delta_to_best=delta_to_best,
                last_lap_time=last_lap_time,
                best_lap_time=best_lap_time,
                last_sector_one=last_sector_one,
                last_sector_two_cumulative=last_sector_two_cumulative,
                current_sector_one=current_sector_one,
                current_sector_two_cumulative=current_sector_two_cumulative,
                best_lap_sector_one=best_lap_sector_one,
                best_lap_sector_two_cumulative=best_lap_sector_two_cumulative,
                personal_best_sector_one=personal_best_sector_one,
                personal_best_sector_two_cumulative=(
                    personal_best_sector_two_cumulative
                ),
                session_best_sector_times=self._session_best_sectors(layout),
                player_has_vehicle=bool(telemetry.playerHasVehicle),
                in_realtime=bool(scoring.mInRealtime),
                game_phase=int(scoring.mGamePhase),
                session_id=int(scoring.mSession),
                tyre_temperatures_c=tyre_temperatures_c,
                tyre_optimal_temperatures_c=tyre_optimal_temperatures_c,
                tyre_wear_percent=tyre_wear_percent,
                tyre_flat=tyre_flat,
                tyre_detached=tyre_detached,
                body_damage_zones=body_damage_zones,
                vehicle_detached=vehicle_detached,
                scoring_entries=self._scoring_entries(layout),
                session_elapsed=float(scoring.mCurrentET),
                session_end=float(scoring.mEndET),
                session_max_laps=int(scoring.mMaxLaps),
                track_length=float(scoring.mLapDist),
                raining=float(scoring.mRaining),
                ambient_temp_c=float(scoring.mAmbientTemp),
                track_temp_c=float(scoring.mTrackTemp),
                wind_x=float(scoring.mWind.x),
                wind_y=float(scoring.mWind.y),
                wind_z=float(scoring.mWind.z),
                min_path_wetness=float(scoring.mMinPathWetness),
                max_path_wetness=float(scoring.mMaxPathWetness),
                avg_path_wetness=float(scoring.mAvgPathWetness),
                cloud_coverage=int(scoring.mCloudCoverage),
                track_grip_level=int(scoring.mTrackGripLevel),
                session_time_remaining=float(scoring.mSessionTimeRemaining),
            )
        finally:
            self._release_lock()

    @staticmethod
    def _decode(value: bytes) -> str:
        return value.split(b"\0", 1)[0].decode("utf-8", errors="replace").strip()

    @staticmethod
    def _valid_time(value: float) -> float:
        return float(value) if value > 0 else 0.0

    @staticmethod
    def _kelvin_to_celsius(value: float) -> float:
        return max(0.0, value - 273.15) if value > 0 else 0.0

    @classmethod
    def _wheel_temperature_c(cls, wheel) -> float:
        samples = [
            cls._kelvin_to_celsius(float(value))
            for value in wheel.mTireInnerLayerTemperature
            if float(value) > 0
        ]
        if samples:
            return sum(samples) / len(samples)

        surface_samples = [
            cls._kelvin_to_celsius(float(value))
            for value in wheel.mTemperature
            if float(value) > 0
        ]
        if surface_samples:
            return sum(surface_samples) / len(surface_samples)

        return cls._kelvin_to_celsius(float(wheel.mTireCarcassTemperature))

    def _log_tyre_temperature_channels(self, wheels) -> None:
        if os.environ.get(TYRE_TEMPERATURE_DIAGNOSTIC_ENV) != "1":
            return

        interval = self._tyre_temperature_diagnostic_interval()
        now = time.monotonic()
        if now - self._last_tyre_temperature_diagnostic_at < interval:
            return
        self._last_tyre_temperature_diagnostic_at = now

        if not wheels:
            return
        LOGGER.info(
            "LMU tyre temperature diagnostic:\n%s",
            "\n\n".join(
                self._format_wheel_temperature_channels(index, wheel)
                for index, wheel in enumerate(wheels)
            ),
        )

    @staticmethod
    def _tyre_temperature_diagnostic_interval() -> float:
        raw_value = os.environ.get(TYRE_TEMPERATURE_DIAGNOSTIC_INTERVAL_ENV)
        if raw_value is None:
            return DEFAULT_TYRE_TEMPERATURE_DIAGNOSTIC_INTERVAL
        try:
            return max(0.1, float(raw_value))
        except ValueError:
            return DEFAULT_TYRE_TEMPERATURE_DIAGNOSTIC_INTERVAL

    @classmethod
    def _format_wheel_temperature_channels(cls, index: int, wheel) -> str:
        surface_raw = cls._raw_temperature_values(wheel.mTemperature)
        surface_values = cls._temperature_values_c(wheel.mTemperature)
        inner_raw = cls._raw_temperature_values(wheel.mTireInnerLayerTemperature)
        inner_values = cls._temperature_values_c(wheel.mTireInnerLayerTemperature)
        surface_average = cls._average_positive(surface_values)
        inner_average = cls._average_positive(inner_values)
        total_average = cls._average_temperature(
            (surface_average, inner_average)
        )
        carcass_raw = float(wheel.mTireCarcassTemperature)
        carcass = cls._kelvin_to_celsius(float(wheel.mTireCarcassTemperature))
        brake_raw = float(wheel.mBrakeTemp)
        brake = cls._kelvin_to_celsius(float(wheel.mBrakeTemp))
        selected = cls._wheel_temperature_c(wheel)
        return (
            f"wheel[{index}]\n"
            f"mWheelYLocation={float(wheel.mWheelYLocation):.3f}\n"
            f"selected={selected:.1f}C\n"
            f"mTemperatureRaw=[{cls._format_raw_values(surface_raw)}]\n"
            f"mTemperature=[{cls._format_temperature_values(surface_values)}]\n"
            f"mTemperatureCenter={cls._center_temperature(surface_values):.1f}C\n"
            f"mTemperatureMax={cls._max_temperature(surface_values):.1f}C\n"
            f"mTemperatureMedium={surface_average:.1f}C\n"
            f"mTireCarcassTemperatureRaw={carcass_raw:.3f}\n"
            f"mTireCarcassTemperature={carcass:.1f}C\n"
            f"mTireInnerLayerTemperatureRaw=[{cls._format_raw_values(inner_raw)}]\n"
            "mTireInnerLayerTemperature="
            f"[{cls._format_temperature_values(inner_values)}]\n"
            "mTireInnerLayerTemperatureCenter="
            f"{cls._center_temperature(inner_values):.1f}C\n"
            "mTireInnerLayerTemperatureMax="
            f"{cls._max_temperature(inner_values):.1f}C\n"
            f"mTireInnerLayerTemperatureMedium={inner_average:.1f}C\n"
            f"TotalMedium={total_average:.1f}C\n"
            f"mBrakeTempRaw={brake_raw:.3f}\n"
            f"mBrakeTemp={brake:.1f}C"
        )

    @staticmethod
    def _raw_temperature_values(values) -> tuple[float, ...]:
        return tuple(float(value) for value in values)

    @classmethod
    def _temperature_values_c(cls, values) -> tuple[float, ...]:
        return tuple(cls._kelvin_to_celsius(float(value)) for value in values)

    @staticmethod
    def _format_raw_values(values: tuple[float, ...]) -> str:
        return ", ".join(f"{value:.3f}" for value in values)

    @staticmethod
    def _format_temperature_values(values: tuple[float, ...]) -> str:
        return ", ".join(f"{value:.1f}C" for value in values)

    @staticmethod
    def _average_temperature(values: tuple[float, ...]) -> float:
        samples = tuple(value for value in values if value > 0)
        if not samples:
            return 0.0
        return sum(samples) / len(samples)

    @staticmethod
    def _average_positive(values: tuple[float, ...]) -> float:
        samples = tuple(value for value in values if value > 0)
        if not samples:
            return 0.0
        return sum(samples) / len(samples)

    @staticmethod
    def _center_temperature(values: tuple[float, ...]) -> float:
        if len(values) < 2:
            return 0.0
        return values[1]

    @staticmethod
    def _max_temperature(values: tuple[float, ...]) -> float:
        samples = tuple(value for value in values if value > 0)
        if not samples:
            return 0.0
        return max(samples)

    @classmethod
    def _wheel_optimal_temperature_c(cls, wheel) -> float:
        value = float(wheel.mOptimalTemp)
        if value <= 0:
            return 0.0
        return cls._kelvin_to_celsius(value) if value > 200 else value

    @staticmethod
    def _wheel_wear_percent(wheel) -> float:
        # LMU's HUD exposes this channel as remaining tyre condition, despite
        # the shared-memory field name/comment using "wear".
        return min(1.0, max(0.0, float(wheel.mWear))) * 100.0

    @staticmethod
    def _player_scoring(layout: SharedMemoryLayout, player_index: int):
        telemetry = layout.data.telemetry
        if player_index >= int(telemetry.activeVehicles):
            return None
        player_id = telemetry.telemInfo[player_index].mID
        scoring = layout.data.scoring
        vehicle_count = min(104, max(0, int(scoring.scoringInfo.mNumVehicles)))
        for vehicle in scoring.vehScoringInfo[:vehicle_count]:
            if vehicle.mIsPlayer or vehicle.mID == player_id:
                return vehicle
        return None

    def _scoring_entries(
        self,
        layout: SharedMemoryLayout,
    ) -> tuple[LmuScoringEntrySnapshot, ...]:
        scoring = layout.data.scoring
        vehicle_count = min(104, max(0, int(scoring.scoringInfo.mNumVehicles)))
        telemetry_by_id = self._telemetry_by_vehicle_id(layout)
        entries: list[LmuScoringEntrySnapshot] = []
        for vehicle in scoring.vehScoringInfo[:vehicle_count]:
            driver_name = self._decode(vehicle.mDriverName)
            is_player = bool(vehicle.mIsPlayer)
            if not driver_name:
                continue
            if int(vehicle.mPlace) <= 0 and not is_player:
                continue
            vehicle_id = int(vehicle.mID)
            telemetry = telemetry_by_id.get(vehicle_id)
            entries.append(
                LmuScoringEntrySnapshot(
                    vehicle_id=vehicle_id,
                    driver_name=driver_name,
                    vehicle_name=self._decode(vehicle.mVehicleName),
                    vehicle_class=self._decode(vehicle.mVehicleClass),
                    overall_position=int(vehicle.mPlace),
                    total_laps=int(vehicle.mTotalLaps),
                    lap_distance=float(vehicle.mLapDist),
                    time_into_lap=self._valid_time(vehicle.mTimeIntoLap),
                    estimated_lap_time=self._valid_time(
                        vehicle.mEstimatedLapTime
                    ),
                    world_x=float(vehicle.mPos.x),
                    world_y=float(vehicle.mPos.z),
                    best_lap_time=self._valid_time(vehicle.mBestLapTime),
                    last_lap_time=self._valid_time(vehicle.mLastLapTime),
                    time_behind_leader=self._valid_time(
                        vehicle.mTimeBehindLeader
                    ),
                    laps_behind_leader=max(
                        0,
                        int(vehicle.mLapsBehindLeader),
                    ),
                    time_behind_next=self._valid_time(
                        vehicle.mTimeBehindNext
                    ),
                    laps_behind_next=max(0, int(vehicle.mLapsBehindNext)),
                    pit_stops=max(0, int(vehicle.mNumPitstops)),
                    penalties=max(0, int(vehicle.mNumPenalties)),
                    tyre_compound=(
                        self._tyre_compound(telemetry)
                        if telemetry is not None
                        else ""
                    ),
                    is_player=is_player,
                )
            )
        return tuple(entries)

    def _telemetry_by_vehicle_id(
        self,
        layout: SharedMemoryLayout,
    ) -> dict[int, object]:
        telemetry = layout.data.telemetry
        vehicle_count = min(104, max(0, int(telemetry.activeVehicles)))
        return {
            int(vehicle.mID): vehicle
            for vehicle in telemetry.telemInfo[:vehicle_count]
        }

    @classmethod
    def _tyre_compound(cls, telemetry) -> str:
        front_name = cls._decode(telemetry.mFrontTireCompoundName)
        rear_name = cls._decode(telemetry.mRearTireCompoundName)
        if front_name:
            return cls._normalize_tyre_compound(front_name)
        if rear_name:
            return cls._normalize_tyre_compound(rear_name)
        wheels = tuple(telemetry.mWheel)
        if wheels:
            return cls._tyre_compound_from_type(int(wheels[0].mCompoundType))
        return ""

    @staticmethod
    def _normalize_tyre_compound(name: str) -> str:
        value = name.strip().casefold()
        if not value:
            return ""
        if "inter" in value:
            return "I"
        if "wet" in value or "rain" in value:
            return "W"
        if "hard" in value:
            return "H"
        if "medium" in value or value in {"med", "m"}:
            return "M"
        if "soft" in value:
            return "S"
        first = value[0].upper()
        return first if first in {"H", "M", "S", "I", "W"} else ""

    @staticmethod
    def _tyre_compound_from_type(compound_type: int) -> str:
        return {
            0: "",
            1: "H",
            2: "M",
            3: "S",
            4: "I",
            5: "W",
        }.get(compound_type, "")

    def _session_best_sectors(
        self,
        layout: SharedMemoryLayout,
    ) -> tuple[float, float, float]:
        scoring = layout.data.scoring
        vehicle_count = min(104, max(0, int(scoring.scoringInfo.mNumVehicles)))
        sectors: list[tuple[float, float, float]] = []
        for vehicle in scoring.vehScoringInfo[:vehicle_count]:
            sector_one = self._valid_time(vehicle.mBestSector1)
            sector_two_cumulative = self._valid_time(vehicle.mBestSector2)
            lap_time = self._valid_time(vehicle.mBestLapTime)
            sector_two = max(0.0, sector_two_cumulative - sector_one)
            best_lap_sector_two = self._valid_time(vehicle.mBestLapSector2)
            sector_three = max(0.0, lap_time - best_lap_sector_two)
            if sector_one > 0 and sector_two > 0 and sector_three > 0:
                sectors.append((sector_one, sector_two, sector_three))
        if not sectors:
            return (0.0, 0.0, 0.0)
        return tuple(min(values[index] for values in sectors) for index in range(3))

    def close(self) -> None:
        for address_name in ("_mapping_address", "_lock_address"):
            address = getattr(self, address_name)
            if address:
                self._kernel32.UnmapViewOfFile(address)
                setattr(self, address_name, None)

        for handle_name in (
            "_mapping_handle",
            "_data_event_handle",
            "_lock_mapping_handle",
            "_lock_event_handle",
        ):
            handle = getattr(self, handle_name)
            if handle:
                self._kernel32.CloseHandle(handle)
                setattr(self, handle_name, None)

    def _acquire_lock(self, timeout_ms: int) -> bool:
        lock_data = SharedMemoryLockData.from_address(self._lock_address)
        for _ in range(4000):
            if lock_data.busy == 0:
                lock_data.busy = 1
                if lock_data.busy == 1:
                    return True

        lock_data.waiters += 1
        try:
            while True:
                if lock_data.busy == 0:
                    lock_data.busy = 1
                    if lock_data.busy == 1:
                        return True
                result = self._kernel32.WaitForSingleObject(
                    self._lock_event_handle,
                    timeout_ms,
                )
                if result != WAIT_OBJECT_0:
                    return False
        finally:
            lock_data.waiters = max(0, lock_data.waiters - 1)

    def _release_lock(self) -> None:
        lock_data = SharedMemoryLockData.from_address(self._lock_address)
        lock_data.busy = 0
        if lock_data.waiters > 0:
            self._kernel32.SetEvent(self._lock_event_handle)

    def _open_mapping(self, access: int, name: str):
        handle = self._kernel32.OpenFileMappingW(access, False, name)
        if not handle:
            self._raise_last_error(f"Unable to open {name}")
        return handle

    def _open_event(self, access: int, name: str):
        handle = self._kernel32.OpenEventW(access, False, name)
        if not handle:
            self._raise_last_error(f"Unable to open {name}")
        return handle

    def _map_view(self, handle, access: int) -> int:
        address = self._kernel32.MapViewOfFile(handle, access, 0, 0, 0)
        if not address:
            self._raise_last_error("Unable to map LMU shared memory")
        return int(address)

    def _raise_last_error(self, message: str) -> None:
        error = ctypes.get_last_error()
        raise LmuSharedMemoryUnavailable(f"{message} (Windows error {error}).")

    def _configure_win32_api(self) -> None:
        api = self._kernel32
        api.OpenFileMappingW.argtypes = [
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.LPCWSTR,
        ]
        api.OpenFileMappingW.restype = wintypes.HANDLE
        api.OpenEventW.argtypes = [
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.LPCWSTR,
        ]
        api.OpenEventW.restype = wintypes.HANDLE
        api.MapViewOfFile.argtypes = [
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.c_size_t,
        ]
        api.MapViewOfFile.restype = ctypes.c_void_p
        api.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
        api.UnmapViewOfFile.restype = wintypes.BOOL
        api.CloseHandle.argtypes = [wintypes.HANDLE]
        api.CloseHandle.restype = wintypes.BOOL
        api.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        api.WaitForSingleObject.restype = wintypes.DWORD
        api.SetEvent.argtypes = [wintypes.HANDLE]
        api.SetEvent.restype = wintypes.BOOL
