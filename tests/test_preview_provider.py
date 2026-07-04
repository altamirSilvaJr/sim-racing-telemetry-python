from __future__ import annotations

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


if __name__ == "__main__":
    unittest.main()
