from __future__ import annotations

import math
import unittest

from PySide6.QtWidgets import QApplication

from events import EventBus
from telemetry.preview_provider import (
    DEFAULT_PREVIEW_REFRESH_RATE,
    PreviewProvider,
)


class PreviewProviderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_default_preview_refresh_is_reduced(self) -> None:
        provider = PreviewProvider(EventBus())
        self.addCleanup(provider.stop)

        self.assertEqual(DEFAULT_PREVIEW_REFRESH_RATE, 20)
        self.assertEqual(provider.interval_ms, 50)

    def test_pedal_preview_values_are_smooth_and_complementary(self) -> None:
        throttle_peak, brake_floor = PreviewProvider._pedal_preview_values(
            math.pi / (2 * 0.85)
        )
        throttle_floor, brake_peak = PreviewProvider._pedal_preview_values(
            3 * math.pi / (2 * 0.85)
        )
        midpoint_throttle, midpoint_brake = PreviewProvider._pedal_preview_values(0.0)

        self.assertAlmostEqual(throttle_peak, 1.0)
        self.assertAlmostEqual(brake_floor, 0.0)
        self.assertAlmostEqual(throttle_floor, 0.0)
        self.assertAlmostEqual(brake_peak, 1.0)
        self.assertAlmostEqual(midpoint_throttle, midpoint_brake)


if __name__ == "__main__":
    unittest.main()
