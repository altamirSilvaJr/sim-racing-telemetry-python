"""Fuel strategy history exposed by LMU's local HTTP API."""

from __future__ import annotations

import json
from urllib.request import urlopen


DEFAULT_STRATEGY_URL = "http://localhost:6397/rest/strategy/usage"


class LmuStrategyClient:
    """Read the per-lap fuel history used by LMU's strategy screens."""

    def __init__(
        self,
        url: str = DEFAULT_STRATEGY_URL,
        *,
        timeout: float = 0.5,
    ) -> None:
        self.url = url
        self.timeout = timeout

    def fuel_per_lap(
        self,
        player_name: str,
        fuel_capacity_litres: float,
    ) -> float | None:
        if fuel_capacity_litres <= 0:
            return None

        with urlopen(self.url, timeout=self.timeout) as response:
            payload = json.load(response)
        history = self._player_history(payload, player_name)
        consumptions: list[float] = []
        for previous, current in zip(history, history[1:]):
            if previous.get("pit") or current.get("pit"):
                continue
            if int(current.get("lap", -1)) != int(previous.get("lap", -1)) + 1:
                continue
            consumption_fraction = float(previous["fuel"]) - float(current["fuel"])
            if consumption_fraction > 0:
                consumptions.append(consumption_fraction * fuel_capacity_litres)

        if not consumptions:
            return None
        samples = consumptions[-3:]
        return sum(samples) / len(samples)

    @staticmethod
    def _player_history(payload: object, player_name: str) -> list[dict]:
        if not isinstance(payload, dict):
            return []
        history = payload.get(player_name)
        if not isinstance(history, list) and len(payload) == 1:
            history = next(iter(payload.values()))
        if not isinstance(history, list):
            return []
        return [entry for entry in history if isinstance(entry, dict)]
