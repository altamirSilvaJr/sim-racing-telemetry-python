from __future__ import annotations

import unittest
from unittest.mock import patch

from telemetry.adapters.lmu.strategy import LmuStrategyClient


class FakeResponse:
    def __init__(self, payload: str) -> None:
        self._payload = payload.encode()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        pass

    def read(self) -> bytes:
        return self._payload


class LmuStrategyClientTest(unittest.TestCase):
    @patch("telemetry.adapters.lmu.strategy.urlopen")
    def test_uses_last_three_clean_consecutive_laps(self, urlopen) -> None:
        urlopen.return_value = FakeResponse(
            """
            {
              "Test Driver": [
                {"fuel": 0.70, "lap": 0, "pit": false},
                {"fuel": 0.68, "lap": 1, "pit": true},
                {"fuel": 0.65, "lap": 2, "pit": false},
                {"fuel": 0.62, "lap": 3, "pit": false},
                {"fuel": 0.59, "lap": 4, "pit": false},
                {"fuel": 0.56, "lap": 5, "pit": false}
              ]
            }
            """
        )

        result = LmuStrategyClient().fuel_per_lap("Test Driver", 120.0)

        self.assertAlmostEqual(result, 3.6)

    @patch("telemetry.adapters.lmu.strategy.urlopen")
    def test_falls_back_to_only_available_driver(self, urlopen) -> None:
        urlopen.return_value = FakeResponse(
            """
            {
              "Server Name": [
                {"fuel": 0.60, "lap": 4, "pit": false},
                {"fuel": 0.57, "lap": 5, "pit": false}
              ]
            }
            """
        )

        result = LmuStrategyClient().fuel_per_lap("Local Name", 100.0)

        self.assertAlmostEqual(result, 3.0)


if __name__ == "__main__":
    unittest.main()
