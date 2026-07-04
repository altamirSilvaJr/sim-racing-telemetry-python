from __future__ import annotations

import unittest
from unittest.mock import patch

from telemetry.adapters.lmu.timing_history import LmuTimingHistoryClient
from tests.test_lmu_strategy import FakeResponse


class LmuTimingHistoryClientTest(unittest.TestCase):
    @patch("telemetry.adapters.lmu.timing_history.urlopen")
    def test_calculates_individual_sector_bests_without_crossing_laps(
        self,
        urlopen,
    ) -> None:
        urlopen.return_value = FakeResponse(
            """
            {
              "0": [
                {
                  "driverName": "Player",
                  "lapTime": 126.827,
                  "sectorTime1": 48.106,
                  "sectorTime2": 81.776,
                  "pitting": false
                },
                {
                  "driverName": "Player",
                  "lapTime": 129.340,
                  "sectorTime1": 50.988,
                  "sectorTime2": 84.437,
                  "pitting": false
                }
              ],
              "1": [
                {
                  "driverName": "Opponent",
                  "lapTime": 126.500,
                  "sectorTime1": 48.200,
                  "sectorTime2": 81.900,
                  "pitting": false
                }
              ]
            }
            """
        )

        result = LmuTimingHistoryClient().sector_bests("Player")

        self.assertIsNotNone(result)
        self.assertAlmostEqual(result.personal[0], 48.106)
        self.assertAlmostEqual(result.personal[1], 33.449)
        self.assertAlmostEqual(result.personal[2], 44.903)
        self.assertAlmostEqual(result.session[0], 48.106)
        self.assertAlmostEqual(result.session[1], 33.449)
        self.assertAlmostEqual(result.session[2], 44.6)


if __name__ == "__main__":
    unittest.main()
