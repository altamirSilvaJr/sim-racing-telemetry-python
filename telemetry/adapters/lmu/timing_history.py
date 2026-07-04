"""Lap and sector history exposed by LMU's local HTTP API."""

from __future__ import annotations

from dataclasses import dataclass
import json
from urllib.request import urlopen


DEFAULT_TIMING_HISTORY_URL = (
    "http://localhost:6397/rest/watch/standings/history"
)


@dataclass(frozen=True, slots=True)
class LmuSectorBests:
    personal: tuple[float, float, float]
    session: tuple[float, float, float]
    recent_lap_times: dict[str, tuple[tuple[int, float], ...]] | None = None


class LmuTimingHistoryClient:
    """Calculate individual sector bests from LMU's completed-lap history."""

    def __init__(
        self,
        url: str = DEFAULT_TIMING_HISTORY_URL,
        *,
        timeout: float = 0.5,
    ) -> None:
        self.url = url
        self.timeout = timeout

    def sector_bests(self, player_name: str) -> LmuSectorBests | None:
        with urlopen(self.url, timeout=self.timeout) as response:
            payload = json.load(response)
        if not isinstance(payload, dict):
            return None

        session_laps: list[tuple[str, tuple[float, float, float]]] = []
        lap_times: dict[str, list[tuple[int, float]]] = {}
        for history in payload.values():
            if not isinstance(history, list):
                continue
            for entry_index, entry in enumerate(history):
                sectors = self._sector_times(entry)
                if sectors is None:
                    continue
                name = str(entry.get("driverName", ""))
                session_laps.append((name, sectors))
                lap_time = float(entry.get("lapTime", -1))
                lap_number = int(entry.get("lapNumber", entry_index))
                if name and lap_time > 0:
                    lap_times.setdefault(name, []).append((lap_number, lap_time))

        if not session_laps:
            return None
        personal_laps = [
            sectors
            for name, sectors in session_laps
            if name == player_name
        ]
        if not personal_laps and len(
            {name for name, _ in session_laps}
        ) == 1:
            personal_laps = [sectors for _, sectors in session_laps]
        if not personal_laps:
            return None
        return LmuSectorBests(
            personal=self._minima(personal_laps),
            session=self._minima([sectors for _, sectors in session_laps]),
            recent_lap_times={
                name: tuple(
                    sorted(values, key=lambda item: item[0])[-3:][::-1]
                )
                for name, values in lap_times.items()
            },
        )

    @staticmethod
    def _sector_times(entry: object) -> tuple[float, float, float] | None:
        if not isinstance(entry, dict) or entry.get("pitting"):
            return None
        lap = float(entry.get("lapTime", -1))
        sector_one = float(entry.get("sectorTime1", -1))
        sector_two_cumulative = float(entry.get("sectorTime2", -1))
        sector_two = sector_two_cumulative - sector_one
        sector_three = lap - sector_two_cumulative
        if min(lap, sector_one, sector_two, sector_three) <= 0:
            return None
        return sector_one, sector_two, sector_three

    @staticmethod
    def _minima(
        laps: list[tuple[float, float, float]],
    ) -> tuple[float, float, float]:
        return tuple(min(lap[index] for lap in laps) for index in range(3))
