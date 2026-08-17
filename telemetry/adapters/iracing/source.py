"""Background telemetry source backed by pyirsdk."""

from __future__ import annotations

from collections.abc import Callable
import logging
import math
import re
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
        self._position_session_identity: tuple[int, int] | None = None
        self._position_time: float | None = None
        self._position_x = 0.0
        self._position_y = 0.0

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
        session_identity = (
            self._as_int(weekend_info.get("SubSessionID"), 0),
            session_num,
        )
        session_time = self._number(sdk, "SessionTime")
        track_name = self._track_name(weekend_info)
        track_length = self._track_length_meters(weekend_info)
        player_world_x, player_world_y = self._player_world_position(
            sdk,
            session_identity,
            session_time,
        )
        tyre_compounds = self._tyre_compounds(driver_info)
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
            tyre_index = self._array_int(sdk, "CarIdxTireCompound", car_idx, -1)
            if tyre_index < 0 and car_idx == player_idx:
                tyre_index = self._integer(sdk, "PlayerTireCompound", -1)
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
                tyre_compound=self._tyre_compound(
                    tyre_index,
                    tyre_compounds,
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
        raw_drs_status = self._optional_integer(sdk, "DRS_Status")
        engine_rpm = self._number(sdk, "RPM")
        player_snapshot = next(
            (driver for driver in relative_drivers if driver.is_player),
            None,
        )
        return {
            "session_identity": session_identity,
            "session_name": session_name,
            "category": category,
            "current_lap": current_lap,
            "total_laps": total_laps,
            "elapsed_seconds": session_time,
            "total_seconds": total_seconds if timed_race else 0.0,
            "remaining_seconds": self._number(sdk, "SessionTimeRemain"),
            "timed_race": timed_race,
            "track_name": track_name,
            "track_length_meters": track_length,
            "drivers": tuple(drivers),
            "relative_drivers": tuple(relative_drivers),
            "current_lap_time": self._number(sdk, "LapCurrentLapTime"),
            "best_lap_time": self._number(sdk, "LapBestLapTime"),
            "last_lap_time": (
                player_snapshot.last_lap_time
                if player_snapshot is not None and player_snapshot.last_lap_time > 0
                else self._number(sdk, "LapLastLapTime")
            ),
            "live_delta_to_session_best": self._number(
                sdk,
                "LapDeltaToSessionBestLap",
                float("nan"),
            ),
            "lap_distance_percent": self._number(sdk, "LapDistPct"),
            "sector_boundaries": self._sector_boundaries(split_time_info),
            "gear": self._integer(sdk, "Gear"),
            "engine_rpm": engine_rpm,
            "rpm_warning_percent": self._rpm_warning_percent(
                sdk,
                player_info,
                engine_rpm,
            ),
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
            "player_completed_laps": (
                player_snapshot.completed_laps if player_snapshot is not None else 0
            ),
            "drs_status": raw_drs_status or 0,
            "drs_supported": raw_drs_status is not None,
            "player_world_x": player_world_x,
            "player_world_y": player_world_y,
            "air_temp_c": self._temperature_c(sdk, "AirTemp"),
            "track_temp_c": self._temperature_c(
                sdk,
                "TrackTempCrew",
                self._temperature_c(sdk, "TrackTemp"),
            ),
            "track_wetness_percent": self._track_wetness_percent(sdk),
            "wind_speed_mps": self._number(sdk, "WindVel", math.nan),
            "wind_direction_degrees": (
                math.degrees(self._number(sdk, "WindDir", math.nan)) % 360.0
            ),
            "humidity_percent": self._percent_value(
                sdk,
                "RelativeHumidity",
            ),
            "fog_percent": self._percent_value(sdk, "FogLevel"),
            "precipitation_percent": self._percent_value(
                sdk,
                "Precipitation",
            ),
            "cloud_cover_percent": self._skies_cloud_cover(
                self._value(sdk, "Skies", "")
            ),
            "declared_wet": bool(self._value(sdk, "WeatherDeclaredWet", False)),
            "weather_condition": self._iracing_weather_condition(
                self._value(sdk, "Skies", "")
            ),
            "tyre_temperatures_c": self._tyre_temperatures_c(sdk),
            "tyre_wear_percent": self._tyre_wear_percent(sdk),
        }

    @classmethod
    def _track_name(cls, weekend_info: dict) -> str:
        name = str(
            weekend_info.get("TrackDisplayName")
            or weekend_info.get("TrackName")
            or "iRacing"
        ).strip()
        config = str(weekend_info.get("TrackConfigName") or "").strip()
        if config and config.casefold() != name.casefold():
            return f"{name} - {config}"
        return name

    @classmethod
    def _track_length_meters(cls, weekend_info: dict) -> float:
        value = weekend_info.get("TrackLength")
        if value is None:
            value = weekend_info.get("TrackLengthOfficial")
        if isinstance(value, (int, float)):
            number = cls._as_float(value, 0.0)
            return number * 1000.0 if 0 < number < 100.0 else number
        text = str(value or "")
        match = re.search(r"([-+]?\d+(?:[.,]\d+)?)\s*([a-zA-Z]*)", text)
        if not match:
            return 0.0
        number = cls._as_float(match.group(1).replace(",", "."), 0.0)
        unit = match.group(2).lower()
        if number <= 0:
            return 0.0
        if unit.startswith("mi"):
            return number * 1609.344
        if unit in {"m", "meter", "meters", "metre", "metres"}:
            return number
        return number * 1000.0

    def _player_world_position(
        self,
        sdk,
        session_identity: tuple[int, int],
        session_time: float,
    ) -> tuple[float, float]:
        latitude = self._optional_number(sdk, "Lat")
        longitude = self._optional_number(sdk, "Lon")
        if latitude is None or longitude is None:
            return self._integrated_player_position(
                sdk,
                session_identity,
                session_time,
            )
        lat_rad = self._angle_to_radians(latitude)
        lon_rad = self._angle_to_radians(longitude)
        earth_radius_m = 6_371_000.0
        return (
            lon_rad * earth_radius_m * math.cos(lat_rad),
            lat_rad * earth_radius_m,
        )

    def _integrated_player_position(
        self,
        sdk,
        session_identity: tuple[int, int],
        session_time: float,
    ) -> tuple[float, float]:
        if (
            self._position_session_identity != session_identity
            or self._position_time is None
            or session_time < self._position_time
        ):
            self._position_session_identity = session_identity
            self._position_time = session_time
            self._position_x = 0.0
            self._position_y = 0.0
            return self._position_x, self._position_y

        dt = session_time - self._position_time
        self._position_time = session_time
        if dt <= 0.0:
            return self._position_x, self._position_y
        if dt > 1.0:
            return self._position_x, self._position_y

        world_velocity = self._player_world_velocity(sdk)
        if world_velocity is None:
            return self._position_x, self._position_y

        velocity_x, velocity_y = world_velocity
        self._position_x += velocity_x * dt
        self._position_y += velocity_y * dt
        return self._position_x, self._position_y

    def _player_world_velocity(self, sdk) -> tuple[float, float] | None:
        yaw = self._optional_number(sdk, "YawNorth")
        if yaw is None:
            yaw = self._optional_number(sdk, "Yaw")
        speed = self._optional_number(sdk, "Speed")
        if speed is not None and yaw is not None:
            return math.sin(yaw) * speed, math.cos(yaw) * speed

        local_x = self._optional_number(sdk, "VelocityX")
        local_z = self._optional_number(sdk, "VelocityZ")
        if local_x is None or local_z is None:
            return None
        if yaw is None:
            return local_x, local_z
        return (
            math.cos(yaw) * local_x + math.sin(yaw) * local_z,
            -math.sin(yaw) * local_x + math.cos(yaw) * local_z,
        )

    @staticmethod
    def _angle_to_radians(value: float) -> float:
        if abs(value) <= math.tau:
            return value
        return math.radians(value)

    @classmethod
    def _normalized_steering(cls, sdk) -> float:
        angle = cls._number(sdk, "SteeringWheelAngle")
        maximum = abs(cls._number(sdk, "SteeringWheelAngleMax"))
        if maximum <= 0:
            return 0.0
        return min(1.0, max(-1.0, angle / maximum))

    @classmethod
    def _rpm_warning_percent(
        cls,
        sdk,
        player_info: dict,
        engine_rpm: float,
    ) -> int:
        indicator = cls._optional_number(sdk, "ShiftIndicatorPct")
        if indicator is not None and math.isfinite(indicator):
            percent = indicator * 100.0 if indicator <= 1.0 else indicator
            return round(min(100.0, max(0.0, percent)))

        first_rpm = cls._as_float(player_info.get("DriverCarSLFirstRPM"), 0.0)
        shift_rpm = cls._as_float(player_info.get("DriverCarSLShiftRPM"), 0.0)
        if shift_rpm <= first_rpm:
            shift_rpm = cls._as_float(player_info.get("DriverCarSLLastRPM"), 0.0)
        if shift_rpm > first_rpm and engine_rpm > first_rpm:
            progress = (engine_rpm - first_rpm) / (shift_rpm - first_rpm)
            return round(min(100.0, max(0.0, progress * 100.0)))

        redline = cls._as_float(player_info.get("DriverCarRedLine"), 0.0)
        if redline <= 0:
            redline = cls._as_float(player_info.get("DriverCarSLBlinkRPM"), 0.0)
        if redline > 0:
            return round(min(100.0, max(0.0, engine_rpm / redline * 100.0)))
        return 0

    @staticmethod
    def _fuel_capacity_litres(fuel_litres: float, fuel_percent: float) -> float:
        if fuel_litres <= 0:
            return 0.0
        percent = fuel_percent / 100.0 if fuel_percent > 1.0 else fuel_percent
        if percent > 0:
            return fuel_litres / percent
        return fuel_litres

    @classmethod
    def _temperature_c(
        cls,
        sdk,
        key: str,
        default: float = math.nan,
    ) -> float:
        value = cls._number(sdk, key, default)
        if not math.isfinite(value):
            return default
        # iRacing exposes temperatures in Celsius by default, but some SDK
        # wrappers/user data can provide Fahrenheit values.
        if value > 80.0:
            return (value - 32.0) * 5.0 / 9.0
        return value

    @classmethod
    def _tyre_temperatures_c(
        cls,
        sdk,
    ) -> tuple[float, float, float, float]:
        return tuple(
            cls._average_optional_numbers(
                cls._tyre_temperature_c(sdk, f"{prefix}tempC{side}")
                for side in ("L", "M", "R")
            )
            for prefix in ("LF", "RF", "LR", "RR")
        )

    @classmethod
    def _tyre_temperature_c(cls, sdk, key: str) -> float | None:
        value = cls._optional_number(sdk, key)
        if value is None or not math.isfinite(value):
            return None
        # Tyres can be hotter than 80C, so only treat implausibly high values
        # as Fahrenheit user-unit data.
        if value > 150.0:
            return (value - 32.0) * 5.0 / 9.0
        return value

    @classmethod
    def _tyre_wear_percent(
        cls,
        sdk,
    ) -> tuple[float, float, float, float]:
        return tuple(
            cls._average_optional_numbers(
                cls._tyre_wear_value(sdk, f"{prefix}wear{side}")
                for side in ("L", "M", "R")
            )
            for prefix in ("LF", "RF", "LR", "RR")
        )

    @classmethod
    def _tyre_wear_value(cls, sdk, key: str) -> float | None:
        value = cls._optional_number(sdk, key)
        if value is None or not math.isfinite(value):
            return None
        if value <= 1.0:
            value *= 100.0
        return min(100.0, max(0.0, value))

    @staticmethod
    def _average_optional_numbers(values) -> float:
        samples = tuple(value for value in values if value is not None)
        if not samples:
            return 0.0
        return sum(samples) / len(samples)

    @classmethod
    def _percent_value(cls, sdk, key: str) -> float:
        value = cls._number(sdk, key, math.nan)
        if not math.isfinite(value):
            return math.nan
        return min(100.0, max(0.0, value * 100.0 if value <= 1.0 else value))

    @classmethod
    def _track_wetness_percent(cls, sdk) -> float:
        value = cls._number(sdk, "TrackWetness", math.nan)
        if not math.isfinite(value):
            return math.nan
        if float(value).is_integer() and 0 <= value <= 7:
            return {
                0: math.nan,
                1: 0.0,
                2: 5.0,
                3: 12.0,
                4: 25.0,
                5: 50.0,
                6: 75.0,
                7: 100.0,
            }[int(value)]
        return min(100.0, max(0.0, value * 100.0 if value <= 1.0 else value))

    @staticmethod
    def _skies_cloud_cover(value) -> float:
        text = str(value or "").strip().casefold()
        if not text:
            return math.nan
        if "clear" in text or "fair" in text:
            return 0.0
        if "partly" in text:
            return 35.0
        if "mostly" in text:
            return 65.0
        if "overcast" in text:
            return 90.0
        return math.nan

    @staticmethod
    def _iracing_weather_condition(value) -> str:
        text = str(value or "").strip().casefold()
        if "overcast" in text:
            return "overcast"
        if "mostly" in text or "partly" in text:
            return "light_cloud"
        if "clear" in text or "fair" in text:
            return "clear"
        return "unknown"

    @classmethod
    def _tyre_compounds(cls, driver_info: dict) -> dict[int, str]:
        compounds: dict[int, str] = {}
        for item in cls._sequence(driver_info.get("DriverTires")):
            tyre = cls._mapping(item)
            index = cls._as_int(tyre.get("TireIndex"), -1)
            if index < 0:
                continue
            compound = cls._compound_abbreviation(
                str(tyre.get("TireCompoundType") or "")
            )
            if compound:
                compounds[index] = compound
        return compounds

    @staticmethod
    def _compound_abbreviation(value: str) -> str:
        normalized = value.strip().lower().replace("_", " ").replace("-", " ")
        if not normalized:
            return ""
        if "inter" in normalized:
            return "I"
        if "wet" in normalized or "rain" in normalized:
            return "W"
        if "hard" in normalized:
            return "H"
        if "medium" in normalized:
            return "M"
        if "soft" in normalized:
            return "S"
        if "qual" in normalized:
            return "Q"
        if "primary" in normalized:
            return "P"
        if "alternate" in normalized:
            return "A"
        if "all purpose" in normalized or "all-purpose" in normalized:
            return "A"
        return normalized[:1].upper()

    @staticmethod
    def _tyre_compound(index: int, compounds: dict[int, str]) -> str:
        if index < 0:
            return ""
        return compounds.get(index, "")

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

    @classmethod
    def _optional_integer(cls, sdk, key: str) -> int | None:
        value = cls._value(sdk, key, None)
        if value is None:
            return None
        return cls._as_int(value, 0)

    @classmethod
    def _optional_number(cls, sdk, key: str) -> float | None:
        value = cls._value(sdk, key, None)
        if value is None:
            return None
        return cls._as_float(value, math.nan)

    def _shutdown_sdk(self) -> None:
        sdk = self._sdk
        self._sdk = None
        if sdk is not None and sdk.is_initialized:
            sdk.shutdown()
