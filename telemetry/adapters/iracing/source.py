"""Background telemetry source backed by pyirsdk."""

from __future__ import annotations

from collections.abc import Callable
import logging
import math
import threading

import irsdk

from telemetry.adapters.iracing.adapter import (
    IRacingSnapshot,
    IRacingStandingDriverSnapshot,
    IRacingTelemetryAdapter,
)
from telemetry.models import TelemetryData


LOGGER = logging.getLogger(__name__)
TelemetryCallback = Callable[[TelemetryData], object]


class IRacingTelemetrySource:
    """Poll iRacing shared memory without blocking the Qt event loop."""

    def __init__(
        self,
        callback: TelemetryCallback,
        *,
        sdk_factory=irsdk.IRSDK,
        adapter: IRacingTelemetryAdapter | None = None,
        poll_interval: float = 1 / 60,
        reconnect_interval: float = 1.0,
    ) -> None:
        self.callback = callback
        self._sdk_factory = sdk_factory
        self._adapter = adapter or IRacingTelemetryAdapter()
        self._poll_interval = poll_interval
        self._reconnect_interval = reconnect_interval
        self._sdk = None
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self.last_error: Exception | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if self.is_running:
            return
        self.last_error = None
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._read_loop,
            name="iracing-shared-memory",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        thread = self._thread
        self._thread = None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)
        self._shutdown_sdk()

    def _read_loop(self) -> None:
        try:
            while not self._stop_event.is_set():
                try:
                    if not self._ensure_connected():
                        self._stop_event.wait(self._reconnect_interval)
                        continue

                    snapshot = self._read_snapshot()
                    if snapshot is not None:
                        self.callback(self._adapter.convert(snapshot))
                        self.last_error = None
                    self._stop_event.wait(self._poll_interval)
                except Exception as error:
                    if self._stop_event.is_set():
                        break
                    self.last_error = error
                    LOGGER.warning(
                        "Transient iRacing telemetry read failed; reconnecting: %s",
                        error,
                    )
                    self._shutdown_sdk()
                    self._stop_event.wait(self._reconnect_interval)
        finally:
            self._shutdown_sdk()
            LOGGER.info("iRacing shared-memory telemetry source stopped")

    def _ensure_connected(self) -> bool:
        if self._sdk is None:
            self._sdk = self._sdk_factory()
        if not self._sdk.is_initialized and not self._sdk.startup():
            return False
        if not self._sdk.is_connected:
            self._shutdown_sdk()
            return False
        return True

    def _read_snapshot(self) -> IRacingSnapshot | None:
        sdk = self._sdk
        if sdk is None or not sdk.is_connected:
            return None
        sdk.freeze_var_buffer_latest()
        try:
            standings = self._standings_values(sdk)
            return IRacingSnapshot(
                throttle=self._number(sdk, "Throttle"),
                brake=self._number(sdk, "Brake"),
                session_active=bool(
                    self._value(sdk, "IsOnTrack", False)
                ),
                **standings,
            )
        finally:
            sdk.unfreeze_var_buffer_latest()

    def _standings_values(self, sdk) -> dict:
        driver_info = self._mapping(self._value(sdk, "DriverInfo", {}))
        weekend_info = self._mapping(self._value(sdk, "WeekendInfo", {}))
        session_info = self._mapping(self._value(sdk, "SessionInfo", {}))
        split_time_info = self._mapping(
            self._value(sdk, "SplitTimeInfo", {})
        )
        session_num = self._integer(sdk, "SessionNum")
        session = next(
            (
                item
                for item in self._sequence(session_info.get("Sessions"))
                if self._as_int(self._mapping(item).get("SessionNum"), -1)
                == session_num
            ),
            {},
        )
        session = self._mapping(session)
        results = {
            self._as_int(self._mapping(item).get("CarIdx"), -1): self._mapping(item)
            for item in self._sequence(session.get("ResultsPositions"))
        }
        player_idx = self._integer(
            sdk,
            "PlayerCarIdx",
            self._as_int(driver_info.get("DriverCarIdx"), -1),
        )
        raw_drivers = tuple(
            self._mapping(item)
            for item in self._sequence(driver_info.get("Drivers"))
        )
        player_info = next(
            (
                driver
                for driver in raw_drivers
                if self._as_int(driver.get("CarIdx"), -1) == player_idx
            ),
            {},
        )
        player_class = self._as_int(player_info.get("CarClassID"), -1)
        category = str(
            player_info.get("CarClassShortName")
            or player_info.get("CarScreenNameShort")
            or "iRacing"
        )
        drivers: list[IRacingStandingDriverSnapshot] = []
        relative_drivers: list[IRacingStandingDriverSnapshot] = []
        for driver in raw_drivers:
            car_idx = self._as_int(driver.get("CarIdx"), -1)
            car_class = self._as_int(driver.get("CarClassID"), -1)
            if car_idx < 0 or bool(driver.get("CarIsPaceCar", False)):
                continue
            result = results.get(car_idx, {})
            class_position = self._array_int(
                sdk,
                "CarIdxClassPosition",
                car_idx,
                0,
            )
            if class_position <= 0:
                result_position = self._as_int(
                    result.get("ClassPosition"),
                    -1,
                )
                class_position = result_position + 1 if result_position >= 0 else 0
            position = self._array_int(sdk, "CarIdxPosition", car_idx, 0)
            if position <= 0:
                result_position = self._as_int(result.get("Position"), -1)
                position = result_position + 1 if result_position >= 0 else 0
            snapshot = IRacingStandingDriverSnapshot(
                car_idx=car_idx,
                driver_name=str(
                    driver.get("UserName")
                    or driver.get("AbbrevName")
                    or f"Car {car_idx}"
                ),
                team_name=str(
                    driver.get("TeamName")
                    or driver.get("CarScreenNameShort")
                    or driver.get("CarScreenName")
                    or "iRacing"
                ),
                car_class_id=car_class,
                category=str(driver.get("CarClassShortName") or category),
                position=position,
                class_position=class_position,
                current_lap=self._array_int(
                    sdk,
                    "CarIdxLap",
                    car_idx,
                    self._as_int(result.get("Lap"), 0),
                ),
                completed_laps=self._array_int(
                    sdk,
                    "CarIdxLapCompleted",
                    car_idx,
                    self._as_int(result.get("LapsComplete"), 0),
                ),
                gap_to_leader=self._array_float(
                    sdk,
                    "CarIdxF2Time",
                    car_idx,
                    self._as_float(result.get("Time"), -1.0),
                ),
                best_lap_time=self._array_float(
                    sdk,
                    "CarIdxBestLapTime",
                    car_idx,
                    self._as_float(result.get("FastestTime"), 0.0),
                ),
                last_lap_time=self._array_float(
                    sdk,
                    "CarIdxLastLapTime",
                    car_idx,
                    self._as_float(result.get("LastTime"), 0.0),
                ),
                is_player=car_idx == player_idx,
                lap_distance_percent=self._array_float(
                    sdk,
                    "CarIdxLapDistPct",
                    car_idx,
                    0.0,
                ),
                estimated_lap_time=self._array_float(
                    sdk,
                    "CarIdxEstTime",
                    car_idx,
                    -1.0,
                ),
            )
            relative_drivers.append(snapshot)
            if player_class < 0 or car_class == player_class:
                drivers.append(snapshot)
        total_laps = self._integer(
            sdk,
            "SessionLapsTotal",
            self._as_int(session.get("SessionLaps"), 0),
        )
        total_seconds = self._number(
            sdk,
            "SessionTimeTotal",
            self._as_float(session.get("SessionTime"), 0.0),
        )
        timed_race = total_laps <= 0 or total_laps >= 32767
        session_name = self._session_name(str(session.get("SessionType", "")))
        current_lap = self._integer(
            sdk,
            "Lap",
            self._array_int(sdk, "CarIdxLap", player_idx, 0),
        )
        fuel_litres = self._number(sdk, "FuelLevel")
        return {
            "session_identity": (
                self._as_int(weekend_info.get("SubSessionID"), 0),
                session_num,
            ),
            "session_name": session_name,
            "category": category,
            "current_lap": current_lap,
            "total_laps": total_laps,
            "elapsed_seconds": self._number(sdk, "SessionTime"),
            "total_seconds": total_seconds if timed_race else 0.0,
            "remaining_seconds": self._number(sdk, "SessionTimeRemain"),
            "timed_race": timed_race,
            "drivers": tuple(drivers),
            "relative_drivers": tuple(relative_drivers),
            "current_lap_time": self._number(sdk, "LapCurrentLapTime"),
            "best_lap_time": self._number(sdk, "LapBestLapTime"),
            "last_lap_time": self._number(sdk, "LapLastLapTime"),
            "live_delta_to_session_best": self._number(
                sdk,
                "LapDeltaToSessionBestLap",
                float("nan"),
            ),
            "lap_distance_percent": self._number(sdk, "LapDistPct"),
            "sector_boundaries": self._sector_boundaries(split_time_info),
            "gear": self._integer(sdk, "Gear"),
            "steering": self._normalized_steering(sdk),
            "steering_angle_degrees": math.degrees(
                self._number(sdk, "SteeringWheelAngle")
            ),
            "speed_kph": self._number(sdk, "Speed") * 3.6,
            "fuel_litres": fuel_litres,
            "fuel_capacity_litres": self._fuel_capacity_litres(
                fuel_litres,
                self._number(sdk, "FuelLevelPct"),
            ),
        }

    @classmethod
    def _normalized_steering(cls, sdk) -> float:
        angle = cls._number(sdk, "SteeringWheelAngle")
        maximum = abs(cls._number(sdk, "SteeringWheelAngleMax"))
        if maximum <= 0:
            return 0.0
        return min(1.0, max(-1.0, angle / maximum))

    @staticmethod
    def _fuel_capacity_litres(fuel_litres: float, fuel_percent: float) -> float:
        if fuel_litres <= 0:
            return 0.0
        percent = fuel_percent / 100.0 if fuel_percent > 1.0 else fuel_percent
        if percent > 0:
            return fuel_litres / percent
        return fuel_litres

    @classmethod
    def _sector_boundaries(cls, split_time_info: dict) -> tuple[float, float]:
        starts: list[float] = []
        for item in cls._sequence(split_time_info.get("Sectors")):
            value = cls._as_float(cls._mapping(item).get("SectorStartPct"), -1.0)
            if value > 1.0:
                value /= 100.0
            if 0.0 < value < 1.0:
                starts.append(value)
        starts = sorted(set(starts))
        if len(starts) < 2:
            return (1 / 3, 2 / 3)
        first = min(starts, key=lambda value: abs(value - 1 / 3))
        later = [value for value in starts if value > first]
        if not later:
            return (1 / 3, 2 / 3)
        second = min(later, key=lambda value: abs(value - 2 / 3))
        return first, second

    @staticmethod
    def _session_name(value: str) -> str:
        normalized = value.upper()
        if "QUAL" in normalized:
            return "QUALIFY"
        if "RACE" in normalized:
            return "RACE"
        return "PRACTICE"

    @staticmethod
    def _mapping(value) -> dict:
        return value if isinstance(value, dict) else {}

    @staticmethod
    def _sequence(value) -> tuple | list:
        return value if isinstance(value, (tuple, list)) else ()

    @staticmethod
    def _as_int(value, default: int = 0) -> int:
        try:
            return int(value)
        except (TypeError, ValueError, OverflowError):
            return default

    @staticmethod
    def _as_float(value, default: float = 0.0) -> float:
        try:
            number = float(value)
            return number if number == number and abs(number) != float("inf") else default
        except (TypeError, ValueError, OverflowError):
            return default

    @classmethod
    def _array_value(cls, sdk, key: str, index: int, default):
        values = cls._value(sdk, key, ())
        if index < 0:
            return default
        try:
            value = values[index]
        except (IndexError, KeyError, TypeError):
            return default
        return default if value is None else value

    @classmethod
    def _array_int(cls, sdk, key: str, index: int, default: int = 0) -> int:
        return cls._as_int(cls._array_value(sdk, key, index, default), default)

    @classmethod
    def _array_float(
        cls,
        sdk,
        key: str,
        index: int,
        default: float = 0.0,
    ) -> float:
        return cls._as_float(cls._array_value(sdk, key, index, default), default)

    @staticmethod
    def _value(sdk, key: str, default):
        try:
            value = sdk[key]
        except (AttributeError, IndexError, KeyError, TypeError, ValueError):
            return default
        return default if value is None else value

    @classmethod
    def _number(cls, sdk, key: str, default: float = 0.0) -> float:
        return cls._as_float(cls._value(sdk, key, default), default)

    @classmethod
    def _integer(cls, sdk, key: str, default: int = 0) -> int:
        return cls._as_int(cls._value(sdk, key, default), default)

    def _shutdown_sdk(self) -> None:
        sdk = self._sdk
        self._sdk = None
        if sdk is not None and sdk.is_initialized:
            sdk.shutdown()
