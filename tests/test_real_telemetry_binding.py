from __future__ import annotations

from pathlib import Path
import socket
import struct
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import QThread
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from layout import LayoutFile, LayoutManager
from telemetry.adapters.f1_25.parser import HEADER_SIZE, HEADER_STRUCT
from ui.main_window import MainWindow


def build_car_telemetry(
    throttle: float,
    brake: float,
    *,
    speed: int = 0,
    gear: int = 0,
    rpm: int = 0,
    rev_lights_percent: int = 0,
) -> bytes:
    packet = bytearray(1352)
    packet[:HEADER_SIZE] = HEADER_STRUCT.pack(
        2025,
        25,
        1,
        0,
        1,
        6,
        1234,
        10.0,
        100,
        100,
        0,
        255,
    )
    struct.pack_into("<H", packet, HEADER_SIZE, speed)
    struct.pack_into("<f", packet, HEADER_SIZE + 2, throttle)
    struct.pack_into("<f", packet, HEADER_SIZE + 10, brake)
    struct.pack_into("<b", packet, HEADER_SIZE + 15, gear)
    struct.pack_into("<H", packet, HEADER_SIZE + 16, rpm)
    packet[HEADER_SIZE + 19] = rev_lights_percent
    return bytes(packet)


def build_car_status(fuel: float, remaining_laps: float) -> bytes:
    packet = bytearray(1239)
    packet[:HEADER_SIZE] = build_header(7)
    struct.pack_into("<fff", packet, HEADER_SIZE + 5, fuel, 35.0, remaining_laps)
    return bytes(packet)


def build_lap_data(current_lap_ms: int, last_lap_ms: int) -> bytes:
    packet = bytearray(1285)
    packet[:HEADER_SIZE] = build_header(2)
    struct.pack_into("<II", packet, HEADER_SIZE, last_lap_ms, current_lap_ms)
    packet[HEADER_SIZE + 33] = 2
    return bytes(packet)


def build_session_history() -> bytes:
    packet = bytearray(1460)
    packet[:HEADER_SIZE] = build_header(11)
    packet[HEADER_SIZE : HEADER_SIZE + 7] = bytes([0, 1, 1, 1, 1, 1, 1])
    history_offset = HEADER_SIZE + 7
    struct.pack_into("<I", packet, history_offset, 82_800)
    struct.pack_into("<H", packet, history_offset + 4, 25_000)
    struct.pack_into("<H", packet, history_offset + 7, 27_500)
    struct.pack_into("<H", packet, history_offset + 10, 29_800)
    packet[history_offset + 13] = 0x0F
    return bytes(packet)


def build_session(*, game_paused: bool = False) -> bytes:
    packet = bytearray(753)
    packet[:HEADER_SIZE] = build_header(1)
    packet[HEADER_SIZE + 3] = 57
    struct.pack_into("<H", packet, HEADER_SIZE + 4, 5_000)
    packet[HEADER_SIZE + 6] = 10
    struct.pack_into("<H", packet, HEADER_SIZE + 9, 2_700)
    struct.pack_into("<H", packet, HEADER_SIZE + 11, 5_400)
    packet[HEADER_SIZE + 14] = int(game_paused)
    return bytes(packet)


def build_header(packet_id: int) -> bytes:
    return HEADER_STRUCT.pack(
        2025,
        25,
        1,
        0,
        1,
        packet_id,
        1234,
        10.0,
        100,
        100,
        0,
        255,
    )


class RealTelemetryBindingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_live_overlay_waits_for_udp_and_recovers_after_timeout(self) -> None:
        with TemporaryDirectory() as temp_directory:
            manager = LayoutManager(Path(temp_directory) / "layout.json")
            manager.save(LayoutFile(udp_host="127.0.0.1", udp_port=0))
            window = MainWindow(manager)
            self.addCleanup(window.close)

            widget = window.widget_manager.get("main_preview")
            self.assertFalse(window.preview_provider.is_running)
            self.assertFalse(window.real_telemetry_active)
            window.live_button.setChecked(True)
            self.assertEqual(window.telemetry_state, "WAITING_FOR_DATA")
            self.assertFalse(window.overlay_window.isVisible())

            slot_threads: list[QThread] = []
            window.telemetry_bridge.telemetry_received.connect(
                lambda _: slot_threads.append(QThread.currentThread())
            )

            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                address = ("127.0.0.1", window.udp_listener.bound_port)
                sender.sendto(build_session(), address)
                sender.sendto(
                    build_car_telemetry(
                        0.82,
                        0.17,
                        speed=261,
                        gear=6,
                        rpm=11_420,
                        rev_lights_percent=88,
                    ),
                    address,
                )
                sender.sendto(build_car_status(18.4, 8.7), address)
                sender.sendto(build_lap_data(83_451, 82_800), address)
                sender.sendto(build_session_history(), address)

            for _ in range(50):
                timing = window.widget_manager.get("timing_preview")
                if (
                    window.real_telemetry_active
                    and timing.previous_value.text() == "1:22.800"
                ):
                    break
                QTest.qWait(10)

            fuel = window.widget_manager.get("fuel_preview")
            timing = window.widget_manager.get("timing_preview")
            gear_rpm = window.widget_manager.get("gear_rpm_preview")
            self.assertTrue(window.real_telemetry_active)
            self.assertFalse(window.preview_provider.is_running)
            self.assertTrue(window.overlay_window.isVisible())
            self.assertEqual(widget.throttle_bar.value(), 82)
            self.assertEqual(widget.brake_bar.value(), 17)
            self.assertEqual(fuel.remaining_value.text(), "18.4 kg")
            self.assertEqual(fuel.laps_value.text(), "8.7")
            self.assertEqual(timing.current_value.text(), "1:23.451")
            self.assertEqual(timing.best_value.text(), "1:22.800")
            self.assertEqual(timing.previous_value.text(), "1:22.800")
            self.assertEqual(timing.delta_value.text(), "+0.000")
            self.assertEqual(gear_rpm.speed_kph, 261)
            self.assertEqual(gear_rpm.gear, 6)
            self.assertEqual(gear_rpm.engine_rpm, 11_420)
            self.assertEqual(gear_rpm.rpm_warning_percent, 88)
            self.assertEqual(slot_threads[-1], self.app.thread())
            self.assertIn("live F1 25 telemetry", window.statusBar().currentMessage())

            QTest.qWait(30)
            window.telemetry_timeout_timer.setInterval(20)
            window.telemetry_timeout_timer.start()
            for _ in range(20):
                if window.telemetry_state == "WAITING_FOR_DATA":
                    break
                QTest.qWait(10)
            self.assertEqual(window.telemetry_state, "WAITING_FOR_DATA")
            self.assertFalse(window.overlay_window.isVisible())

            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                sender.sendto(
                    build_car_telemetry(0.55, 0.25),
                    ("127.0.0.1", window.udp_listener.bound_port),
                )
            for _ in range(20):
                if window.telemetry_state == "LIVE":
                    break
                QTest.qWait(5)

            self.assertEqual(window.telemetry_state, "LIVE")
            self.assertTrue(window.overlay_window.isVisible())
            self.assertEqual(widget.throttle_bar.value(), 55)

    def test_preview_ignores_live_packets_and_uses_simulated_data(self) -> None:
        with TemporaryDirectory() as temp_directory:
            manager = LayoutManager(Path(temp_directory) / "layout.json")
            manager.save(LayoutFile(udp_host="127.0.0.1", udp_port=0))
            window = MainWindow(manager)
            self.addCleanup(window.close)
            widget = window.widget_manager.get("main_preview")

            window.preview_button.setChecked(True)
            self.assertTrue(window.preview_provider.is_running)
            self.assertTrue(window.overlay_window.isVisible())
            self.assertEqual(window.telemetry_state, "PREVIEW")
            previous_throttle = widget.throttle_bar.value()
            window.preview_provider.stop()

            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                sender.sendto(
                    build_car_telemetry(0.99, 0.99),
                    ("127.0.0.1", window.udp_listener.bound_port),
                )
            QTest.qWait(30)

            self.assertFalse(window.real_telemetry_active)
            self.assertEqual(window.telemetry_state, "PREVIEW")
            self.assertEqual(widget.throttle_bar.value(), previous_throttle)


if __name__ == "__main__":
    unittest.main()
