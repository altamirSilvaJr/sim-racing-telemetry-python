"""Background LMU telemetry source."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
import json
import logging
import threading

from telemetry.adapters.lmu.adapter import LmuTelemetryAdapter
from telemetry.adapters.lmu.reader import (
    LmuSharedMemoryReader,
    LmuSharedMemoryUnavailable,
)
from telemetry.adapters.lmu.strategy import LmuStrategyClient
from telemetry.adapters.lmu.timing_history import LmuTimingHistoryClient
from telemetry.models import TelemetryData


LOGGER = logging.getLogger(__name__)
TelemetryCallback = Callable[[TelemetryData], object]


class LmuTelemetrySource:
    """Read LMU shared memory without blocking the Qt event loop."""

    def __init__(
        self,
        callback: TelemetryCallback,
        *,
        reader_factory=LmuSharedMemoryReader,
        adapter: LmuTelemetryAdapter | None = None,
        strategy_client: LmuStrategyClient | None = None,
        timing_history_client: LmuTimingHistoryClient | None = None,
    ) -> None:
        self.callback = callback
        self._reader_factory = reader_factory
        self._adapter = adapter or LmuTelemetryAdapter()
        self._strategy_client = strategy_client or LmuStrategyClient()
        self._timing_history_client = (
            timing_history_client or LmuTimingHistoryClient()
        )
        self._strategy_fuel_per_lap: float | None = None
        self._strategy_lap: int | None = None
        self._history_personal_sectors: tuple[float, float, float] | None = None
        self._history_session_sectors: tuple[float, float, float] | None = None
        self._history_lap_times: dict[str, tuple[tuple[int, float], ...]] | None = None
        self._last_session_elapsed: float | None = None
        self._last_lap_number: int | None = None
        self._last_session_id: int | None = None
        self._history_available_from_lap = 0
        self._last_player_had_vehicle = False
        self._reader: LmuSharedMemoryReader | None = None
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
            name="lmu-shared-memory",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        thread = self._thread
        self._thread = None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)

    def _read_loop(self) -> None:
        reader = None
        try:
            reader = self._reader_factory()
            self._reader = reader
            reader.open()
            LOGGER.info("LMU shared-memory telemetry source started")
            initial_snapshot = reader.read_snapshot()
            if initial_snapshot is not None:
                self._publish(initial_snapshot)
            while not self._stop_event.is_set():
                snapshot = reader.wait_for_snapshot(timeout_ms=250)
                if snapshot is not None:
                    self._publish(snapshot)
        except LmuSharedMemoryUnavailable as error:
            if not self._stop_event.is_set():
                self.last_error = error
                LOGGER.warning("LMU shared memory unavailable: %s", error)
        except Exception as error:
            if not self._stop_event.is_set():
                self.last_error = error
                LOGGER.exception("LMU shared-memory telemetry failed")
        finally:
            if reader is not None:
                reader.close()
            self._reader = None
            LOGGER.info("LMU shared-memory telemetry source stopped")

    def _publish(self, snapshot) -> None:
        self._reset_if_new_session(snapshot)
        if snapshot.player_has_vehicle and snapshot.lap_number != self._strategy_lap:
            self._strategy_lap = snapshot.lap_number
            try:
                strategy_value = self._strategy_client.fuel_per_lap(
                    snapshot.player_name,
                    snapshot.fuel_capacity_litres,
                )
                if strategy_value is not None:
                    self._strategy_fuel_per_lap = strategy_value
            except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
                LOGGER.debug("LMU strategy history unavailable", exc_info=True)
            if snapshot.lap_number >= self._history_available_from_lap:
                try:
                    sector_bests = self._timing_history_client.sector_bests(
                        snapshot.player_name
                    )
                    if sector_bests is not None:
                        self._history_personal_sectors = sector_bests.personal
                        self._history_session_sectors = sector_bests.session
                        self._history_lap_times = sector_bests.recent_lap_times
                except (
                    OSError,
                    ValueError,
                    TypeError,
                    KeyError,
                    json.JSONDecodeError,
                ):
                    LOGGER.debug("LMU timing history unavailable", exc_info=True)
        enriched = replace(
            snapshot,
            strategy_fuel_per_lap_litres=self._strategy_fuel_per_lap,
            history_personal_best_sectors=self._history_personal_sectors,
            history_session_best_sectors=self._history_session_sectors,
            history_lap_times=self._history_lap_times,
        )
        self.callback(self._adapter.convert(enriched))

    def _reset_if_new_session(self, snapshot) -> None:
        if not snapshot.player_has_vehicle:
            if self._last_player_had_vehicle:
                self._reset_cached_session_data()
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
            self._reset_cached_session_data()
            if session_changed:
                self._history_available_from_lap = snapshot.lap_number + 1

        self._last_player_had_vehicle = True
        self._last_session_elapsed = snapshot.session_elapsed
        self._last_lap_number = snapshot.lap_number
        self._last_session_id = snapshot.session_id

    def _reset_cached_session_data(self) -> None:
        self._strategy_fuel_per_lap = None
        self._strategy_lap = None
        self._history_personal_sectors = None
        self._history_session_sectors = None
        self._history_lap_times = None
        self._history_available_from_lap = 0
