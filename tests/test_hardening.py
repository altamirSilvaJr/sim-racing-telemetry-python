from __future__ import annotations

from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import logging
import sys
import unittest

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from layout import LayoutFile, LayoutManager
from config.logging_config import configure_logging
from tests.test_f1_25_parser import build_car_status, build_session
from tests.test_real_telemetry_binding import build_car_telemetry
from ui.main_window import MainWindow


class HardeningTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_invalid_layout_falls_back_without_crashing(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "layout.json"
            path.write_text("{invalid json", encoding="utf-8")

            manager = LayoutManager(path)
            self.assertIsNone(manager.load())

            layout = LayoutFile(udp_port=0)
            manager.save(layout)
            self.assertEqual(manager.load(), layout)
            self.assertFalse(path.with_suffix(".json.tmp").exists())

    def test_logging_writes_to_rotating_file(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root_logger = logging.getLogger()
            previous_handlers = root_logger.handlers[:]
            previous_level = root_logger.level
            previous_excepthook = sys.excepthook
            root_logger.handlers.clear()
            try:
                configure_logging(temporary_directory)
                logging.getLogger("test").warning("diagnostic test")
                for handler in root_logger.handlers:
                    handler.flush()

                log_path = Path(temporary_directory) / "racing_game_hub.log"
                self.assertTrue(log_path.exists())
                self.assertIn("diagnostic test", log_path.read_text(encoding="utf-8"))
            finally:
                for handler in root_logger.handlers:
                    handler.close()
                root_logger.handlers[:] = previous_handlers
                root_logger.setLevel(previous_level)
                sys.excepthook = previous_excepthook

    def test_telemetry_timeout_keeps_last_widget_values(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            window = MainWindow(manager, start_udp_listener=False)
            self.addCleanup(window.close)
            window.telemetry_timeout_timer.setInterval(40)
            window.live_button.setChecked(True)

            window.packet_parser.process(build_session(57, 2_700, 5_400))
            window.packet_parser.process(build_car_telemetry(0.63, 0.21))

            for _ in range(20):
                if window.real_telemetry_active:
                    break
                QTest.qWait(5)

            widget = window.widget_manager.get("main_preview")
            self.assertEqual(widget.throttle_bar.value(), 63)
            self.assertEqual(widget.brake_bar.value(), 21)

            for _ in range(20):
                if not window.real_telemetry_active:
                    break
                QTest.qWait(10)
            self.assertFalse(window.real_telemetry_active)
            self.assertEqual(window.telemetry_state, "WAITING_FOR_DATA")
            self.assertFalse(window.overlay_window.isVisible())
            self.assertEqual(widget.throttle_bar.value(), 63)
            self.assertEqual(widget.brake_bar.value(), 21)
            self.assertIn("WAITING_FOR_DATA", window.statusBar().currentMessage())

    def test_restricted_telemetry_diagnostic_reaches_ui(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            window = MainWindow(manager, start_udp_listener=False)
            self.addCleanup(window.close)

            for _ in range(3):
                window.packet_parser.process(build_car_status(0.0, 0.0))
            QTest.qWait(20)

            self.assertIn("restricted", window.statusBar().currentMessage())

            window.packet_parser.process(build_car_status(10.0, 5.0))
            QTest.qWait(20)
            self.assertEqual(
                window.statusBar().currentMessage(),
                "Fuel telemetry is available.",
            )

    def test_save_rebinds_udp_listener_and_persists_configuration(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            manager.save(LayoutFile(udp_host="127.0.0.1", udp_port=0))
            window = MainWindow(manager)
            self.addCleanup(window.close)
            previous_port = window.udp_listener.bound_port

            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                probe.bind(("127.0.0.1", 0))
                replacement_port = probe.getsockname()[1]

            window.host_input.setText("127.0.0.1")
            window.port_input.setValue(replacement_port)
            window._save_layout()

            self.assertTrue(window.udp_listener.is_running)
            self.assertEqual(window.udp_listener.bound_port, replacement_port)
            self.assertNotEqual(replacement_port, previous_port)
            saved = manager.load()
            self.assertEqual(saved.udp_host, "127.0.0.1")
            self.assertEqual(saved.udp_port, replacement_port)

    def test_failed_udp_rebind_restores_previous_listener(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            manager = LayoutManager(Path(temporary_directory) / "layout.json")
            manager.save(LayoutFile(udp_host="127.0.0.1", udp_port=0))
            window = MainWindow(manager)
            self.addCleanup(window.close)

            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as occupied:
                occupied.bind(("127.0.0.1", 0))
                occupied_port = occupied.getsockname()[1]
                previous_port = window.udp_listener.port

                window.host_input.setText("127.0.0.1")
                window.port_input.setValue(occupied_port)
                window._save_layout()

            self.assertTrue(window.udp_listener.is_running)
            self.assertEqual(window.udp_listener.port, previous_port)
            self.assertIn("failed", window.statusBar().currentMessage())


if __name__ == "__main__":
    unittest.main()
